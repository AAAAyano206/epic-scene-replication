#!/usr/bin/env python3
"""Project a measured Gaussian street into the locked Braid collision camera."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import subprocess as sp
import time

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
CAMERAS = ROOT / "research/2026-12-21-rivet/evidence/camera.tsv"
PROJECTOR = ROOT / ".runtime/slipway/block/complete/anisotropic"
DEFAULT_POINTS = ROOT / ".runtime/rivet/city/oak-street.bin"
DEFAULT_TRAJECTORY = ROOT / ".runtime/rivet/city/source/traj.json"
DEFAULT_OUTPUT = ROOT / ".runtime/rivet/city/plates"
WIDTH, HEIGHT = 1344, 624
DEPTH_MAX = 650.0


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def camera_world(eye: np.ndarray, aim: np.ndarray) -> np.ndarray:
    forward = aim - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, (0.0, 0.0, 1.0))
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    world = np.eye(4)
    world[:3, :3] = np.column_stack((right, up, -forward))
    world[:3, 3] = eye
    return world


def request(world: np.ndarray, lens_mm: float) -> list[float]:
    view = np.diag([1.0, -1.0, -1.0, 1.0]) @ np.linalg.inv(world)
    focal = lens_mm * WIDTH / 36.0
    intrinsics = np.array(((focal, 0.0, WIDTH / 2), (0.0, focal, HEIGHT / 2), (0.0, 0.0, 1.0)))
    return [WIDTH, HEIGHT, *intrinsics.ravel(), *view[:3].ravel()]


def matrix_quaternion(matrix: np.ndarray) -> np.ndarray:
    """Return a normalized wxyz quaternion for a proper 3x3 matrix."""
    trace = float(np.trace(matrix))
    if trace > 0:
        s = np.sqrt(trace + 1.0) * 2
        result = np.array((0.25 * s, (matrix[2, 1] - matrix[1, 2]) / s, (matrix[0, 2] - matrix[2, 0]) / s, (matrix[1, 0] - matrix[0, 1]) / s))
    else:
        index = int(np.argmax(np.diag(matrix)))
        if index == 0:
            s = np.sqrt(1.0 + matrix[0, 0] - matrix[1, 1] - matrix[2, 2]) * 2
            result = np.array(((matrix[2, 1] - matrix[1, 2]) / s, 0.25 * s, (matrix[0, 1] + matrix[1, 0]) / s, (matrix[0, 2] + matrix[2, 0]) / s))
        elif index == 1:
            s = np.sqrt(1.0 + matrix[1, 1] - matrix[0, 0] - matrix[2, 2]) * 2
            result = np.array(((matrix[0, 2] - matrix[2, 0]) / s, (matrix[0, 1] + matrix[1, 0]) / s, 0.25 * s, (matrix[1, 2] + matrix[2, 1]) / s))
        else:
            s = np.sqrt(1.0 + matrix[2, 2] - matrix[0, 0] - matrix[1, 1]) * 2
            result = np.array(((matrix[1, 0] - matrix[0, 1]) / s, (matrix[0, 2] + matrix[2, 0]) / s, (matrix[1, 2] + matrix[2, 1]) / s, 0.25 * s))
    return result / np.linalg.norm(result)


def multiply_quaternion(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    w1, x1, y1, z1 = np.broadcast_arrays(*a.T)
    w2, x2, y2, z2 = np.broadcast_arrays(*b.T)
    return np.column_stack((w1*w2-x1*x2-y1*y2-z1*z2, w1*x2+x1*w2+y1*z2-z1*y2, w1*y2-x1*z2+y1*w2+z1*x2, w1*z2+x1*y2-y1*x2+z1*w2))


def transform_points(source: Path, output: Path, trajectory: Path, trajectory_index: int, translation: np.ndarray) -> dict:
    raw = np.fromfile(source, np.float32).reshape(-1, 14).copy()
    metadata = json.loads(source.with_suffix(".json").read_text())
    track = json.loads(trajectory.read_text())
    positions = np.asarray(track["ours"]["p"], np.float64)
    if not 0 <= trajectory_index < len(positions) - 10:
        raise ValueError(trajectory_index)
    up = np.asarray(track["up"], np.float64)
    up /= np.linalg.norm(up)
    future = min(len(positions) - 1, trajectory_index + 60)
    forward = positions[future] - positions[trajectory_index]
    forward -= up * np.dot(forward, up)
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, up)
    right /= np.linalg.norm(right)
    # Row vectors are multiplied by this basis to become target XYZ.
    basis = np.column_stack((right, forward, up))
    center = np.asarray(metadata["source_center"], np.float64)
    anchor = positions[trajectory_index] - center
    raw[:, :3] = (raw[:, :3] - anchor) @ basis + translation
    alignment = matrix_quaternion(basis.T).astype(np.float32)
    raw[:, 6:10] = multiply_quaternion(np.broadcast_to(alignment, raw[:, 6:10].shape), raw[:, 6:10])
    raw[:, 6:10] /= np.linalg.norm(raw[:, 6:10], axis=1, keepdims=True).clip(1e-9)
    raw.tofile(output)
    return {"trajectory_index": trajectory_index, "source_up": up.tolist(), "source_forward": forward.tolist(), "source_anchor": positions[trajectory_index].tolist(), "translation_m": translation.tolist(), "points": len(raw)}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--points", type=Path, default=DEFAULT_POINTS)
    parser.add_argument("--trajectory", type=Path, default=DEFAULT_TRAJECTORY)
    parser.add_argument("--trajectory-index", type=int, default=1350)
    parser.add_argument("--already-aligned", action="store_true")
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--frames", default="")
    parser.add_argument("--translation", default="0,-20,1.55")
    args = parser.parse_args()
    translation = np.fromstring(args.translation, sep=",")
    if translation.shape != (3,) or not np.isfinite(translation).all():
        raise ValueError(args.translation)
    points = args.points.resolve()
    transformed = args.output.parent / "aligned.bin"
    if args.already_aligned:
        transformed = points
        placement = {"already_aligned": True, "translation_m": [0.0, 0.0, 0.0], "points": points.stat().st_size // 56}
    else:
        placement = transform_points(points, transformed, args.trajectory.resolve(), args.trajectory_index, translation)
    cameras = np.loadtxt(CAMERAS)
    if cameras.shape != (690, 8):
        raise ValueError(cameras.shape)
    frames = [int(value) for value in args.frames.split(",") if value]
    frames = frames or list(range(690))
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=True)
    stats = []
    started = time.monotonic()
    with sp.Popen([str(PROJECTOR), str(transformed)], stdin=sp.PIPE, stdout=sp.PIPE) as process:
        if process.stdin is None or process.stdout is None:
            raise RuntimeError("projector pipes unavailable")
        for index in frames:
            row = cameras[index]
            line = request(camera_world(row[1:4], row[4:7]), float(row[7]))
            process.stdin.write((" ".join(map(str, line)) + "\n").encode())
            process.stdin.flush()
            rgba = np.frombuffer(process.stdout.read(WIDTH * HEIGHT * 4), np.uint8).reshape(HEIGHT, WIDTH, 4)
            depth = np.frombuffer(process.stdout.read(WIDTH * HEIGHT * 2), np.uint16).reshape(HEIGHT, WIDTH)
            alpha = rgba[:, :, 3]
            support = cv.GaussianBlur(alpha, (7, 7), 1.4)
            rgba = rgba[:, :, [2, 1, 0, 3]].copy()
            rgba[:, :, 3] = np.where(support >= 5, alpha, 0)
            active = rgba[:, :, 3] > 3
            cv.imwrite(str(output / f"{index:04d}.png"), rgba, [cv.IMWRITE_PNG_COMPRESSION, 2])
            cv.imwrite(str(output / f"{index:04d}.depth.png"), depth, [cv.IMWRITE_PNG_COMPRESSION, 2])
            stats.append((index, active.mean(), float(depth[active].min() * DEPTH_MAX / 65535) if active.any() else DEPTH_MAX))
            if index % 100 == 0:
                print(index, stats[-1], flush=True)
        process.stdin.close()
        if process.wait() != 0:
            raise RuntimeError(process.returncode)
    table = np.asarray(stats)
    np.savetxt(output.parent / "projection.tsv", table, fmt=("%d", "%.6f", "%.4f"), delimiter="\t", header="frame\tcoverage\tminimum_depth_m")
    report = {
        "schema": "rivet-measured-street-projection-v1",
        "source_sha256": sha256(points),
        "aligned_sha256": sha256(transformed),
        "camera_sha256": sha256(CAMERAS),
        "frames": len(frames), "gaussians": points.stat().st_size // 56,
        "resolution": [WIDTH, HEIGHT], "placement": placement,
        "coverage_mean": float(table[:, 1].mean()),
        "coverage_min": float(table[:, 1].min()),
        "coverage_max": float(table[:, 1].max()),
        "minimum_depth_m": float(table[:, 2].min()),
        "render_seconds": time.monotonic() - started,
    }
    (output.parent / "projection.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
