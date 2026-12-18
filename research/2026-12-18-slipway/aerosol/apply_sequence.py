"""Apply Air to a numbered Blender render and its 16-bit Z pass."""

from __future__ import annotations

import argparse
from pathlib import Path

import cv2
import numpy as np

from air import Air


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("camera", type=Path)
    parser.add_argument("physics", type=Path)
    parser.add_argument("frames", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--start", type=int, default=6120)
    parser.add_argument("--end", type=int, default=7680)
    parser.add_argument("--depth-scale", type=float, default=650.0 / 65535.0)
    args = parser.parse_args()
    air = Air(args.camera, args.physics)
    args.output.mkdir(parents=True, exist_ok=True)
    for frame in range(args.start, args.end):
        image_file = args.frames / f"{frame}.jpg"
        depth_file = args.frames / "depth" / f"z{frame}.png"
        image = cv2.imread(str(image_file), cv2.IMREAD_COLOR)
        raw_depth = cv2.imread(str(depth_file), cv2.IMREAD_UNCHANGED)
        if image is None or raw_depth is None:
            raise FileNotFoundError(image_file if image is None else depth_file)
        if raw_depth.shape != image.shape[:2]:
            raise ValueError(f"depth mismatch at {frame}: {raw_depth.shape}, {image.shape}")
        depth = raw_depth.astype(np.float32) * args.depth_scale
        result = air.apply(frame, image, depth)
        target = args.output / image_file.name
        if not cv2.imwrite(str(target), result, [cv2.IMWRITE_JPEG_QUALITY, 97]):
            raise OSError(f"could not write {target}")
        if (frame - args.start) % 120 == 0:
            print(frame, air.last_stats, flush=True)


if __name__ == "__main__":
    main()
