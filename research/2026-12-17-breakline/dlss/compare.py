"""Measure temporal behavior of DLSS against a same-input Lanczos control."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np


cv2.setNumThreads(1)


def luma(image: np.ndarray) -> np.ndarray:
    rgb = np.maximum(image[..., :3].astype(np.float32), 0)
    return np.log1p(rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722)


def warp(previous: np.ndarray, motion: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    height, width = previous.shape
    y, x = np.mgrid[:height, :width].astype(np.float32)
    map_x = x + motion[..., 0]
    map_y = y + motion[..., 1]
    valid = (map_x >= 0) & (map_x <= width - 1) & (map_y >= 0) & (map_y <= height - 1)
    sample = cv2.remap(
        previous,
        map_x,
        map_y,
        interpolation=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_CONSTANT,
        borderValue=0,
    )
    return sample, valid


def residual(previous: np.ndarray, current: np.ndarray, motion: np.ndarray) -> dict:
    history, valid = warp(previous, motion)
    values = np.abs(current - history)[valid]
    return {
        "median": float(np.median(values)),
        "mean": float(values.mean()),
        "p95": float(np.percentile(values, 95)),
    }


def sharpness(image: np.ndarray) -> float:
    return float(cv2.Laplacian(image, cv2.CV_32F).var())


def compare(root: Path, lanczos_dir: Path | None = None) -> dict:
    meta = json.loads((root / "input.json").read_text())
    in_w, in_h = int(meta["width"]), int(meta["height"])
    out_w, out_h = int(meta["output_width"]), int(meta["output_height"])
    scale_x, scale_y = out_w / in_w, out_h / in_h
    if abs(scale_x - scale_y) > 1e-8:
        raise ValueError("comparison requires a uniform output scale")
    previous = {}
    rows = []
    if lanczos_dir is not None:
        lanczos_dir.mkdir(parents=True, exist_ok=True)
        (lanczos_dir / "input.json").write_text(json.dumps(meta, indent=2) + "\n")
    for frame in meta["frames"]:
        stem = frame["stem"]
        low = np.fromfile(root / f"{stem}.rgba", dtype="<f2").reshape(in_h, in_w, 4).astype(np.float32)
        dlss = np.fromfile(root / f"{stem}.out", dtype="<f2").reshape(out_h, out_w, 4).astype(np.float32)
        lanczos = cv2.resize(low, (out_w, out_h), interpolation=cv2.INTER_LANCZOS4)
        if lanczos_dir is not None:
            np.asarray(lanczos, dtype="<f2").tofile(lanczos_dir / f"{stem}.out")
        motion = np.fromfile(root / f"{stem}.mv", dtype="<f2").reshape(in_h, in_w, 2).astype(np.float32)
        motion = cv2.resize(motion, (out_w, out_h), interpolation=cv2.INTER_LINEAR)
        motion[..., 0] *= scale_x
        motion[..., 1] *= scale_y
        images = {"dlss": luma(dlss), "lanczos": luma(lanczos)}
        record = {
            "stem": stem,
            "reset": bool(frame["reset"]),
            "dlss_sharpness": sharpness(images["dlss"]),
            "lanczos_sharpness": sharpness(images["lanczos"]),
        }
        if previous and not frame["reset"]:
            for name, image in images.items():
                record[f"{name}_temporal"] = residual(previous[name], image, motion)
        rows.append(record)
        previous = images
    temporal = [row for row in rows if "dlss_temporal" in row]
    summary = {
        "frames": len(rows),
        "temporal_pairs": len(temporal),
        "dlss_temporal_mean": float(np.mean([row["dlss_temporal"]["mean"] for row in temporal])) if temporal else None,
        "lanczos_temporal_mean": float(np.mean([row["lanczos_temporal"]["mean"] for row in temporal])) if temporal else None,
        "dlss_sharpness_mean": float(np.mean([row["dlss_sharpness"] for row in rows])),
        "lanczos_sharpness_mean": float(np.mean([row["lanczos_sharpness"] for row in rows])),
        "interpretation": "Lower temporal residual is better only when motion and depth are valid; this metric does not prove absence of ghosting.",
        "rows": rows,
    }
    return summary


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--report", type=Path)
    parser.add_argument("--lanczos-dir", type=Path)
    args = parser.parse_args()
    report = compare(args.root, args.lanczos_dir)
    text = json.dumps(report, indent=2) + "\n"
    if args.report:
        args.report.write_text(text)
    print(json.dumps({key: report[key] for key in report if key not in {"rows", "interpretation"}}))


if __name__ == "__main__":
    main()
