#!/usr/bin/env python3
"""Review V2/V3 around reconnect and all reported occlusion defects."""

from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent


def load(name: str) -> list[np.ndarray]:
    capture = cv2.VideoCapture(str(HERE / name))
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if len(frames) != 138:
        raise RuntimeError(f"{name}: expected 138 frames, got {len(frames)}")
    return frames


def main() -> None:
    versions = (("v2", load("brake-v2.mp4")), ("v3", load("brake-v3.mp4")))
    selections = ((61, 72), (82, 93), (94, 105))
    rows = []
    for label, frames in versions:
        for begin, end in selections:
            images = []
            for index in range(begin, end + 1):
                image = cv2.resize(frames[index], (336, 192), interpolation=cv2.INTER_AREA)
                cv2.putText(image, f"{label} {index}", (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (250, 250, 250), 1, cv2.LINE_AA)
                images.append(image)
            rows.append(np.vstack(tuple(np.hstack(images[offset:offset + 4]) for offset in (0, 4, 8))))
    board = np.hstack((np.vstack(rows[:3]), np.vstack(rows[3:])))
    if not cv2.imwrite(str(HERE / "review-v2-v3.jpg"), board, [cv2.IMWRITE_JPEG_QUALITY, 94]):
        raise RuntimeError("failed to write review-v2-v3.jpg")


if __name__ == "__main__":
    main()
