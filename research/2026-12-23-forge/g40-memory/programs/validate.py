#!/usr/bin/env python3
"""Validate the published G40 evidence without rerunning the fit."""

from __future__ import annotations

import json
import subprocess as sp
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parents[1]


def stream(path: Path) -> dict:
    return json.loads(sp.check_output([
        "ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_streams", "-of", "json", str(path),
    ]))["streams"][0]


def main() -> None:
    evidence = HERE / "evidence"
    outputs = HERE / "outputs"
    summary = json.loads((evidence / "summary.json").read_text())
    measured = {row["model"]: row for row in summary["measurements"]}
    assert measured["view_model"]["mae_bgr"] < measured["constant_colour"]["mae_bgr"]
    assert summary["states"] == 480 and summary["train_ticks"] == 384
    assert summary["holdout_ticks"] == 96
    with np.load(evidence / "memory.npz", allow_pickle=False) as data:
        assert data.files == ["confidence"]
        field = data["confidence"]
        assert field.shape == (96, 624, 1344) and field.dtype == np.uint8
        assert 0 < np.count_nonzero(field) < field.size // 20
    for name in ("memory.mp4", "ablation.mp4", "compare.mp4"):
        info = stream(outputs / name)
        assert int(info["nb_frames"]) == 96 and info["r_frame_rate"] == "24/1"
        assert float(info["duration"]) == 4.0
    for name in ("memory-120.mp4", "ablation-120.mp4", "compare-120.mp4"):
        info = stream(outputs / name)
        assert int(info["nb_frames"]) == 480 and info["r_frame_rate"] == "120/1"
        assert float(info["duration"]) == 4.0
    for name in ("memory-slow.mp4", "ablation-slow.mp4", "compare-slow.mp4"):
        info = stream(outputs / name)
        assert int(info["nb_frames"]) == 480 and info["r_frame_rate"] == "30/1"
        assert float(info["duration"]) == 16.0
    print("G40 evidence and nine videos verified")


if __name__ == "__main__":
    main()
