"""Prepare the Helsinki field for the 690-frame Braid camera path.

This step removes unsupported alpha wisps and repairs only one-pixel holes
enclosed by measured splats.  It never copies a facade to a second world
location and deliberately excludes the two PandaSet placements.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_INPUT = ROOT / ".runtime/parallax/helsinki"
DEFAULT_OUTPUT = ROOT / ".runtime/braid/city"
FRAMES = 690
DEPTH_SCALE = 650.0 / 65535.0


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def prepare(rgba: np.ndarray, depth_raw: np.ndarray) -> tuple[np.ndarray, dict[str, int]]:
    if rgba.shape != (624, 1344, 4) or depth_raw.shape != (624, 1344):
        raise ValueError((rgba.shape, depth_raw.shape))
    alpha = rgba[..., 3]
    valid_depth = (depth_raw > 0) & (depth_raw < 65535)

    # Reject isolated halos.  The source projector already performs one support
    # pass, but the mixed field adds a few sub-pixel fragments at facade edges.
    support = cv.boxFilter((alpha > 3).astype(np.uint8), -1, (3, 3), normalize=False)
    keep = (alpha > 3) & valid_depth & (support >= 2)

    # Fill only a single-pixel cavity surrounded on all four sides.  Colour and
    # depth are the median of measured neighbours at the same projection.  This
    # closes rasterisation pinholes without hallucinating an unobserved facade.
    cross = cv.getStructuringElement(cv.MORPH_CROSS, (3, 3))
    enclosed = cv.morphologyEx(keep.astype(np.uint8), cv.MORPH_CLOSE, cross) > 0
    fill = enclosed & ~keep & valid_depth
    colour = rgba[..., :3].copy()
    out_depth = depth_raw.copy()
    if fill.any():
        for channel in range(3):
            local = cv.medianBlur(colour[..., channel], 3)
            colour[..., channel][fill] = local[fill]
        local_depth = cv.medianBlur(out_depth, 3)
        out_depth[fill] = local_depth[fill]

    out = np.dstack((colour, np.where(keep, alpha, np.where(fill, 24, 0)).astype(np.uint8)))
    metres = out_depth.astype(np.float32) * DEPTH_SCALE
    active = out[..., 3] > 3
    near = active & (metres >= 8.0) & (metres < 24.0)
    return out, {
        "raw_pixels": int((alpha > 3).sum()),
        "retained_pixels": int(active.sum()),
        "near_pixels_8_to_24m": int(near.sum()),
        "pinholes_filled": int(fill.sum()),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    source = args.input.resolve()
    output = args.output.resolve()
    target = output / "frames"
    target.mkdir(parents=True, exist_ok=True)
    rows = []
    for frame in range(FRAMES):
        stem = f"{frame:04d}"
        rgba_path = source / "frames" / f"{stem}.png"
        depth_path = source / "frames" / f"{stem}.depth.png"
        rgba = cv.imread(str(rgba_path), cv.IMREAD_UNCHANGED)
        depth = cv.imread(str(depth_path), cv.IMREAD_UNCHANGED)
        if rgba is None or depth is None:
            raise FileNotFoundError(stem)
        image, stats = prepare(rgba, depth)
        cv.imwrite(str(target / f"{stem}.png"), image, [cv.IMWRITE_PNG_COMPRESSION, 3])
        cv.imwrite(str(target / f"{stem}.depth.png"), depth, [cv.IMWRITE_PNG_COMPRESSION, 3])
        rows.append({"frame": frame, **stats})
        if frame % 100 == 0:
            print(frame, flush=True)

    projection = json.loads((source / "projection.json").read_text())
    pixels = 624 * 1344
    summary = {
        "schema": "braid-measured-city-preparation-v1",
        "input_projection_sha256": digest(source / "projection.json"),
        "source_projection": projection,
        "frames": FRAMES,
        "resolution": [1344, 624],
        "retained_fraction_mean": float(np.mean([r["retained_pixels"] / pixels for r in rows])),
        "retained_fraction_min": float(np.min([r["retained_pixels"] / pixels for r in rows])),
        "near_fraction_mean": float(np.mean([r["near_pixels_8_to_24m"] / pixels for r in rows])),
        "pinholes_filled": int(sum(r["pinholes_filled"] for r in rows)),
        "processing": "support rejection and enclosed one-pixel raster pinhole repair",
        "placement_count": {"Helsinki": 1},
        "limitations": [
            "Helsinki is dominated by aerial photogrammetry.",
            "Frames 0 through 48 have no visible Helsinki splats at the safe fixed placement.",
            "No new ground-level capture was available, so this is not a complete single-site reconstruction.",
            "Dynamic foreground protection remains the responsibility of the parent depth compositor.",
        ],
        "per_frame": rows,
    }
    (output / "projection.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps({key: summary[key] for key in ("frames", "retained_fraction_mean", "near_fraction_mean", "pinholes_filled")}))


if __name__ == "__main__":
    main()
