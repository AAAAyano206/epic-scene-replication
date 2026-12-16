#!/usr/bin/env python3
"""Trace large dark fragments in the delivered shot without modifying it."""

from __future__ import annotations

import json
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-contact/roll/roll.mp4"
FRAMES = tuple(range(96, 181, 4)) + (190, 205, 225)


def read_frame(capture: cv2.VideoCapture, index: int) -> np.ndarray:
    capture.set(cv2.CAP_PROP_POS_FRAMES, index)
    ok, frame = capture.read()
    if not ok:
        raise RuntimeError(f"cannot decode frame {index}")
    return frame


def main() -> None:
    cv2.setNumThreads(1)
    capture = cv2.VideoCapture(str(SOURCE), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    if (int(capture.get(3)), int(capture.get(4)), int(capture.get(7)), round(capture.get(5))) != (1638, 768, 226, 24):
        raise ValueError("unexpected source specification")
    tiles = []
    rows = []
    for index in FRAMES:
        frame = read_frame(capture, index)
        # The trace area excludes the vehicle body and the yellow wall.  It is
        # deliberately broad enough to retain pieces on both road shoulders.
        tile = cv2.resize(frame, (546, 256), interpolation=cv2.INTER_AREA)
        cv2.rectangle(tile, (0, 0), (135, 27), (5, 5, 5), -1)
        cv2.putText(tile, f"shot 89  f{index}", (7, 19), 0, 0.53, (245, 245, 238), 1, cv2.LINE_AA)
        tiles.append(tile)
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        road = np.zeros(gray.shape, np.uint8)
        road[390:750, 90:1450] = 255
        dark = np.uint8((gray < 54) & (road > 0)) * 255
        dark = cv2.morphologyEx(dark, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        count, _, stats, centroids = cv2.connectedComponentsWithStats(dark, 8)
        pieces = []
        for component in range(1, count):
            x, y, width, height, area = [int(value) for value in stats[component]]
            cx, cy = [round(float(value), 2) for value in centroids[component]]
            if 18 <= area <= 3500 and width <= 130 and height <= 95:
                pieces.append({"box": [x, y, width, height], "area": area, "center": [cx, cy]})
        rows.append({"frame": index, "dark_components": pieces})
    capture.release()
    while len(tiles) % 3:
        tiles.append(np.zeros_like(tiles[0]))
    board_rows = [np.hstack(tiles[index:index + 3]) for index in range(0, len(tiles), 3)]
    if not cv2.imwrite(str(HERE / "trace-board.jpg"), np.vstack(board_rows), [cv2.IMWRITE_JPEG_QUALITY, 94]):
        raise RuntimeError("cannot write trace board")
    (HERE / "trace.json").write_text(json.dumps(rows, ensure_ascii=False, indent=2) + "\n")


if __name__ == "__main__":
    main()
