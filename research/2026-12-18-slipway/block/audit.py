"""Audit the complete 120 fps RGBA and depth sequence."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re

import cv2
import numpy as np


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("sequence", type=Path)
    parser.add_argument("log", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    colour = [args.sequence / f"{frame:04d}.png" for frame in range(6120, 7680)]
    depth = [args.sequence / f"{frame:04d}.depth.png" for frame in range(6120, 7680)]
    missing = [str(path) for path in colour + depth if not path.is_file()]
    if missing:
        raise FileNotFoundError(missing[:5])
    rows = []
    for line in args.log.read_text(encoding="utf-8").splitlines():
        match = re.fullmatch(r"frame=(\d+) seconds=([\d.]+) alpha_pixels=(\d+)", line)
        if match:
            rows.append((int(match[1]), float(match[2]), int(match[3])))
    if [row[0] for row in rows] != list(range(6120, 7680)):
        raise AssertionError("log does not cover frames 6120 through 7679 exactly once")
    samples = {}
    for frame in (6120, 6170, 6785, 6990, 7210, 7446, 7500, 7679):
        rgba = cv2.imread(str(args.sequence / f"{frame:04d}.png"), cv2.IMREAD_UNCHANGED)
        z = cv2.imread(str(args.sequence / f"{frame:04d}.depth.png"), cv2.IMREAD_UNCHANGED)
        if rgba is None or rgba.shape != (588, 1344, 4) or rgba.dtype != np.uint8:
            raise AssertionError(f"bad RGBA frame {frame}")
        if z is None or z.shape != (588, 1344) or z.dtype != np.uint16:
            raise AssertionError(f"bad depth frame {frame}")
        valid = rgba[:, :, 3] > 2
        samples[str(frame)] = {
            "rgba_sha256": digest(args.sequence / f"{frame:04d}.png"),
            "depth_sha256": digest(args.sequence / f"{frame:04d}.depth.png"),
            "alpha_pixels": int(valid.sum()),
            "median_depth_m": round(float(np.median(z[valid])) * 650 / 65535, 3) if valid.any() else None,
        }
    alpha = np.array([row[2] for row in rows])
    seconds = np.array([row[1] for row in rows])
    report = {
        "schema": "slipway-anisotropic-sequence-audit-v1",
        "frames": 1560,
        "first_frame": 6120,
        "last_frame": 7679,
        "resolution": [1344, 588],
        "rate_fps": 120,
        "rgba": "straight colour and alpha, uint8 PNG",
        "depth": "camera-axis uint16 PNG, 65535 equals 650 metres",
        "projection": "3D quaternion and three-axis scale to 2D covariance, depth-sorted front-to-back alpha",
        "alpha_pixels": {
            "minimum": int(alpha.min()),
            "median": int(np.median(alpha)),
            "maximum": int(alpha.max()),
            "frames_at_least_10000": int((alpha >= 10000).sum()),
            "frames_over_700000": int((alpha > 700000).sum()),
        },
        "render_seconds_per_frame": {
            "median": round(float(np.median(seconds)), 4),
            "maximum": round(float(seconds.max()), 4),
            "sum": round(float(seconds.sum()), 3),
        },
        "samples": samples,
        "scope": "Helsinki photogrammetry and two PandaSet facades; Blender retains the live road and collision foreground.",
    }
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
