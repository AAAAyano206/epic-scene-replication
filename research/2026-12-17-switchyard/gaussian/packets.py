"""Export the exact animated A-camera as gsplat raster packets."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import sys

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from camera.path import camera
from gaussian.district import blender_camera_packet


def events() -> list[dict]:
    physical = json.loads((ROOT / "physics/events.json").read_text(encoding="utf-8"))
    if isinstance(physical, dict):
        physical = physical["events"]
    impact_path = ROOT / "impact/events.json"
    street = json.loads(impact_path.read_text(encoding="utf-8")) if impact_path.is_file() else []
    return list(physical) + list(street)


def camera_matrix(eye: np.ndarray, target: np.ndarray, roll_degrees: float) -> np.ndarray:
    """Match capture.py's Blender tracking quaternion plus local roll."""
    forward = np.asarray(target, dtype=float) - np.asarray(eye, dtype=float)
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, [0.0, 0.0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    angle = math.radians(float(roll_degrees))
    cosine, sine = math.cos(angle), math.sin(angle)
    matrix = np.eye(4, dtype=np.float64)
    matrix[:3, :3] = np.array([
        cosine * right + sine * up,
        cosine * up - sine * right,
        -forward,
    ]).T
    matrix[:3, 3] = eye
    return matrix


def packet(state: np.ndarray, action_events: list[dict], frame: int,
           width: int, height: int, fps: int = 24) -> dict[str, np.ndarray]:
    eye, target, lens, roll = camera(state, frame / fps, action_events)
    matrix = camera_matrix(eye, target, roll)
    view, intrinsics = blender_camera_packet(matrix, lens, width, height)
    return {
        "view": view,
        "K": intrinsics,
        "width": np.int32(width),
        "height": np.int32(height),
        "frame": np.int32(frame),
        "matrix_world": matrix.astype(np.float32),
        "eye": np.asarray(eye, dtype=np.float32),
        "target": np.asarray(target, dtype=np.float32),
        "lens_mm": np.float32(lens),
        "roll_degrees": np.float32(roll),
    }


def selected_frames(start: int, end: int, exact: str) -> list[int]:
    chosen = [int(value) for value in exact.split(",") if value.strip()]
    return chosen or list(range(start, end))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--width", type=int, default=1280)
    parser.add_argument("--height", type=int, default=560)
    parser.add_argument("--start", type=int, default=0)
    parser.add_argument("--end", type=int, default=1536)
    parser.add_argument("--frames", default="")
    args = parser.parse_args()
    if args.width <= 0 or args.height <= 0:
        raise ValueError("Packet dimensions must be positive")
    frames = selected_frames(args.start, args.end, args.frames)
    if not frames or min(frames) < 0 or max(frames) >= 1536:
        raise ValueError("A-camera frame selection must stay inside 0..1535")
    state = np.load(ROOT / "physics/state.npz", allow_pickle=False)["state"]
    action_events = events()
    args.output.mkdir(parents=True, exist_ok=True)
    for frame in frames:
        np.savez_compressed(
            args.output / f"{frame:04d}.npz",
            **packet(state, action_events, frame, args.width, args.height),
        )
    print(
        f"packets={len(frames)} first={min(frames)} last={max(frames)} "
        f"size={args.width}x{args.height}",
        flush=True,
    )


if __name__ == "__main__":
    main()
