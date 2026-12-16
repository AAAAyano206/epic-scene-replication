#!/usr/bin/env python3
"""Render eight reduced review frames from the continuous rollover geometry."""

from pathlib import Path
import sys

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path[:0] = [str(HERE), str(ROOT / "skills/vehicle-splats")]

from field import color, draw  # noqa: E402
from impact_scene import scene  # noqa: E402


def _scaled(camera, ratio):
    value = camera.copy()
    value[12:16] *= ratio
    return value


def main():
    output = HERE / "outputs"
    output.mkdir(parents=True, exist_ok=True)
    frames = (0, 28, 47, 58, 68, 78, 100, 143)
    images = []
    for frame in frames:
        _, camera, width, height, splats, *_ = scene(frame)
        target_width = 672
        target_height = target_width * height // width
        image = color(draw(splats, target_width, target_height, _scaled(camera, target_width / width)))
        bgr = np.uint8(np.clip(image[:, :, ::-1] * 255 + 0.5, 0, 255))
        cv2.putText(bgr, f"frame {frame:03d}", (18, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.72, (220, 235, 250), 1, cv2.LINE_AA)
        assert cv2.imwrite(str(output / f"frame-{frame:03d}.jpg"), bgr, [cv2.IMWRITE_JPEG_QUALITY, 92])
        images.append(cv2.resize(bgr, (448, 252), interpolation=cv2.INTER_AREA))
    board = np.vstack((np.hstack(images[:4]), np.hstack(images[4:])))
    assert cv2.imwrite(str(output / "review.jpg"), board, [cv2.IMWRITE_JPEG_QUALITY, 94])


if __name__ == "__main__":
    main()
