#!/usr/bin/env python3
"""Decode every frame and report the measurable effect of exposure integration."""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import cv2 as cv
import numpy as np


def probe(path: Path) -> dict:
    raw = subprocess.check_output(
        [
            "ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames",
            "-show_entries", "stream=width,height,r_frame_rate,nb_read_frames:format=duration",
            "-of", "json", str(path),
        ]
    )
    return json.loads(raw)


def read(path: Path) -> list[np.ndarray]:
    capture = cv.VideoCapture(str(path))
    images = []
    for index in range(96):
        ok, image = capture.read()
        if not ok:
            raise RuntimeError((path, index))
        images.append(image)
    assert not capture.read()[0]
    capture.release()
    return images


def compare(base_path: Path, exposure_path: Path) -> dict:
    base = read(base_path)
    exposure = read(exposure_path)
    rows = []
    for index, (a, b) in enumerate(zip(base, exposure)):
        ga = cv.cvtColor(a, cv.COLOR_BGR2GRAY)
        gb = cv.cvtColor(b, cv.COLOR_BGR2GRAY)
        difference = cv.absdiff(a, b).max(axis=2)
        rows.append(
            {
                "frame": index,
                "time_seconds": index / 24,
                "absolute_difference_mean_8bit": float(difference.mean()),
                "absolute_difference_p99_8bit": float(np.percentile(difference, 99)),
                "changed_over_6_fraction": float(np.mean(difference > 6)),
                "laplacian_variance_base": float(cv.Laplacian(ga, cv.CV_32F).var()),
                "laplacian_variance_exposure": float(cv.Laplacian(gb, cv.CV_32F).var()),
            }
        )
    strongest = sorted(rows, key=lambda row: row["absolute_difference_mean_8bit"], reverse=True)[:8]
    return {
        "base": str(base_path),
        "exposure": str(exposure_path),
        "sha256": {
            "base": hashlib.sha256(base_path.read_bytes()).hexdigest(),
            "exposure": hashlib.sha256(exposure_path.read_bytes()).hexdigest(),
        },
        "probe": {"base": probe(base_path), "exposure": probe(exposure_path)},
        "frames": rows,
        "summary": {
            "absolute_difference_mean_8bit": float(np.mean([row["absolute_difference_mean_8bit"] for row in rows])),
            "changed_over_6_fraction": float(np.mean([row["changed_over_6_fraction"] for row in rows])),
            "laplacian_variance_ratio": float(
                np.mean([row["laplacian_variance_exposure"] for row in rows])
                / np.mean([row["laplacian_variance_base"] for row in rows])
            ),
            "strongest_frames": strongest,
        },
        "warning": "Global differences and Laplacian energy do not establish photographic realism or absence of local doubled edges.",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--exposure", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    result = compare(args.base, args.exposure)
    args.output.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["summary"], indent=2))


if __name__ == "__main__":
    cv.setNumThreads(1)
    main()
