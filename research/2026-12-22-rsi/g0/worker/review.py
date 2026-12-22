#!/usr/bin/env python3
"""Export readable G0 comparison films from decoded calibration clips."""

from __future__ import annotations

import subprocess as sp
from pathlib import Path

import cv2 as cv
import numpy as np

cv.setNumThreads(1)
ROOT = Path(__file__).resolve().parents[1]


def frames(path: Path):
    cap = cv.VideoCapture(str(path))
    for _ in range(96):
        ok, frame = cap.read()
        assert ok
        yield cv.resize(frame, (672, 312), interpolation=cv.INTER_AREA)
    cap.release()


def export(names: list[tuple[str, Path]], target: Path) -> None:
    streams = [frames(path) for _, path in names]
    process = sp.Popen(
        [
            "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
            "-s", "1344x624", "-r", "24", "-i", "-", "-an", "-c:v", "libx264",
            "-crf", "15", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target),
        ],
        stdin=sp.PIPE,
    )
    for index, group in enumerate(zip(*streams)):
        labeled = []
        for (label, _), frame in zip(names, group):
            cv.rectangle(frame, (0, 0), (672, 38), (12, 18, 24), -1)
            cv.putText(frame, label, (14, 27), cv.FONT_HERSHEY_SIMPLEX, 0.68, (238, 242, 244), 2)
            cv.putText(frame, f"f{index:02d}  {index / 24:.3f}s", (505, 27), cv.FONT_HERSHEY_SIMPLEX, 0.5, (169, 190, 204), 1)
            labeled.append(frame)
        canvas = np.vstack([np.hstack(labeled[:2]), np.hstack(labeled[2:])])
        assert process.stdin is not None
        process.stdin.write(canvas.tobytes())
    assert process.stdin is not None
    process.stdin.close()
    assert process.wait() == 0


def main() -> None:
    source = ROOT.parent.parent / "2026-12-22-keelson/outputs/coherent.mp4"
    injected = ROOT.parents[2] / ".runtime/rsi-g0-injected"
    export(
        [
            ("Coherent baseline", source),
            ("Injected rear jump", injected / "fault-rear-jump.mp4"),
            ("Injected damage creep", injected / "fault-damage-creep.mp4"),
            ("Injected early spark", injected / "fault-early-spark.mp4"),
        ],
        ROOT / "outputs/semantic-calibration.mp4",
    )
    export(
        [
            ("Coherent baseline", source),
            ("Injected duplicate", injected / "fault-duplicate.mp4"),
            ("Injected blur", injected / "fault-blur.mp4"),
            ("Injected exposure jump", injected / "fault-exposure.mp4"),
        ],
        ROOT / "outputs/detector-calibration.mp4",
    )
    sp.run(
        [
            "ffmpeg", "-v", "error", "-y", "-i", str(ROOT / "outputs/semantic-calibration.mp4"),
            "-vf", "setpts=4*PTS", "-r", "6", "-an", "-c:v", "libx264", "-crf", "15",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(ROOT / "outputs/collision-slow.mp4"),
        ],
        check=True,
    )


if __name__ == "__main__":
    main()
