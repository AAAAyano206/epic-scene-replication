#!/usr/bin/env python3
"""Read-only acceptance checks for the differentiable roof experiment."""
from __future__ import annotations

import json
from pathlib import Path

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parents[1]
E = HERE / "evidence"


def main() -> None:
    parent = np.genfromtxt(
        HERE.parents[1] / "2026-12-23-spindle/free/evidence/states.csv",
        delimiter=",", names=True,
    )
    capture = json.loads((E / "substep-capture.json").read_text())
    assert capture["source_replay_matches_parent_summary"] is True
    assert capture["steps"] == 5760
    for rate in (120, 1440):
        report = json.loads((E / f"calibration-{rate}.json").read_text())
        state = np.genfromtxt(E / f"roof-state-{rate}.csv", delimiter=",", names=True)
        assert len(state) == 480 and np.array_equal(state["tick"], np.arange(480))
        assert np.array_equal(state["door_m"], parent["door"])
        assert np.ptp(state["door_m"][120:]) == 0
        assert report["gradient_check"]["relative_l2_error"] < 1e-6
        assert report["autograd"]["holdout"]["total_rmse_mm"] < report["baseline"]["holdout"]["total_rmse_mm"]
    for name, seconds in (("physics-sync.mp4", 4.0), ("physics-sync-slow.mp4", 16.0)):
        cap = cv.VideoCapture(str(HERE / "outputs" / name))
        fps = cap.get(cv.CAP_PROP_FPS); frames = cap.get(cv.CAP_PROP_FRAME_COUNT)
        assert abs(frames / fps - seconds) < 1e-3
        assert int(cap.get(cv.CAP_PROP_FRAME_WIDTH)) == 1344
        assert int(cap.get(cv.CAP_PROP_FRAME_HEIGHT)) == 934
        cap.release()
    print("physics evidence checked: substeps, gradients, door invariant, caches and videos")


if __name__ == "__main__":
    main()
