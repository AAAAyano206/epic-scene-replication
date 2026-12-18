"""Drive the exact anisotropic C++ projector and save RGBA plus uint16 depth."""
from __future__ import annotations

import argparse
from pathlib import Path
import subprocess
import time

import cv2
import numpy as np


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("projector", type=Path)
    parser.add_argument("points", type=Path)
    parser.add_argument("camera", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--frames", default="")
    args = parser.parse_args()
    with np.load(args.camera, allow_pickle=False) as data:
        worlds, lenses = data["world"], data["lens"]
        sensor = float(data["sensor_width"]) if "sensor_width" in data else 36.0
    chosen = [int(value) for value in args.frames.split(",") if value.strip()]
    chosen = chosen or list(range(len(worlds)))
    width, height = 1344, 588
    args.output.mkdir(parents=True, exist_ok=True)
    command = [str(args.projector.resolve()), str(args.points.resolve())]
    with subprocess.Popen(command, stdin=subprocess.PIPE, stdout=subprocess.PIPE) as process:
        for local in chosen:
            started = time.monotonic()
            matrix = worlds[local].astype(np.float64)
            view = np.diag([1.0, -1.0, -1.0, 1.0]) @ np.linalg.inv(matrix)
            focal = float(lenses[local]) * width / sensor
            intrinsics = np.array([[focal, 0, width*.5], [0, focal, height*.5], [0, 0, 1]])
            values = [width, height, *intrinsics.ravel(), *view[:3].ravel()]
            process.stdin.write((" ".join(map(str, values)) + "\n").encode())
            process.stdin.flush()
            rgba_bytes = process.stdout.read(width * height * 4)
            depth_bytes = process.stdout.read(width * height * 2)
            if len(rgba_bytes) != width*height*4 or len(depth_bytes) != width*height*2:
                raise RuntimeError(f"short projector frame at {local}")
            rgba = np.frombuffer(rgba_bytes, np.uint8).reshape(height, width, 4)
            depth = np.frombuffer(depth_bytes, np.uint16).reshape(height, width)
            frame = 6120 + local
            if not cv2.imwrite(str(args.output / f"{frame:04d}.png"), rgba[:, :, [2, 1, 0, 3]]):
                raise RuntimeError("could not save RGBA")
            if not cv2.imwrite(str(args.output / f"{frame:04d}.depth.png"), depth):
                raise RuntimeError("could not save depth")
            print(f"frame={frame} seconds={time.monotonic()-started:.3f} alpha_pixels={(rgba[:,:,3]>2).sum()}", flush=True)
        process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError(f"projector exited {process.returncode}")


if __name__ == "__main__":
    main()
