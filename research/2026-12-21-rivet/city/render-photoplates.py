#!/usr/bin/env python3
"""Register licensed Málaga stereo photographs to the locked shot timeline.

This is a photographic fallback, not a novel-view 3DGS renderer. It maps target
camera travel to measured GPS route distance, matches the target lens field of
view, and exports stereo-derived depth in the project's 16-bit convention.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import time

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
CAMERAS = ROOT / "research/2026-12-21-rivet/evidence/camera.tsv"
WIDTH, HEIGHT = 1344, 624
SOURCE_WIDTH, SOURCE_HEIGHT = 800, 600
FX = 621.18428
BASELINE_M = 0.119471
DEPTH_MAX_M = 650.0
STAMP = re.compile(r"_([0-9]+\.[0-9]+)_left\.jpg$")


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def interpolate(t: np.ndarray, values: np.ndarray, query: np.ndarray) -> np.ndarray:
    return np.column_stack([np.interp(query, t, values[:, column]) for column in range(values.shape[1])])


def crop_for_lens(image: np.ndarray, lens_mm: float, vertical_offset: float, interpolation: int) -> np.ndarray:
    crop_width = int(np.clip(round(FX * 36.0 / lens_mm), 420, SOURCE_WIDTH))
    crop_height = int(round(crop_width * HEIGHT / WIDTH))
    x0 = (SOURCE_WIDTH - crop_width) // 2
    centre_y = SOURCE_HEIGHT * 0.50 + vertical_offset
    y0 = int(np.clip(round(centre_y - crop_height / 2), 0, SOURCE_HEIGHT - crop_height))
    crop = image[y0:y0 + crop_height, x0:x0 + crop_width]
    return cv.resize(crop, (WIDTH, HEIGHT), interpolation=interpolation)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("dataset", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--frames", default="")
    args = parser.parse_args()
    root = args.dataset.resolve()
    image_root = root / "malaga-urban-dataset-extract-04_rectified_800x600_Images"
    gps_path = root / "malaga-urban-dataset-extract-04_all-sensors_GPS.txt"
    left_paths = sorted(image_root.glob("*_left.jpg"))
    if len(left_paths) != 645:
        raise ValueError((image_root, len(left_paths)))
    timestamps = np.asarray([float(STAMP.search(path.name).group(1)) for path in left_paths])
    gps = np.loadtxt(gps_path, comments="%")
    route = interpolate(gps[:, 0], gps[:, 8:10], timestamps)
    route_distance = np.r_[0.0, np.linalg.norm(np.diff(route, axis=0), axis=1).cumsum()]
    cameras = np.loadtxt(CAMERAS)
    if cameras.shape != (690, 8):
        raise ValueError(cameras.shape)
    target_distance = np.maximum.accumulate(cameras[:, 2] - cameras[0, 2])
    selected = np.searchsorted(route_distance, target_distance, side="left")
    selected = np.clip(selected, 0, len(left_paths) - 1)
    requested = [int(value) for value in args.frames.split(",") if value]
    requested = requested or list(range(len(cameras)))
    args.output.mkdir(parents=True, exist_ok=True)
    matcher = cv.StereoSGBM_create(
        minDisparity=0, numDisparities=128, blockSize=5,
        P1=8 * 25, P2=32 * 25, disp12MaxDiff=1,
        uniquenessRatio=8, speckleWindowSize=80, speckleRange=2,
        preFilterCap=31, mode=cv.STEREO_SGBM_MODE_SGBM_3WAY,
    )
    mapping = []
    started = time.monotonic()
    for target_index in requested:
        source_index = int(selected[target_index])
        left_path = left_paths[source_index]
        right_path = Path(str(left_path).replace("_left.jpg", "_right.jpg"))
        left = cv.imread(str(left_path), cv.IMREAD_COLOR)
        right = cv.imread(str(right_path), cv.IMREAD_COLOR)
        if left is None or right is None:
            raise ValueError(left_path)
        disparity = matcher.compute(cv.cvtColor(left, cv.COLOR_BGR2GRAY), cv.cvtColor(right, cv.COLOR_BGR2GRAY)).astype(np.float32) / 16.0
        depth = FX * BASELINE_M / np.maximum(disparity, 0.25)
        depth[disparity <= 1.55] = DEPTH_MAX_M
        vertical_offset = 46.0 * np.clip((cameras[target_index, 3] - 1.55) / 5.6, 0.0, 1.0)
        colour = crop_for_lens(left, float(cameras[target_index, 7]), vertical_offset, cv.INTER_LANCZOS4)
        distance = crop_for_lens(depth, float(cameras[target_index, 7]), vertical_offset, cv.INTER_NEAREST)
        encoded = np.clip(np.rint(distance / DEPTH_MAX_M * 65535.0), 0, 65535).astype(np.uint16)
        bgra = np.concatenate((colour, np.full((HEIGHT, WIDTH, 1), 255, np.uint8)), axis=2)
        cv.imwrite(str(args.output / f"{target_index:04d}.png"), bgra, [cv.IMWRITE_PNG_COMPRESSION, 2])
        cv.imwrite(str(args.output / f"{target_index:04d}.depth.png"), encoded, [cv.IMWRITE_PNG_COMPRESSION, 2])
        mapping.append((target_index, source_index, timestamps[source_index], route_distance[source_index], float(cameras[target_index, 7])))
        if target_index % 100 == 0:
            print(target_index, source_index, round(route_distance[source_index], 2), flush=True)
    table = np.asarray(mapping)
    np.savetxt(args.output.parent / "photoplates.tsv", table, fmt=("%d", "%d", "%.6f", "%.4f", "%.4f"), delimiter="\t", header="frame\tsource_frame\tsource_timestamp\troute_distance_m\tlens_mm")
    report = {
        "schema": "rivet-camera-registered-photoplates-v1",
        "classification": "photographic fallback; not a novel-view 3DGS render",
        "source": "Málaga Urban Dataset Extract 04 rectified stereo",
        "license": "CC BY 4.0",
        "credit": "The Málaga Urban Dataset, Blanco-Claraco, Moreno-Dueñas and González-Jiménez",
        "camera_sha256": sha256(CAMERAS), "gps_sha256": sha256(gps_path),
        "frames": len(requested), "resolution": [WIDTH, HEIGHT],
        "source_frame_range": [int(np.min(table[:, 1])), int(np.max(table[:, 1]))],
        "route_distance_m": [float(np.min(table[:, 3])), float(np.max(table[:, 3]))],
        "depth_encoding": {"type": "uint16", "axis_m_at_65535": DEPTH_MAX_M, "invalid": 65535},
        "render_seconds": time.monotonic() - started,
        "limits": [
            "Images are real rectified photographs registered by route distance and lens crop.",
            "Target camera pitch and lateral offset are not novel-view reprojected.",
            "Stereo depth is suitable for coarse occlusion, not sub-pixel collision contact.",
            "Traffic and pedestrians belong to the source capture and may move between frames.",
        ],
    }
    (args.output.parent / "photoplates.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
