#!/usr/bin/env python3
"""Measure photographic cues from private reference footage without exporting pixels.

The output contains aggregate image statistics and shot identifiers only.  The
reference movie is never copied into the experiment directory.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np


SHOT_GROUPS = {
    "glass_and_tyres": (53, 54, 81, 152),
    "vault_and_collision": (160, 164, 166, 167, 168),
    "low_tracking_and_fragments": (174, 349, 359),
}


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def frame_at(capture: cv.VideoCapture, index: int) -> np.ndarray:
    capture.set(cv.CAP_PROP_POS_FRAMES, index)
    ok, image = capture.read()
    if not ok:
        raise RuntimeError(f"could not decode frame {index}")
    return image


def image_stats(image: np.ndarray) -> dict[str, float]:
    grey = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
    small = cv.resize(grey, (426, 240), interpolation=cv.INTER_AREA)
    gx = cv.Sobel(small, cv.CV_32F, 1, 0, ksize=3)
    gy = cv.Sobel(small, cv.CV_32F, 0, 1, ksize=3)
    magnitude = cv.magnitude(gx, gy)
    return {
        "luma_mean": float(small.mean()),
        "luma_p99": float(np.percentile(small, 99)),
        "laplacian_variance": float(cv.Laplacian(small, cv.CV_32F).var()),
        "gradient_p90": float(np.percentile(magnitude, 90)),
        "dark_fraction": float(np.mean(small < 32)),
        "highlight_fraction": float(np.mean(small > 224)),
    }


def flow_stats(before: np.ndarray, after: np.ndarray) -> dict[str, float]:
    a = cv.resize(cv.cvtColor(before, cv.COLOR_BGR2GRAY), (426, 240), interpolation=cv.INTER_AREA)
    b = cv.resize(cv.cvtColor(after, cv.COLOR_BGR2GRAY), (426, 240), interpolation=cv.INTER_AREA)
    flow = cv.calcOpticalFlowFarneback(a, b, None, 0.5, 3, 21, 3, 5, 1.2, 0)
    magnitude, angle = cv.cartToPolar(flow[..., 0], flow[..., 1])
    moving = magnitude > np.percentile(magnitude, 55)
    if not np.any(moving):
        moving = np.ones_like(magnitude, dtype=bool)
    # Coherence is one for a uniform direction and tends to zero for mixed motion.
    vector = np.exp(1j * angle[moving])
    return {
        "flow_median_half_resolution_px": float(np.median(magnitude[moving])),
        "flow_p90_half_resolution_px": float(np.percentile(magnitude[moving], 90)),
        "flow_direction_coherence": float(np.abs(vector.mean())),
    }


def summarize(rows: list[dict], keys: list[str]) -> dict[str, dict[str, float]]:
    result = {}
    for key in keys:
        values = np.asarray([row[key] for row in rows], np.float64)
        result[key] = {
            "median": float(np.median(values)),
            "minimum": float(values.min()),
            "maximum": float(values.max()),
        }
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--shots", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    with args.shots.open(encoding="utf-8-sig", newline="") as handle:
        shots = {int(row["镜号"]): row for row in csv.DictReader(handle)}
    selected = sorted({shot for values in SHOT_GROUPS.values() for shot in values})

    capture = cv.VideoCapture(str(args.reference))
    if not capture.isOpened():
        raise RuntimeError("reference could not be opened")
    fps = float(capture.get(cv.CAP_PROP_FPS))
    width = int(capture.get(cv.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv.CAP_PROP_FRAME_HEIGHT))
    count = int(capture.get(cv.CAP_PROP_FRAME_COUNT))

    measurements = []
    for shot in selected:
        row = shots[shot]
        start = int(row["入帧"])
        end = int(row["出帧不含"])
        middle = (start + end) // 2
        before = frame_at(capture, max(start, middle - 1))
        centre = frame_at(capture, middle)
        after = frame_at(capture, min(end - 1, middle + 1))
        item = {
            "shot": shot,
            "start_timecode": row["入点分秒帧"],
            "duration_seconds": round((end - start) / fps, 6),
            "description": row["可见动作与构图"],
            **image_stats(centre),
            **flow_stats(before, after),
        }
        measurements.append(item)
    capture.release()

    numeric = [
        "luma_mean",
        "luma_p99",
        "laplacian_variance",
        "gradient_p90",
        "dark_fraction",
        "highlight_fraction",
        "flow_median_half_resolution_px",
        "flow_p90_half_resolution_px",
        "flow_direction_coherence",
    ]
    report = {
        "schema": "silverprint-private-reference-statistics-v1",
        "reference": {
            "sha256": sha256(args.reference),
            "width": width,
            "height": height,
            "fps": fps,
            "frames": count,
            "pixels_exported": False,
        },
        "shot_groups": {key: list(value) for key, value in SHOT_GROUPS.items()},
        "measurements": measurements,
        "summary": summarize(measurements, numeric),
        "limits": [
            "Optical flow is an image-space diagnostic, not measured camera or object velocity.",
            "Compression, sharpening and unknown post-production prevent recovery of an exact shutter angle.",
            "The samples come from different shots and are not one continuous physical trajectory.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report["summary"], ensure_ascii=False, indent=2))


if __name__ == "__main__":
    cv.setNumThreads(1)
    main()
