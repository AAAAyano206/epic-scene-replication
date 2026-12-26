"""Evaluate paired real and rendered street views, without rendering or downloads.

Usage:
    python views.py REAL_DIR PRED_DIR OUTPUT_DIR

Input is paired by exact, case-sensitive filename stem. Recognised image suffixes
are .png, .jpg and .jpeg (case-insensitive). Output is report.json plus one
three-panel sheet per pair in sheets/.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image, ImageDraw, ImageFont, UnidentifiedImageError

IMAGE_SUFFIXES = {".png", ".jpg", ".jpeg"}
SCHEMA = "capture37.views.v1"

# Local SSIM parameters: an 11 x 11 Gaussian window with sigma 1.5, data range 1.
SSIM_WINDOW = 11
SSIM_SIGMA = 1.5
SSIM_C1 = 0.01 ** 2
SSIM_C2 = 0.03 ** 2

LUMA_R = 0.2126
LUMA_G = 0.7152
LUMA_B = 0.0722

# Presentation constants. The error colour scale is deliberately identical for
# every view and both regions; clipping affects only the displayed sheet.
ERROR_DISPLAY_MAX = 0.25
PANEL_MAX_WIDTH = 400
PANEL_MAX_HEIGHT = 300


class ViewsInputError(Exception):
    """An input-contract violation that must reject the whole run."""

    def __init__(self, code: str, detail: str) -> None:
        super().__init__(detail)
        self.code = code
        self.detail = detail


def _scan_images(directory: Path) -> dict[str, Path]:
    if not directory.is_dir():
        raise ViewsInputError("invalid_directory", f"not a directory: {directory}")

    found: dict[str, Path] = {}
    try:
        entries = sorted(directory.iterdir(), key=lambda item: item.name)
    except OSError as exc:
        raise ViewsInputError(
            "invalid_directory", f"cannot list {directory}: {exc.__class__.__name__}"
        ) from exc

    for entry in entries:
        if entry.name.startswith("."):
            continue
        if entry.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        if not entry.is_file():
            raise ViewsInputError("not_a_file", f"image path is not a regular file: {entry.name}")
        stem = entry.stem
        if stem in found:
            raise ViewsInputError(
                "duplicate_stem",
                f"duplicate image stem {stem!r} in one directory: "
                f"{found[stem].name!r} and {entry.name!r}",
            )
        found[stem] = entry
    return found


def _make_pairs(real: dict[str, Path], pred: dict[str, Path]) -> list[tuple[str, Path, Path]]:
    real_stems = set(real)
    pred_stems = set(pred)
    if not real_stems and not pred_stems:
        return []

    missing_pred = sorted(real_stems - pred_stems)
    missing_real = sorted(pred_stems - real_stems)
    if missing_pred or missing_real:
        parts = []
        if missing_pred:
            parts.append(
                f"{len(missing_pred)} absent from PRED_DIR ({', '.join(repr(s) for s in missing_pred[:5])})"
            )
        if missing_real:
            parts.append(
                f"{len(missing_real)} absent from REAL_DIR ({', '.join(repr(s) for s in missing_real[:5])})"
            )
        raise ViewsInputError("missing_images", "; ".join(parts))

    return [(stem, real[stem], pred[stem]) for stem in sorted(real_stems)]


def _validate_pairs(pairs: list[tuple[str, Path, Path]]) -> None:
    """Decode and check every pair before creating or writing any output."""
    for stem, real_path, pred_path in pairs:
        sizes: list[tuple[int, int]] = []
        for side, path in (("REAL_DIR", real_path), ("PRED_DIR", pred_path)):
            try:
                with Image.open(path) as image:
                    sizes.append(image.size)
                    image.load()
            except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
                raise ViewsInputError(
                    "unreadable_image",
                    f"cannot decode {side} image {path.name!r}: {exc.__class__.__name__}",
                ) from exc
        if sizes[0] != sizes[1]:
            raise ViewsInputError(
                "size_mismatch",
                f"size mismatch for stem {stem!r}: real={sizes[0][0]}x{sizes[0][1]}, "
                f"pred={sizes[1][0]}x{sizes[1][1]}",
            )


def _load_rgb(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("RGB"), dtype=np.uint8).copy()


def _unit_tensor(array: np.ndarray) -> torch.Tensor:
    tensor = torch.from_numpy(np.ascontiguousarray(array)).to(dtype=torch.float64)
    return tensor.permute(2, 0, 1).unsqueeze(0) / 255.0


def _gaussian_window() -> torch.Tensor:
    coordinates = torch.arange(SSIM_WINDOW, dtype=torch.float64) - (SSIM_WINDOW - 1) / 2.0
    one_dimensional = torch.exp(-(coordinates * coordinates) / (2.0 * SSIM_SIGMA ** 2))
    one_dimensional = one_dimensional / one_dimensional.sum()
    return one_dimensional[:, None] * one_dimensional[None, :]


def _gaussian_filter(image: torch.Tensor) -> torch.Tensor:
    """Per-channel 11 x 11 Gaussian filtering with replicate border handling."""
    _, channels, height, width = image.shape
    kernel = _gaussian_window().to(dtype=image.dtype, device=image.device)
    padded = F.pad(image, (5, 5, 5, 5), mode="replicate")
    weights = kernel.reshape(1, 1, SSIM_WINDOW, SSIM_WINDOW).expand(channels, 1, -1, -1)
    filtered = F.conv2d(padded, weights, groups=channels)
    return filtered.reshape(1, channels, height, width)


def _ssim(real: torch.Tensor, pred: torch.Tensor) -> float:
    mean_r = _gaussian_filter(real)
    mean_p = _gaussian_filter(pred)
    variance_r = torch.clamp(_gaussian_filter(real * real) - mean_r * mean_r, min=0.0)
    variance_p = torch.clamp(_gaussian_filter(pred * pred) - mean_p * mean_p, min=0.0)
    covariance = _gaussian_filter(real * pred) - mean_r * mean_p

    numerator = (2.0 * mean_r * mean_p + SSIM_C1) * (2.0 * covariance + SSIM_C2)
    denominator = (
        (mean_r * mean_r + mean_p * mean_p + SSIM_C1)
        * (variance_r + variance_p + SSIM_C2)
    )
    return float(torch.mean(numerator / denominator).item())


def _gradient_magnitude(gray: torch.Tensor) -> torch.Tensor:
    horizontal = torch.tensor(
        [[-1.0, 0.0, 1.0], [-2.0, 0.0, 2.0], [-1.0, 0.0, 1.0]],
        dtype=torch.float64,
    ).reshape(1, 1, 3, 3) / 8.0
    vertical = horizontal.transpose(2, 3).contiguous()
    padded = F.pad(gray, (1, 1, 1, 1), mode="replicate")
    grad_x = F.conv2d(padded, horizontal)
    grad_y = F.conv2d(padded, vertical)
    return torch.sqrt(grad_x * grad_x + grad_y * grad_y)


def _edge_gradient_mae(real: torch.Tensor, pred: torch.Tensor) -> float:
    gray_r = real[:, 0:1] * LUMA_R + real[:, 1:2] * LUMA_G + real[:, 2:3] * LUMA_B
    gray_p = pred[:, 0:1] * LUMA_R + pred[:, 1:2] * LUMA_G + pred[:, 2:3] * LUMA_B
    magnitude_r = _gradient_magnitude(gray_r)
    magnitude_p = _gradient_magnitude(gray_p)
    return float(torch.mean(torch.abs(magnitude_r - magnitude_p)).item())


def _region_metrics(real: np.ndarray, pred: np.ndarray, top_row: int) -> dict[str, Any]:
    height, width = real.shape[:2]
    identical = bool(np.array_equal(real, pred))
    result: dict[str, Any] = {
        "top_row": top_row,
        "height": height,
        "width": width,
        "pixel_count": height * width,
        "identical": identical,
    }

    if identical:
        result.update(
            {
                "mse": 0.0,
                "psnr_db": None,
                "psnr_status": "infinite",
                "ssim": 1.0,
                "edge_gradient_mae": 0.0,
            }
        )
        return result

    real_tensor = _unit_tensor(real)
    pred_tensor = _unit_tensor(pred)
    difference = real_tensor - pred_tensor
    mse = float(torch.mean(difference * difference).item())
    psnr = 10.0 * math.log10(1.0 / mse) if mse > 0.0 else None
    result.update(
        {
            "mse": mse,
            "psnr_db": psnr,
            "psnr_status": "finite" if psnr is not None else "infinite",
            "ssim": _ssim(real_tensor, pred_tensor),
            "edge_gradient_mae": _edge_gradient_mae(real_tensor, pred_tensor),
        }
    )
    return result


def _error_rgb(error: np.ndarray) -> np.ndarray:
    positions = np.array([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
    colours = np.array(
        [
            [0.0, 0.0, 0.02],
            [0.24, 0.05, 0.42],
            [0.50, 0.08, 0.43],
            [0.73, 0.22, 0.33],
            [0.98, 0.55, 0.04],
            [1.0, 1.0, 0.66],
        ],
        dtype=np.float64,
    )
    normalized = np.clip(error / ERROR_DISPLAY_MAX, 0.0, 1.0).reshape(-1)
    rgb = np.empty((normalized.size, 3), dtype=np.uint8)
    for channel in range(3):
        values = np.interp(normalized, positions, colours[:, channel])
        rgb[:, channel] = np.rint(values * 255.0).astype(np.uint8)
    return rgb.reshape(error.shape + (3,))


def _font(size: int) -> ImageFont.ImageFont:
    try:
        return ImageFont.load_default(size=size)
    except TypeError:
        return ImageFont.load_default()


def _format_psnr(region: dict[str, Any]) -> str:
    value = region["psnr_db"]
    return "INF" if value is None else f"{value:.2f} dB"


def _write_sheet(
    destination: Path,
    real: np.ndarray,
    pred: np.ndarray,
    full: dict[str, Any],
    bottom: dict[str, Any],
    index: int,
) -> None:
    height, width = real.shape[:2]
    scale = min(PANEL_MAX_WIDTH / width, PANEL_MAX_HEIGHT / height)
    panel_width = max(1, int(round(width * scale)))
    panel_height = max(1, int(round(height * scale)))

    try:
        resampler = Image.Resampling.LANCZOS
    except AttributeError:  # older Pillow
        resampler = Image.LANCZOS

    error = np.mean(
        np.abs(real.astype(np.float64) - pred.astype(np.float64)), axis=2
    ) / 255.0
    error_image = Image.fromarray(_error_rgb(error))
    real_image = Image.fromarray(real)
    pred_image = Image.fromarray(pred)

    real_small = real_image.resize((panel_width, panel_height), resampler)
    pred_small = pred_image.resize((panel_width, panel_height), resampler)
    error_small = error_image.resize((panel_width, panel_height), resampler)

    header_lines = [
        f"VIEW {index:04d}   |   SIZE {width} x {height}   |   "
        f"BOTTOM THIRD: rows {bottom['top_row']}-{bottom['top_row'] + bottom['height'] - 1} "
        f"({bottom['height']} of {height})",
        f"FULL: PSNR {_format_psnr(full)}, SSIM {full['ssim']:.4f}, "
        f"EDGE GRADIENT MAE {full['edge_gradient_mae']:.5f}",
        f"BOTTOM THIRD: PSNR {_format_psnr(bottom)}, SSIM {bottom['ssim']:.4f}, "
        f"EDGE GRADIENT MAE {bottom['edge_gradient_mae']:.5f}",
    ]
    footer_lines = [
        "ERROR = mean absolute RGB difference per pixel. Fixed display scale 0.000-0.250; "
        "higher values are clipped.",
        "BOTTOM THIRD = bottom floor(H/3) rows (at least one row). SSIM uses an "
        "11x11 Gaussian window (sigma 1.5).",
    ]

    body_font = _font(16)
    label_font = _font(15)
    small_font = _font(13)
    line_height = 22
    small_line_height = 19
    margin = 18
    gap = 12
    label_height = 22
    bar_height = 9
    content_width = 3 * panel_width + 2 * gap
    background = (246, 246, 246)
    ink = (22, 22, 22)
    muted = (75, 75, 75)

    probe = ImageDraw.Draw(Image.new("RGB", (1, 1), background))
    widths = [probe.textlength(line, font=body_font) for line in header_lines]
    widths += [probe.textlength(line, font=small_font) for line in footer_lines]
    widths.append(probe.textlength("0.250+ (clipped)", font=small_font))
    sheet_width = int(max(content_width + 2 * margin, max(widths) + 2 * margin))

    header_height = len(header_lines) * line_height
    footer_height = len(footer_lines) * small_line_height
    sheet_height = (
        margin
        + header_height
        + 6
        + label_height
        + 4
        + panel_height
        + 8
        + bar_height
        + small_line_height
        + 4
        + footer_height
        + margin
    )
    sheet = Image.new("RGB", (sheet_width, sheet_height), background)
    draw = ImageDraw.Draw(sheet)

    cursor_y = margin
    for line in header_lines:
        draw.text((margin, cursor_y), line, font=body_font, fill=ink)
        cursor_y += line_height
    cursor_y += 6

    column_x = [margin, margin + panel_width + gap, margin + 2 * (panel_width + gap)]
    labels = ["REAL", "RENDER", "ABS ERROR (fixed scale)"]
    for x_position, label in zip(column_x, labels):
        draw.text((x_position, cursor_y), label, font=label_font, fill=ink)
    cursor_y += label_height + 4

    sheet.paste(real_small, (column_x[0], cursor_y))
    sheet.paste(pred_small, (column_x[1], cursor_y))
    sheet.paste(error_small, (column_x[2], cursor_y))
    cursor_y += panel_height + 8

    # A fixed-scale colour bar below the error panel.
    bar_values = np.linspace(0.0, ERROR_DISPLAY_MAX, 256, dtype=np.float64)[None, :]
    bar_rgb = _error_rgb(bar_values)
    bar_image = Image.fromarray(bar_rgb).resize((max(1, panel_width), bar_height), Image.NEAREST)
    bar_x = column_x[2]
    sheet.paste(bar_image, (bar_x, cursor_y))
    tick_y = cursor_y + bar_height + 1
    draw.text((bar_x, tick_y), "0.000", font=small_font, fill=muted)
    right_label = "0.250+ (clipped)"
    right_width = draw.textlength(right_label, font=small_font)
    draw.text(
        (bar_x + panel_width - right_width, tick_y),
        right_label,
        font=small_font,
        fill=muted,
    )
    cursor_y = tick_y + small_line_height + 4

    for line in footer_lines:
        draw.text((margin, cursor_y), line, font=small_font, fill=muted)
        cursor_y += small_line_height

    destination.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(destination, format="PNG")


def _metrics_definitions() -> dict[str, Any]:
    return {
        "rgb": "PIL convert('RGB'); alpha, if present, is discarded; values normalized to [0, 1]",
        "psnr": "10*log10(1/mse) over RGB; psnr_db is null when mse is exactly zero "
        "(psnr_status='infinite', strict JSON has no Infinity)",
        "ssim": {
            "window": [SSIM_WINDOW, SSIM_WINDOW],
            "gaussian_sigma": SSIM_SIGMA,
            "data_range": 1.0,
            "c1": SSIM_C1,
            "c2": SSIM_C2,
            "border": "replicate",
            "aggregation": "mean over RGB channels and all pixels",
        },
        "edge_gradient_mae": "mean absolute difference of 3x3 gradient magnitudes on "
        "Rec.709 luma; 1/8-normalized kernels; replicate border",
        "bottom_third": "bottom max(1, floor(height/3)) rows, evaluated as a separate crop",
        "identical": "exact equality of decoded 8-bit RGB arrays",
    }


def _display_definition() -> dict[str, Any]:
    return {
        "error_map": "per-pixel mean absolute RGB difference in [0, 1]",
        "fixed_scale": [0.0, ERROR_DISPLAY_MAX],
        "clip_above_scale": True,
        "colormap": "fixed dark-purple-orange-pale heat map",
        "panel_fit": "same isotropic thumbnail scale for all three panels of a view",
    }


def _no_samples_report() -> dict[str, Any]:
    return {
        "schema": SCHEMA,
        "status": "no_samples",
        "paired_views": 0,
        "identical_views": 0,
        "counts": {"real_images": 0, "render_images": 0},
        "metrics": _metrics_definitions(),
        "display": _display_definition(),
        "views": [],
        "summary": None,
    }


def _summarize(views: list[dict[str, Any]]) -> dict[str, Any]:
    summary: dict[str, Any] = {}
    for region_name in ("full", "bottom_third"):
        regions = [view["metrics"][region_name] for view in views]
        psnr_values = [region["psnr_db"] for region in regions if region["psnr_db"] is not None]
        summary[region_name] = {
            "psnr_db_mean_finite": (
                sum(psnr_values) / len(psnr_values) if psnr_values else None
            ),
            "psnr_db_finite_views": len(psnr_values),
            "psnr_db_infinite_views": len(regions) - len(psnr_values),
            "ssim_mean": sum(region["ssim"] for region in regions) / len(regions),
            "edge_gradient_mae_mean": sum(
                region["edge_gradient_mae"] for region in regions
            )
            / len(regions),
        }
    return summary


def _write_report(path: Path, report: dict[str, Any]) -> None:
    temporary = path.with_name(path.name + ".tmp")
    with temporary.open("w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=True, allow_nan=False, indent=2)
        handle.write("\n")
    temporary.replace(path)


def _ensure_output_directory(directory: Path) -> None:
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ViewsInputError(
            "output_error", f"cannot create output directory: {exc.__class__.__name__}"
        ) from exc
    if not directory.is_dir():
        raise ViewsInputError("output_error", "output path is not a directory")


def evaluate(real_dir: Path, pred_dir: Path, output_dir: Path) -> dict[str, Any]:
    real_images = _scan_images(real_dir)
    pred_images = _scan_images(pred_dir)
    pairs = _make_pairs(real_images, pred_images)
    if not pairs:
        _ensure_output_directory(output_dir)
        report = _no_samples_report()
        _write_report(output_dir / "report.json", report)
        return report

    _validate_pairs(pairs)
    _ensure_output_directory(output_dir)

    views: list[dict[str, Any]] = []
    for index, (stem, real_path, pred_path) in enumerate(pairs, start=1):
        real = _load_rgb(real_path)
        pred = _load_rgb(pred_path)
        if real.shape != pred.shape:
            raise ViewsInputError(
                "size_mismatch",
                f"decoded size mismatch for stem {stem!r}: {real.shape[1]}x{real.shape[0]} "
                f"versus {pred.shape[1]}x{pred.shape[0]}",
            )

        height = real.shape[0]
        bottom_rows = max(1, height // 3)
        bottom_top = height - bottom_rows
        full = _region_metrics(real, pred, 0)
        bottom = _region_metrics(real[bottom_top:], pred[bottom_top:], bottom_top)

        sheet_relative = f"sheets/{index:04d}.png"
        _write_sheet(
            output_dir / sheet_relative,
            real,
            pred,
            full,
            bottom,
            index,
        )
        view_identical = bool(full["identical"])
        views.append(
            {
                "index": index,
                "stem": stem,
                "real_file": real_path.name,
                "render_file": pred_path.name,
                "status": "identical" if view_identical else "evaluated",
                "identical": view_identical,
                "width": real.shape[1],
                "height": height,
                "metrics": {"full": full, "bottom_third": bottom},
                "sheet": sheet_relative,
            }
        )

    identical_views = sum(1 for view in views if view["identical"])
    report = {
        "schema": SCHEMA,
        "status": "identical" if identical_views == len(views) else "ok",
        "paired_views": len(views),
        "identical_views": identical_views,
        "counts": {"real_images": len(real_images), "render_images": len(pred_images)},
        "metrics": _metrics_definitions(),
        "display": _display_definition(),
        "views": views,
        "summary": _summarize(views),
    }
    _write_report(output_dir / "report.json", report)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Evaluate paired real and rendered views. Fails on size mismatch, "
            "unpaired images, duplicate stems or undecodable images."
        ),
        usage="python views.py REAL_DIR PRED_DIR OUTPUT_DIR",
    )
    parser.add_argument("real_dir", type=Path)
    parser.add_argument("pred_dir", type=Path)
    parser.add_argument("output_dir", type=Path)
    args = parser.parse_args(argv)

    try:
        report = evaluate(args.real_dir, args.pred_dir, args.output_dir)
    except ViewsInputError as exc:
        print(f"rejected [{exc.code}]: {exc.detail}", file=sys.stderr)
        return 2

    print(
        f"status={report['status']} paired_views={report['paired_views']} "
        f"identical_views={report['identical_views']} "
        f"report={args.output_dir / 'report.json'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
