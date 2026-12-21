#!/usr/bin/env python3
"""Convert a standard 3D Gaussian Splatting PLY to the local 14-float stream.

The output layout is position(3), positive scale(3), quaternion wxyz(4),
linear RGB(3), opacity(1).  The input is never copied into the public tree.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np


TYPE_MAP = {
    "char": "i1", "uchar": "u1", "int8": "i1", "uint8": "u1",
    "short": "<i2", "ushort": "<u2", "int16": "<i2", "uint16": "<u2",
    "int": "<i4", "uint": "<u4", "int32": "<i4", "uint32": "<u4",
    "float": "<f4", "float32": "<f4", "double": "<f8", "float64": "<f8",
}
SH_C0 = 0.28209479177387814


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_vertices(path: Path) -> tuple[np.memmap, list[str], int]:
    properties: list[tuple[str, str]] = []
    count = -1
    offset = 0
    with path.open("rb") as handle:
        if handle.readline().strip() != b"ply":
            raise ValueError("not a PLY file")
        if handle.readline().strip() != b"format binary_little_endian 1.0":
            raise ValueError("only binary little-endian PLY is supported")
        in_vertex = False
        while True:
            line = handle.readline()
            if not line:
                raise ValueError("unterminated PLY header")
            words = line.decode("ascii").strip().split()
            if words[:1] == ["element"]:
                in_vertex = words[1] == "vertex"
                if in_vertex:
                    count = int(words[2])
            elif words[:1] == ["property"] and in_vertex:
                if words[1] == "list":
                    raise ValueError("list properties in vertex element are unsupported")
                properties.append((words[2], TYPE_MAP[words[1]]))
            elif words[:1] == ["end_header"]:
                offset = handle.tell()
                break
    if count < 1:
        raise ValueError("PLY has no vertices")
    dtype = np.dtype(properties, align=False)
    expected = offset + count * dtype.itemsize
    if path.stat().st_size < expected:
        raise ValueError(("truncated PLY", path.stat().st_size, expected))
    return np.memmap(path, mode="r", offset=offset, dtype=dtype, shape=(count,)), [p[0] for p in properties], offset


def field(vertices: np.ndarray, names: list[str], stem: str, count: int) -> np.ndarray:
    keys = [f"{stem}_{index}" for index in range(count)]
    missing = [key for key in keys if key not in names]
    if missing:
        raise ValueError(f"missing {missing}")
    return np.column_stack([vertices[key] for key in keys]).astype(np.float32)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--maximum", type=int, default=2_000_000)
    parser.add_argument("--seed", type=int, default=161834)
    parser.add_argument("--scale", type=float, default=1.0)
    args = parser.parse_args()
    source = args.input.resolve()
    output = args.output.resolve()
    vertices, names, offset = read_vertices(source)
    total = len(vertices)
    if total > args.maximum:
        rng = np.random.default_rng(args.seed)
        selected = np.sort(rng.choice(total, args.maximum, replace=False))
        vertices = vertices[selected]
    xyz = np.column_stack([vertices[key] for key in ("x", "y", "z")]).astype(np.float32)
    source_center = np.median(xyz, axis=0)
    xyz -= source_center
    xyz *= args.scale
    scales = np.exp(field(vertices, names, "scale", 3)).clip(0.003, 2.5) * args.scale
    quaternion = field(vertices, names, "rot", 4)
    quaternion /= np.linalg.norm(quaternion, axis=1, keepdims=True).clip(1e-9)
    if all(f"f_dc_{index}" in names for index in range(3)):
        rgb = np.clip(0.5 + SH_C0 * field(vertices, names, "f_dc", 3), 0.0, 1.0)
    elif all(key in names for key in ("red", "green", "blue")):
        rgb = np.column_stack([vertices[key] for key in ("red", "green", "blue")]).astype(np.float32) / 255.0
    else:
        raise ValueError("PLY contains neither f_dc_* nor RGB")
    opacity = np.asarray(vertices["opacity"], np.float32)
    opacity = 1.0 / (1.0 + np.exp(-opacity))
    packed = np.column_stack((xyz, scales, quaternion, rgb, opacity)).astype(np.float32)
    if packed.shape[1] != 14 or not np.isfinite(packed).all():
        raise ValueError((packed.shape, np.isfinite(packed).all()))
    output.parent.mkdir(parents=True, exist_ok=True)
    packed.tofile(output)
    report = {
        "schema": "rivet-gaussian-stream-v1",
        "source_sha256": sha256(source),
        "source_vertices": total,
        "retained_vertices": len(packed),
        "source_header_bytes": offset,
        "source_properties": names,
        "output_sha256": sha256(output),
        "output_bytes": output.stat().st_size,
        "source_center": source_center.tolist(),
        "position_bounds_m": [packed[:, :3].min(0).tolist(), packed[:, :3].max(0).tolist()],
        "scale_percentiles_m": np.percentile(packed[:, 3:6], [1, 50, 99], axis=0).tolist(),
        "opacity_percentiles": np.percentile(packed[:, 13], [1, 50, 99]).tolist(),
    }
    output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({key: report[key] for key in ("source_vertices", "retained_vertices", "output_sha256")}, indent=2))


if __name__ == "__main__":
    main()
