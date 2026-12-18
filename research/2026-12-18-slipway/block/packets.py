"""Export camera packets from the Slipway 120 fps camera array."""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

from district import blender_camera_packet


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("camera", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, default=1344)
    parser.add_argument("--height", type=int, default=588)
    parser.add_argument("--start-frame", type=int, default=6120)
    parser.add_argument("--step", type=int, default=1)
    parser.add_argument("--frames", default="")
    args = parser.parse_args()
    with np.load(args.camera, allow_pickle=False) as data:
        worlds = data["world"]
        lenses = data["lens"]
        sensor_width = float(data["sensor_width"]) if "sensor_width" in data else 36.0
    if worlds.shape != (len(lenses), 4, 4):
        raise ValueError(f"camera shapes differ: {worlds.shape} and {lenses.shape}")
    selected = [int(value) for value in args.frames.split(",") if value.strip()]
    if not selected:
        selected = list(range(0, len(worlds), args.step))
    if min(selected) < 0 or max(selected) >= len(worlds):
        raise ValueError("selected camera frame is outside the source array")
    args.output.mkdir(parents=True, exist_ok=True)
    for local in selected:
        frame = args.start_frame + local
        view, intrinsics = blender_camera_packet(
            worlds[local], float(lenses[local]), args.width, args.height, sensor_width
        )
        np.savez_compressed(
            args.output / f"{frame:04d}.npz",
            frame=np.int32(frame), local_frame=np.int32(local),
            width=np.int32(args.width), height=np.int32(args.height),
            view=view, K=intrinsics, matrix_world=worlds[local].astype(np.float32),
            lens_mm=np.float32(lenses[local]), sensor_width_mm=np.float32(sensor_width),
        )
    print(f"packets={len(selected)} first={selected[0]} last={selected[-1]}")


if __name__ == "__main__":
    main()
