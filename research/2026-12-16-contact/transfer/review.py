#!/usr/bin/env python3
"""Create same-frame boards for the paint-transfer continuity pass."""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("sources", type=Path, nargs="+")
    parser.add_argument("--frames", type=int, nargs="+", required=True)
    args = parser.parse_args()
    cv2.setNumThreads(1)
    rows = []
    captures = [cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1]) for path in args.sources]
    for index in args.frames:
        panels = []
        for source, capture in zip(args.sources, captures):
            capture.set(cv2.CAP_PROP_POS_FRAMES, index)
            ok, frame = capture.read()
            if not ok:
                continue
            panel = cv2.resize(frame, (546, 256), interpolation=cv2.INTER_AREA)
            cv2.rectangle(panel, (0, 0), (190, 27), (5, 5, 5), -1)
            cv2.putText(panel, f"{source.name} f{index}", (7, 19), 0, 0.53, (245, 245, 238), 1, cv2.LINE_AA)
            panels.append(panel)
        if panels:
            rows.append(np.hstack(panels))
    for capture in captures:
        capture.release()
    if not cv2.imwrite(str(args.output), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 94]):
        raise RuntimeError("cannot write review board")


if __name__ == "__main__":
    main()
