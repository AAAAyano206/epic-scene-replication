#!/usr/bin/env python3
"""Validate the public per-object control interface without loading video frames."""

from __future__ import annotations

import json
import subprocess
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
TRACK = ROOT / "research/2026-12-21-ratchet/track"


def main() -> None:
    data = np.load(TRACK / "control.npz")
    required = {
        "object_px": (96, 4, 2), "bbox_px": (96, 4, 4),
        "rope_px": (96, 2, 37, 2), "hook_px": (96, 2, 2, 2),
        "solver_tension_n": (96, 2), "police_keypoints_px": (96, 6, 2),
        "camera_matrix": (96, 4, 4),
        "right_wheel_curb_lateral_keypoint_gap_m": (96, 2),
    }
    for key, shape in required.items():
        assert data[key].shape == shape, (key, data[key].shape)
        assert np.isfinite(data[key]).all(), key
    assert np.array_equal(data["physical_frame"], 32165 + np.arange(96) * 5)
    assert np.array_equal(data["event_native_frame"], (72, 86, 124, 177, 203))
    assert np.all(data["solver_tension_n"] >= 0)
    assert np.all(data["rope_length_m"] + 1e-4 >= data["rope_chord_m"])
    assert np.all((data["bbox_px"] == -1) | (data["bbox_px"] >= 0))
    probe = json.loads(subprocess.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
        "stream=width,height,r_frame_rate,nb_frames:format=duration", "-of", "json",
        str(TRACK / "track-overlay.mp4"),
    ]))
    stream = probe["streams"][0]
    assert (stream["width"], stream["height"], stream["r_frame_rate"], int(stream["nb_frames"])) == (1344, 624, "24/1", 96)
    assert abs(float(probe["format"]["duration"]) - 4.0) < 1e-4
    report = json.loads((TRACK / "manifest.json").read_text())
    assert report["event_rounding_max_native_frames"] <= 2
    comparison = json.loads((TRACK / "comparison.json").read_text())
    assert set(comparison["videos"]) == {"C3", "D"}
    print(json.dumps({"arrays": len(data.files), "frames": 96, "video": "4.000s", "status": "pass"}))


if __name__ == "__main__":
    main()
