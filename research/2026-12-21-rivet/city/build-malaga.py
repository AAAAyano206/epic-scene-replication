#!/usr/bin/env python3
"""Fuse the CC BY 4.0 Málaga rectified stereo route into Gaussian samples."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

import cv2 as cv
import numpy as np


FX = FY = 621.18428
CX, CY = 404.00760, 309.05989
BASELINE_M = 0.119471
STAMP = re.compile(r"_([0-9]+\.[0-9]+)_left\.jpg$")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def interpolate(t: np.ndarray, values: np.ndarray, query: float) -> np.ndarray:
    return np.asarray([np.interp(query, t, values[:, column]) for column in range(values.shape[1])])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seconds", type=float, default=20.0)
    parser.add_argument("--stride", type=int, default=2, help="stereo frame stride")
    parser.add_argument("--pixel-step", type=int, default=3)
    parser.add_argument("--maximum", type=int, default=4_000_000)
    parser.add_argument("--seed", type=int, default=386816)
    parser.add_argument("--archive", type=Path)
    args = parser.parse_args()
    root = args.dataset.resolve()
    images = root / "malaga-urban-dataset-extract-04_rectified_800x600_Images"
    gps_file = root / "malaga-urban-dataset-extract-04_all-sensors_GPS.txt"
    gps = np.loadtxt(gps_file, comments="%")
    gps_t, gps_xy = gps[:, 0], gps[:, 8:10]
    files = sorted(images.glob("*_left.jpg"))
    if len(files) != 645:
        raise ValueError((images, len(files)))
    t0 = gps_t[0]
    chosen = [path for path in files if (match := STAMP.search(path.name)) and float(match.group(1)) <= t0 + args.seconds]
    chosen = chosen[::args.stride]
    if len(chosen) < 20:
        raise ValueError(len(chosen))
    # Align the straight entry road with target +Y.
    origin = interpolate(gps_t, gps_xy, t0)
    # Use only the straight approach to establish the world basis.  The full
    # 20 s selection reaches the roundabout, whose turn would otherwise rotate
    # the complete field away from the collision camera's entry direction.
    direction = interpolate(gps_t, gps_xy, t0 + min(args.seconds, 10.0)) - origin
    direction /= np.linalg.norm(direction)
    right = np.array((direction[1], -direction[0]))
    matcher = cv.StereoSGBM_create(
        minDisparity=0, numDisparities=128, blockSize=5,
        P1=8 * 25, P2=32 * 25, disp12MaxDiff=1,
        uniquenessRatio=8, speckleWindowSize=80, speckleRange=2,
        preFilterCap=31, mode=cv.STEREO_SGBM_MODE_SGBM_3WAY,
    )
    yy, xx = np.mgrid[0:600:args.pixel_step, 0:800:args.pixel_step]
    xyz_parts, rgb_parts, scale_parts, frame_rows = [], [], [], []
    for index, left_path in enumerate(chosen):
        timestamp = float(STAMP.search(left_path.name).group(1))
        right_path = Path(str(left_path).replace("_left.jpg", "_right.jpg"))
        left, right_image = cv.imread(str(left_path)), cv.imread(str(right_path))
        if left is None or right_image is None:
            raise ValueError(left_path)
        disparity = matcher.compute(cv.cvtColor(left, cv.COLOR_BGR2GRAY), cv.cvtColor(right_image, cv.COLOR_BGR2GRAY)).astype(np.float32) / 16.0
        disp = disparity[::args.pixel_step, ::args.pixel_step]
        depth = FX * BASELINE_M / np.maximum(disp, 0.25)
        texture = cv.Laplacian(cv.cvtColor(left, cv.COLOR_BGR2GRAY), cv.CV_32F)[::args.pixel_step, ::args.pixel_step]
        good = (disp > 1.55) & (depth > 1.3) & (depth < 47.0) & (np.abs(texture) > 1.2) & (yy > 42)
        z = depth[good]
        x_camera = (xx[good] - CX) * z / FX
        y_camera = (yy[good] - CY) * z / FY
        position = interpolate(gps_t, gps_xy, timestamp)
        # Source and target both use a metric Z-up world.  Camera height is
        # fixed because the GPS altitude in this extract is too noisy.
        planar = position + x_camera[:, None] * right + z[:, None] * direction
        relative = planar - origin
        # The collision camera travels along X≈10 m while looking across the
        # avenue.  Put the original sensor rail on that same metric line.
        target = np.column_stack((relative @ right + 10.0, relative @ direction - 13.0, 1.55 - y_camera)).astype(np.float32)
        colour = left[::args.pixel_step, ::args.pixel_step][good][:, ::-1].astype(np.float32) / 255.0
        radius = np.clip(z * args.pixel_step / FX * 0.38, 0.012, 0.085).astype(np.float32)
        plausible = (target[:, 2] > -0.45) & (target[:, 2] < 20.5)
        target, colour, radius, z = target[plausible], colour[plausible], radius[plausible], z[plausible]
        xyz_parts.append(target);rgb_parts.append(colour);scale_parts.append(radius)
        frame_rows.append((timestamp, len(target), float(np.median(z)), float(np.percentile(z, 95))))
        if not index % 20:
            print(index, left_path.name, len(target), flush=True)
    xyz = np.concatenate(xyz_parts)
    rgb = np.concatenate(rgb_parts)
    radius = np.concatenate(scale_parts)
    if len(xyz) > args.maximum:
        selected = np.sort(np.random.default_rng(args.seed).choice(len(xyz), args.maximum, replace=False))
        xyz, rgb, radius = xyz[selected], rgb[selected], radius[selected]
    scale = np.repeat(radius[:, None], 3, axis=1)
    quaternion = np.zeros((len(xyz), 4), np.float32);quaternion[:, 0] = 1
    opacity = np.full((len(xyz), 1), 0.62, np.float32)
    packed = np.column_stack((xyz, scale, quaternion, rgb, opacity)).astype(np.float32)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    packed.tofile(args.output)
    np.savetxt(args.output.with_suffix(".frames.tsv"), frame_rows, fmt=("%.6f", "%d", "%.4f", "%.4f"), delimiter="\t", header="timestamp\tpoints\tmedian_depth_m\tp95_depth_m")
    report = {
        "schema": "rivet-malaga-stereo-gaussians-v1",
        "source": "Málaga Urban Dataset Extract 04",
        "license": "CC BY 4.0",
        "credit": "The Málaga Urban Dataset, Blanco-Claraco, Moreno-Dueñas and González-Jiménez",
        "frames": len(chosen), "duration_s": args.seconds,
        "stereo_resolution": [800, 600], "fx_px": FX, "baseline_m": BASELINE_M,
        "gps_samples": len(gps), "route_origin": origin.tolist(), "route_forward": direction.tolist(),
        "gaussians": len(packed),
        "bounds_m": [xyz.min(0).tolist(), xyz.max(0).tolist()],
        "colour_percentiles": np.percentile(rgb, (1, 50, 99), axis=0).tolist(),
        "scale_percentiles_m": np.percentile(radius, (1, 50, 99)).tolist(),
        "input_sha256": {gps_file.name: sha256(gps_file)},
        "archive_sha256": sha256(args.archive) if args.archive else None,
        "output_sha256": sha256(args.output),
        "limits": [
            "Camera poses use interpolated 2 Hz GPS positions and the straight-entry route direction.",
            "Depth is rectified stereo SGBM; the five laser streams are not fused in this first field.",
            "Moving traffic can leave isolated samples and requires a temporal outlier pass before final use.",
            "Gaussian scale is the image-space footprint, not a trained covariance.",
        ],
    }
    args.output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("frames", "gaussians", "bounds_m", "output_sha256")}, indent=2))


if __name__ == "__main__":
    main()
