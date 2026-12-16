#!/usr/bin/env python3
"""Build the equal-time before/after movie and the selected-frame review board."""

from __future__ import annotations

import subprocess
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-contact/transfer/roll.mp4"
OUTPUT = HERE / "roll.mp4"
COMPARE = HERE / "compare.mp4"
BOARD = HERE / "review.jpg"
FRAMES = (128, 132, 134, 136, 140, 144, 160, 180, 225)


def selected(path: Path) -> list[np.ndarray]:
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    frames: list[np.ndarray] = []
    for index in FRAMES:
        capture.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, frame = capture.read()
        if not ok:
            raise RuntimeError(f"cannot decode {path} frame {index}")
        frame = frame[400:768, 0:800]
        frame = cv2.resize(frame, (400, 184), interpolation=cv2.INTER_AREA)
        frames.append(frame)
    capture.release()
    return frames


def main() -> None:
    cv2.setNumThreads(1)
    rows = []
    for label, path in (("SOURCE", SOURCE), ("REPAIR", OUTPUT)):
        tiles = selected(path)
        for index, frame in zip(FRAMES, tiles):
            cv2.rectangle(frame, (0, 0), (130, 27), (5, 5, 5), -1)
            cv2.putText(frame, f"{label} f{index}", (6, 19), 0, 0.55, (245, 245, 238), 1, cv2.LINE_AA)
        rows.append(np.vstack([np.hstack(tiles[index:index + 3]) for index in range(0, 9, 3)]))
    if not cv2.imwrite(str(BOARD), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 94]):
        raise RuntimeError("cannot write review board")
    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-threads", "2", "-i", str(SOURCE),
            "-threads", "2", "-i", str(OUTPUT), "-filter_complex_threads", "1", "-filter_complex",
            "[0:v]scale=819:384:flags=lanczos[left];"
            "[1:v]scale=819:384:flags=lanczos[right];[left][right]hstack[out]",
            "-map", "[out]", "-an", "-c:v", "libx264", "-threads", "2", "-preset", "fast",
            "-crf", "17", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(COMPARE),
        ],
        check=True,
    )
    print(BOARD)
    print(COMPARE)


if __name__ == "__main__":
    main()
