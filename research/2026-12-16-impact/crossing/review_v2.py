#!/usr/bin/env python3
"""Build exact problem-range comparisons for brake.mp4 and brake-v2.mp4."""

from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
RANGES = (
    ("36-47", range(36, 48), (766, 288, 528, 269)),
    ("57-68", range(57, 69), (596, 310, 490, 276)),
    ("90-101", range(90, 102), (580, 296, 482, 320)),
)


def load(path: Path) -> list[np.ndarray]:
    capture = cv2.VideoCapture(str(path))
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if len(frames) != 138:
        raise RuntimeError(f"{path.name} has {len(frames)} frames, expected 138")
    return frames


def row(frames: list[np.ndarray], indices: range, box, label: str) -> np.ndarray:
    x, y, width, height = box
    images = []
    for index in indices:
        crop = cv2.resize(frames[index][y:y + height, x:x + width], (264, 144), interpolation=cv2.INTER_AREA)
        cv2.putText(crop, f"{label} {index}", (8, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.52, (250, 250, 250), 1, cv2.LINE_AA)
        images.append(crop)
    return np.vstack(tuple(np.hstack(images[offset:offset + 4]) for offset in (0, 4, 8)))


def main() -> None:
    old = load(HERE / "brake.mp4")
    new = load(HERE / "brake-v2.mp4")
    boards = []
    for name, indices, box in RANGES:
        board = np.hstack((row(old, indices, box, "v1"), row(new, indices, box, "v2")))
        path = HERE / f"review-v1-v2-{name}.jpg"
        if not cv2.imwrite(str(path), board, [cv2.IMWRITE_JPEG_QUALITY, 94]):
            raise RuntimeError(f"failed to write {path}")
        boards.append(cv2.resize(board, (1408, 576), interpolation=cv2.INTER_AREA))
    summary = np.vstack(boards)
    if not cv2.imwrite(str(HERE / "review-v1-v2.jpg"), summary, [cv2.IMWRITE_JPEG_QUALITY, 94]):
        raise RuntimeError("failed to write summary")


if __name__ == "__main__":
    main()
