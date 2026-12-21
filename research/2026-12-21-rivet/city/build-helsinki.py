#!/usr/bin/env python3
"""Build a colour Gaussian field from licensed Helsinki TLS/UAV LAS records."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import struct

import numpy as np


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def header(path: Path) -> dict:
    with path.open("rb") as handle:
        data = handle.read(256)
    if data[:4] != b"LASF":
        raise ValueError("not LAS")
    return {
        "point_offset": struct.unpack_from("<I", data, 96)[0],
        "point_format": data[104] & 0x3F,
        "record_bytes": struct.unpack_from("<H", data, 105)[0],
        "point_count": struct.unpack_from("<I", data, 107)[0],
        "scale": np.asarray(struct.unpack_from("<3d", data, 131)),
        "offset": np.asarray(struct.unpack_from("<3d", data, 155)),
        "bounds": {
            "x": struct.unpack_from("<2d", data, 179),
            "y": struct.unpack_from("<2d", data, 195),
            "z": struct.unpack_from("<2d", data, 211),
        },
    }


def records(path: Path, first: int, spec: dict) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    size = path.stat().st_size - first
    count = size // spec["record_bytes"]
    with path.open("rb") as handle:
        handle.seek(first)
        block = handle.read(count * spec["record_bytes"])
    raw = np.frombuffer(block, np.uint8).reshape(count, spec["record_bytes"])
    xyz = raw[:, :12].copy().view("<i4").reshape(count, 3) * spec["scale"] + spec["offset"]
    classification = raw[:, 15] & 31
    rgb = raw[:, 28:34].copy().view("<u2").reshape(count, 3)
    return xyz, rgb, classification


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("header", type=Path, help="LAS file containing the original header and first records")
    parser.add_argument("output", type=Path)
    parser.add_argument("chunks", type=Path, nargs="*")
    parser.add_argument("--maximum", type=int, default=3_000_000)
    parser.add_argument("--seed", type=int, default=5578198)
    args = parser.parse_args()
    spec = header(args.header)
    if spec["point_format"] != 3 or spec["record_bytes"] < 34:
        raise ValueError((spec["point_format"], spec["record_bytes"]))
    xyz, rgb, classification = records(args.header, spec["point_offset"], spec)
    parts = [(xyz, rgb, classification)]
    for path in args.chunks:
        parts.append(records(path, 0, spec))
    xyz = np.concatenate([part[0] for part in parts])
    rgb = np.concatenate([part[1] for part in parts])
    classification = np.concatenate([part[2] for part in parts])
    valid = np.isfinite(xyz).all(1) & (rgb.max(1) > 128) & ~np.isin(classification, (7, 12, 18))
    xyz, rgb, classification = xyz[valid], rgb[valid], classification[valid]
    if len(xyz) > args.maximum:
        selected = np.sort(np.random.default_rng(args.seed).choice(len(xyz), args.maximum, replace=False))
        xyz, rgb, classification = xyz[selected], rgb[selected], classification[selected]
    # The first contiguous Kalasatama tile is a local metric patch.  X is its
    # longer road direction.  Place its first percentile ground at target Z=0.
    center = np.median(xyz[:, :2], axis=0)
    ground = float(np.percentile(xyz[:, 2], 1))
    position = np.column_stack((-(xyz[:, 1] - center[1]), xyz[:, 0] - center[0] + 18.0, xyz[:, 2] - ground)).astype(np.float32)
    colour = np.clip(rgb.astype(np.float32) / 65535.0, 0.0, 1.0) ** (1.0 / 2.2)
    # Dense TLS points are close to isotropic samples.  A small class-dependent
    # radius fills sub-pixel gaps without inventing a surface normal.
    radius = np.where(classification == 2, 0.032, np.where(classification == 6, 0.038, 0.045)).astype(np.float32)
    scale = np.repeat(radius[:, None], 3, axis=1)
    quaternion = np.zeros((len(position), 4), np.float32)
    quaternion[:, 0] = 1.0
    opacity = np.full((len(position), 1), 0.88, np.float32)
    packed = np.column_stack((position, scale, quaternion, colour, opacity)).astype(np.float32)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    packed.tofile(args.output)
    counts = {str(int(key)): int(value) for key, value in zip(*np.unique(classification, return_counts=True))}
    report = {
        "schema": "rivet-helsinki-tls-uav-gaussians-v1",
        "source_record": "https://zenodo.org/records/5578198",
        "license": "CC BY 4.0",
        "credit": "Photorealistic and classified urban point cloud dataset (Helsinki), Kalasatama Digital Twins project",
        "original_points": int(spec["point_count"]),
        "downloaded_records": int(sum(len(part[0]) for part in parts)),
        "retained_gaussians": len(packed),
        "classes": counts,
        "source_bounds": spec["bounds"],
        "selected_bounds": [xyz.min(0).tolist(), xyz.max(0).tolist()],
        "target_bounds_m": [position.min(0).tolist(), position.max(0).tolist()],
        "ground_reference_m": ground,
        "colour_percentiles": np.percentile(colour, (1, 50, 99), axis=0).tolist(),
        "input_sha256": {path.name: sha256(path) for path in [args.header, *args.chunks]},
        "output_sha256": sha256(args.output),
    }
    args.output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("downloaded_records", "retained_gaussians", "target_bounds_m", "output_sha256")}, indent=2))


if __name__ == "__main__":
    main()
