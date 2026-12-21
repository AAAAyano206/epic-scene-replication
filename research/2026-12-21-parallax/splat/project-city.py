"""Project the measured Foundry 3DGS field through the Emulsion camera path.

The rigid scene and camera trajectory remain in the Emulsion coordinate frame.
Only the city field receives a fixed translation into the established Foundry
film-set frame.  Output is a colour plate, an alpha plate and axial depth.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
FIELD = ROOT / ".runtime/foundry/street/field.npz"
DEFAULT_POINTS = ROOT / ".runtime/foundry/street/points.bin"
PROJECTOR = ROOT / ".runtime/slipway/block/complete/anisotropic"
CAMERA = ROOT / "research/2026-12-21-emulsion/evidence/camera.tsv"
DEFAULT_OUT = ROOT / ".runtime/parallax/city"
WIDTH, HEIGHT = 1344, 624
DEFAULT_OFFSET = np.array([330.0, 580.0, 0.0], np.float64)
DEPTH_MAX_M = 650.0


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def camera_world(eye: np.ndarray, aim: np.ndarray) -> np.ndarray:
    forward = aim - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, np.array([0.0, 0.0, 1.0]))
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    world = np.eye(4, dtype=np.float64)
    world[:3, :3] = np.column_stack((right, up, -forward))
    world[:3, 3] = eye
    return world


def request(world: np.ndarray, lens: float) -> list[float]:
    view = np.diag([1.0, -1.0, -1.0, 1.0]) @ np.linalg.inv(world)
    focal = lens * WIDTH / 36.0
    intrinsics = np.array(
        [[focal, 0.0, WIDTH * 0.5], [0.0, focal, HEIGHT * 0.5], [0.0, 0.0, 1.0]]
    )
    return [WIDTH, HEIGHT, *intrinsics.ravel(), *view[:3].ravel()]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", default="", help="comma-separated frame indices")
    parser.add_argument("--keep-frames", action="store_true")
    parser.add_argument("--offset", default="330,580,0", help="fixed x,y,z field translation")
    parser.add_argument("--points", type=Path, default=DEFAULT_POINTS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args()
    points = args.points.resolve()
    output = args.output.resolve()
    offset = np.array([float(value) for value in args.offset.split(",")], np.float64)
    if offset.shape != (3,) or not np.isfinite(offset).all():
        raise ValueError(args.offset)
    cameras = np.loadtxt(CAMERA)
    if cameras.shape != (690, 8) or not np.array_equal(cameras[:, 0], np.arange(690)):
        raise ValueError(cameras.shape)
    selected = [int(value) for value in args.frames.split(",") if value]
    selected = selected or list(range(len(cameras)))
    if min(selected) < 0 or max(selected) >= len(cameras):
        raise ValueError(selected)

    output.mkdir(parents=True, exist_ok=True)
    frame_dir = output / "frames"
    frame_dir.mkdir(exist_ok=True)
    process = subprocess.Popen(
        [str(PROJECTOR), str(points)], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    )
    if process.stdin is None or process.stdout is None:
        raise RuntimeError("projector pipes unavailable")
    stats = []
    for frame in selected:
        started = time.monotonic()
        row = cameras[frame]
        eye, aim, lens = row[1:4] + offset, row[4:7] + offset, float(row[7])
        world = camera_world(eye, aim)
        line = request(world, lens)
        process.stdin.write((" ".join(map(str, line)) + "\n").encode())
        process.stdin.flush()
        rgba_bytes = process.stdout.read(WIDTH * HEIGHT * 4)
        depth_bytes = process.stdout.read(WIDTH * HEIGHT * 2)
        if len(rgba_bytes) != WIDTH * HEIGHT * 4 or len(depth_bytes) != WIDTH * HEIGHT * 2:
            raise RuntimeError(f"short projector output at {frame}")
        rgba = np.frombuffer(rgba_bytes, np.uint8).reshape(HEIGHT, WIDTH, 4)
        depth = np.frombuffer(depth_bytes, np.uint16).reshape(HEIGHT, WIDTH)
        # Reject isolated low-opacity halos while retaining the original alpha
        # values for the parent compositor.
        alpha = rgba[..., 3]
        support = cv.GaussianBlur(alpha, (7, 7), 1.4)
        alpha = np.where(support >= 5, alpha, 0).astype(np.uint8)
        rgba = rgba.copy()
        rgba[..., 3] = alpha
        cv.imwrite(str(frame_dir / f"{frame:04d}.png"), rgba[:, :, [2, 1, 0, 3]])
        cv.imwrite(str(frame_dir / f"{frame:04d}.depth.png"), depth)
        active = alpha > 3
        stats.append(
            {
                "frame": frame,
                "pixels": int(active.sum()),
                "fraction": round(float(active.mean()), 6),
                "mean_alpha": round(float(alpha.mean() / 255.0), 6),
                "minimum_depth_m": round(
                    float(depth[active].min() * DEPTH_MAX_M / 65535.0), 3
                )
                if active.any()
                else None,
                "seconds": round(time.monotonic() - started, 3),
            }
        )
        print(json.dumps(stats[-1]), flush=True)
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError(process.returncode)

    report = {
        "schema": "parallax-measured-city-projection-v1",
        "source_field": str(FIELD.relative_to(ROOT)),
        "source_sha256": sha256(FIELD),
        "points": str(points.relative_to(ROOT)),
        "points_sha256": sha256(points),
        "camera_sha256": sha256(CAMERA),
        "camera_offset_m": offset.tolist(),
        "frames": len(selected),
        "resolution": [WIDTH, HEIGHT],
        "gaussians": points.stat().st_size // (14 * 4),
        "coverage_min": min(row["fraction"] for row in stats),
        "coverage_mean": round(float(np.mean([row["fraction"] for row in stats])), 6),
        "coverage_max": max(row["fraction"] for row in stats),
        "frame_seconds_mean": round(float(np.mean([row["seconds"] for row in stats])), 4),
        "per_frame": stats,
    }
    (output / "projection.json").write_text(json.dumps(report, indent=2) + "\n")
    if not args.keep_frames and len(selected) == 690:
        print("frames retained for parent compositor", flush=True)


if __name__ == "__main__":
    main()
