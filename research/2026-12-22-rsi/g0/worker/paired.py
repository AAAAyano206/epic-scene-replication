#!/usr/bin/env python3
"""Calibrate injected semantic faults against a same-settings round trip."""

from __future__ import annotations

import json
from pathlib import Path

import cv2 as cv
import numpy as np

cv.setNumThreads(1)
ROOT = Path(__file__).resolve().parents[1]
EXPECTED = {
    "fault-rear-jump": [40, 44],
    "fault-damage-creep": [58, 81],
    "fault-early-spark": [30, 34],
}


def decode(path: Path) -> list[np.ndarray]:
    cap = cv.VideoCapture(str(path))
    result = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        result.append(frame)
    cap.release()
    assert len(result) == 96
    return result


def main() -> None:
    folder = ROOT.parents[2] / ".runtime/rsi-g0-injected"
    reference = decode(folder / "control-roundtrip.mp4")
    report = {
        "schema": "rsi-g0-paired-fault-calibration-v1",
        "threshold": {
            "changed_fraction": 0.001,
            "pixel_definition": "maximum BGR absolute difference greater than 12",
        },
        "cases": {},
        "limitation": "paired difference localizes injected faults only; generated candidates are not pixel-aligned",
    }
    for name, expected in EXPECTED.items():
        candidate = decode(folder / f"{name}.mp4")
        fractions = []
        means = []
        for base, current in zip(reference, candidate):
            delta = cv.absdiff(base, current).max(axis=2)
            fractions.append(float((delta > 12).mean()))
            means.append(float(delta.mean()))
        detected = [index for index, value in enumerate(fractions) if value > 0.001]
        expected_set = set(range(expected[0], expected[1] + 1))
        true_positive = sorted(expected_set.intersection(detected))
        report["cases"][name] = {
            "expected_frames": expected,
            "detected_frames": detected,
            "expected_frames_detected": len(true_positive),
            "expected_frame_count": len(expected_set),
            "peak_changed_fraction": round(max(fractions), 6),
            "peak_mean_absolute_difference": round(max(means), 5),
            "detected_expected_window": len(true_positive) == len(expected_set),
        }
    (ROOT / "evidence/paired-calibration.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
