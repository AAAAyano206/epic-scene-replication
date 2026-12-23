#!/usr/bin/env python3
"""Read-only checks for the native Rebar replay and comparisons."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parents[1]
O = HERE / "outputs"
E = HERE / "evidence"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def video(path: Path, fps: float, seconds: float, size: tuple[int, int]) -> None:
    capture = cv.VideoCapture(str(path))
    actual_fps = capture.get(cv.CAP_PROP_FPS)
    frames = capture.get(cv.CAP_PROP_FRAME_COUNT)
    actual_size = (int(capture.get(cv.CAP_PROP_FRAME_WIDTH)), int(capture.get(cv.CAP_PROP_FRAME_HEIGHT)))
    assert actual_fps == fps and abs(frames / actual_fps - seconds) < 1e-3
    assert actual_size == size
    capture.release()


def main() -> None:
    render = json.loads((E / "render-090.json").read_text())
    state = ROOT / render["state"]
    contacts = ROOT / render["contacts"]
    assert sha(state) == render["state_sha256"]
    assert sha(contacts) == render["contacts_sha256"]
    data = np.genfromtxt(state, delimiter=",", names=True)
    assert len(data) == 480 and np.ptp(data["door"][120:]) == 0
    assert "not novel-view 3DGS" in render["plate_source"]
    comparison = json.loads((E / "render-comparison.json").read_text())
    assert comparison["pixel_mae_bgr_pre_contact_ticks_0_189"] < .01
    assert comparison["pixel_mae_bgr_post_contact_ticks_190_479"] > 1.0
    video(O / "replay-090-120.mp4", 120, 4, (1344, 624))
    video(O / "replay-090-120-slow.mp4", 30, 16, (1344, 624))
    video(O / "compare-090-100.mp4", 120, 4, (1344, 354))
    video(O / "compare-090-100-slow.mp4", 30, 16, (1344, 354))
    for tick in (200, 245, 475):
        image = cv.imread(str(E / f"frame-{tick}.jpg"))
        assert image is not None and image.shape[:2] == (624, 1344)
    print("replay evidence checked: source hashes, door, plates, native videos and synchronized comparison")


if __name__ == "__main__":
    main()
