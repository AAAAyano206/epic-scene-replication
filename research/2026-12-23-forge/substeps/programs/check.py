#!/usr/bin/env python3
"""Read-only checks for native substeps and bidirectional replay evidence."""
from __future__ import annotations

import json
from pathlib import Path

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parents[1]
E = HERE / "evidence"


def main() -> None:
    integration = json.loads((E / "integration.json").read_text())
    assert integration["agreement"]["plastic_max_abs_m"] == 0
    assert integration["agreement"]["qpos_max_abs_m"] == 0
    assert integration["piecewise_differentiable"]["holdout"]["increment_rmse_um"] == 0
    assert integration["smooth_approximation"]["accumulated_state_max_abs_mm"] < .3
    state = np.genfromtxt(E / "roof-state-480.csv", delimiter=",", names=True)
    assert len(state) == 480 and np.ptp(state["door_m"][120:]) == 0

    feedback = json.loads((E / "feedback.json").read_text())
    for comparison in feedback["comparisons_to_100"].values():
        assert comparison["max_position_delta_before_tick_190_m"] == 0
        assert comparison["max_position_delta_after_tick_190_m"] > .01
        assert comparison["door_peak_to_peak_after_tick_120_mm"] == 0
    for filename, seconds in (("substep-sync.mp4", 4.0), ("substep-sync-slow.mp4", 16.0)):
        capture = cv.VideoCapture(str(HERE / "outputs" / filename))
        fps, frames = capture.get(cv.CAP_PROP_FPS), capture.get(cv.CAP_PROP_FRAME_COUNT)
        assert abs(frames / fps - seconds) < 1e-3
        assert int(capture.get(cv.CAP_PROP_FRAME_WIDTH)) == 1344
        assert int(capture.get(cv.CAP_PROP_FRAME_HEIGHT)) == 934
        capture.release()
    print("substep evidence checked: native update, approximations, feedback, door and videos")


if __name__ == "__main__":
    main()
