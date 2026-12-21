#!/usr/bin/env python3
"""Validate the renderer-facing Recoil NPZ contract without importing Blender."""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
TARGETS = {
    "police": (1.94, 4.96, 1.52),
    "pickup": (2.12, 5.65, 1.92),
}
EXPECTED_PAINT = {"police": {0, 1}, "pickup": {2}}


def validate(path: Path, kind: str) -> dict[str, object]:
    with np.load(path, allow_pickle=False) as archive:
        expected = {"vertices", "normals", "mat", "wheel", "centers"}
        if set(archive.files) != expected:
            raise AssertionError(f"{path}: keys {archive.files}, expected {sorted(expected)}")
        vertices = archive["vertices"]
        normals = archive["normals"]
        material = archive["mat"]
        wheel = archive["wheel"]
        centers = archive["centers"]

    count = len(vertices)
    if vertices.dtype != np.float32 or normals.dtype != np.float32:
        raise AssertionError(f"{path}: vertices and normals must be float32")
    if vertices.shape != normals.shape or vertices.ndim != 2 or vertices.shape[1] != 3:
        raise AssertionError(f"{path}: invalid vertex/normal shapes")
    if count % 3 or material.shape != (count,) or wheel.shape != (count,):
        raise AssertionError(f"{path}: attributes are not a flat triangle stream")
    if centers.dtype != np.float32 or centers.shape != (5, 3):
        raise AssertionError(f"{path}: centers must be float32 (5,3)")
    if not np.isfinite(vertices).all() or not np.isfinite(normals).all():
        raise AssertionError(f"{path}: non-finite vertex data")
    if set(np.unique(wheel).tolist()) != {0, 1, 2, 3, 4}:
        raise AssertionError(f"{path}: wheel groups must be exactly 0..4")
    used_materials = set(np.unique(material).tolist())
    if not used_materials.issubset(set(range(16))) or not EXPECTED_PAINT[kind].issubset(used_materials):
        raise AssertionError(f"{path}: material palette mismatch {sorted(used_materials)}")
    if not np.allclose(centers[0], 0.0, atol=1e-6):
        raise AssertionError(f"{path}: centers[0] is not the body origin")
    # Contract order: front-left, front-right, rear-left, rear-right.
    if not (centers[1, 0] < 0 < centers[2, 0] and centers[3, 0] < 0 < centers[4, 0]):
        raise AssertionError(f"{path}: left/right wheel center order is wrong")
    if not (centers[1, 1] > centers[3, 1] and centers[2, 1] > centers[4, 1]):
        raise AssertionError(f"{path}: front/rear wheel center order is wrong")
    for left, right in ((1, 2), (3, 4)):
        if not np.allclose(centers[left] * (-1, 1, 1), centers[right], atol=2e-5):
            raise AssertionError(f"{path}: axle {left}/{right} is not symmetric")

    height = TARGETS[kind][2]
    tyre_bottoms = [float(vertices[wheel == group, 2].min()) for group in range(1, 5)]
    if not np.allclose(tyre_bottoms, -height * 0.5, atol=1e-4):
        raise AssertionError(f"{path}: tyre bottoms {tyre_bottoms}")
    normal_error = float(np.max(np.abs(np.linalg.norm(normals, axis=1) - 1.0)))
    if normal_error > 2e-4:
        raise AssertionError(f"{path}: normals are not unit length ({normal_error})")
    bounds = (vertices.min(axis=0), vertices.max(axis=0))
    if not np.allclose(bounds[0][:2], -bounds[1][:2], atol=2e-4):
        raise AssertionError(f"{path}: horizontal geometric center is not the origin")

    return {
        "file": str(path),
        "triangles": count // 3,
        "materials": sorted(used_materials),
        "bounds": [bounds[0].round(6).tolist(), bounds[1].round(6).tolist()],
        "max_normal_error": normal_error,
        "tyre_bottoms": tyre_bottoms,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model-dir", type=Path, default=ROOT / ".runtime/recoil/models")
    args = parser.parse_args()
    for kind in ("police", "pickup"):
        print(validate(args.model_dir / f"{kind}.npz", kind))


if __name__ == "__main__":
    main()
