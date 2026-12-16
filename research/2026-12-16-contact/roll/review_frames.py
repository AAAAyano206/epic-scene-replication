#!/usr/bin/env python3
"""Extract same-frame contact sheets for the shot-89 repair."""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DEFAULT_SOURCES = (
    ROOT / "research/2026-12-16-impact/fragments/outputs/pin-fragments.mp4",
    ROOT / "research/2026-12-16-structure/wall/held.mp4",
    ROOT / "research/2026-12-16-structure/outputs/impact-held.mp4",
    ROOT / "research/2026-12-16-structure/outputs/roll-wide.mp4",
)
DEFAULT_FRAMES = (0, 60, 90, 96, 103, 110, 120, 129, 140, 160, 180, 200, 225)


def frame_at(path: Path, index: int) -> np.ndarray:
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    capture.set(cv2.CAP_PROP_POS_FRAMES, index)
    ok, frame = capture.read()
    capture.release()
    if not ok:
        raise RuntimeError(f"cannot read {path} frame {index}")
    return frame


def tile(frame: np.ndarray, label: str, width: int = 546, height: int = 256) -> np.ndarray:
    scaled = cv2.resize(frame, (width, height), interpolation=cv2.INTER_AREA)
    cv2.rectangle(scaled, (0, 0), (width, 28), (6, 6, 6), -1)
    cv2.putText(scaled, label, (7, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (244, 244, 238), 1, cv2.LINE_AA)
    return scaled


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=HERE / "source-review.jpg")
    parser.add_argument("--frames", type=int, nargs="*", default=DEFAULT_FRAMES)
    parser.add_argument("sources", type=Path, nargs="*", default=DEFAULT_SOURCES)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    rows = []
    for index in args.frames:
        rows.append(np.hstack([tile(frame_at(path, index), f"{path.name}  f{index}") for path in args.sources]))
    args.output.parent.mkdir(parents=True, exist_ok=True)
    if not cv2.imwrite(str(args.output), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 94]):
        raise RuntimeError(f"cannot write {args.output}")


if __name__ == "__main__":
    main()
