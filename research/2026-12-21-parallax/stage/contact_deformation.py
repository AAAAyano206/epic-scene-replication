#!/usr/bin/env python3
"""Bake a bounded permanent side-shell dent from the unified stunt cache.

The returned three channels replace ``pigment`` only for body vertices. Wheel
vertices must retain their axle centres. Channel X is the diffused inward dent,
Y is the direct geometric intrusion, and Z is the normalized crease weight.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np


VAULT_HALF = np.array((1.70, 1.70, 1.55), np.float32)
SURFACE_MATERIALS = np.array((0, 1, 2, 3, 4, 7, 8, 9, 10, 11, 12, 13, 15), np.uint8)
GRID_SHAPE = (96, 160)
Y_RANGE = (-2.58, 2.58)
Z_RANGE = (-0.76, 0.90)
MAX_BAKED_DENT_M = 0.125


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _smooth(a: float, b: float, value: np.ndarray) -> np.ndarray:
    unit = np.clip((value - a) / (b - a), 0.0, 1.0)
    return unit * unit * (3.0 - 2.0 * unit)


def _grid_index(values: np.ndarray, bounds: tuple[float, float], size: int) -> np.ndarray:
    unit = (values - bounds[0]) / (bounds[1] - bounds[0])
    return np.clip(np.rint(unit * (size - 1)), 0, size - 1).astype(np.int32)


def _sample_grid(grid: np.ndarray, y: np.ndarray, z: np.ndarray) -> np.ndarray:
    gx = (y - Y_RANGE[0]) / (Y_RANGE[1] - Y_RANGE[0]) * (grid.shape[1] - 1)
    gy = (z - Z_RANGE[0]) / (Z_RANGE[1] - Z_RANGE[0]) * (grid.shape[0] - 1)
    valid = (gx >= 0.0) & (gx <= grid.shape[1] - 1) & (gy >= 0.0) & (gy <= grid.shape[0] - 1)
    gx = np.clip(gx, 0.0, grid.shape[1] - 1)
    gy = np.clip(gy, 0.0, grid.shape[0] - 1)
    x0 = np.floor(gx).astype(np.int32)
    y0 = np.floor(gy).astype(np.int32)
    x1 = np.minimum(x0 + 1, grid.shape[1] - 1)
    y1 = np.minimum(y0 + 1, grid.shape[0] - 1)
    fx = gx - x0
    fy = gy - y0
    values = (
        grid[y0, x0] * (1.0 - fx) * (1.0 - fy)
        + grid[y0, x1] * fx * (1.0 - fy)
        + grid[y1, x0] * (1.0 - fx) * fy
        + grid[y1, x1] * fx * fy
    )
    return np.where(valid, values, 0.0).astype(np.float32)


def build_channels(model: dict[str, np.ndarray], world: dict[str, np.ndarray]) -> tuple[np.ndarray, dict]:
    """Return per-vertex deformation channels and a serializable audit."""
    vertices = np.asarray(model["vertices"], np.float32)
    normals = np.asarray(model["normals"], np.float32)
    material = np.asarray(model["mat"], np.uint8).reshape(-1)
    wheel = np.asarray(model["wheel"], np.uint8).reshape(-1)
    positions = np.asarray(world["pos"], np.float32)
    rotations = np.asarray(world["rot"], np.float32)
    assert vertices.shape == normals.shape and vertices.shape[1] == 3
    assert len(vertices) == len(material) == len(wheel)
    assert positions.shape[1:] == (4, 3) and rotations.shape[1:] == (4, 3, 3)

    exterior = (
        (wheel == 0)
        & np.isin(material, SURFACE_MATERIALS)
        & (vertices[:, 0] < 0.12)
        & (normals[:, 0] < 0.20)
    )
    selected = np.flatnonzero(exterior)
    local_vertices = vertices[selected]
    direct = np.zeros(len(selected), np.float32)

    separation = np.linalg.norm(positions[:, 2, :2] - positions[:, 3, :2], axis=1)
    near_frames = np.flatnonzero(separation < 5.35)
    if not len(near_frames):
        raise ValueError("vault and police car never enter the contact search radius")

    contacted_frames: list[int] = []
    direct_vertex_frames = 0
    for frame in near_frames:
        police_position = positions[frame, 3]
        police_rotation = rotations[frame, 3]
        vault_position = positions[frame, 2]
        vault_rotation = rotations[frame, 2]
        world_vertices = local_vertices @ police_rotation.T + police_position
        vault_local = (world_vertices - vault_position) @ vault_rotation
        margins = VAULT_HALF - np.abs(vault_local)
        inside = np.all(margins > 0.0, axis=1)
        if not np.any(inside):
            continue
        contacted_frames.append(int(frame))
        direct_vertex_frames += int(np.count_nonzero(inside))
        rows = np.flatnonzero(inside)
        horizontal = margins[inside, :2]
        axis = np.argmin(horizontal, axis=1)
        push_vault = np.zeros((len(rows), 3), np.float32)
        chosen = horizontal[np.arange(len(rows)), axis] + 0.002
        signs = np.where(vault_local[inside, :2][np.arange(len(rows)), axis] < 0.0, -1.0, 1.0)
        push_vault[np.arange(len(rows)), axis] = chosen * signs
        push_world = push_vault @ vault_rotation.T
        push_police = push_world @ police_rotation
        inward = np.maximum(0.0, push_police[:, 0])
        direct[rows] = np.maximum(direct[rows], inward)

    raw = np.zeros(len(vertices), np.float32)
    raw[selected] = np.minimum(direct, MAX_BAKED_DENT_M)
    raw_contact = raw > 0.0005
    if not np.any(raw_contact):
        raise ValueError("contact search found overlap but no inward-facing shell response")

    grid = np.zeros(GRID_SHAPE, np.float32)
    iy = _grid_index(vertices[raw_contact, 2], Z_RANGE, GRID_SHAPE[0])
    ix = _grid_index(vertices[raw_contact, 1], Y_RANGE, GRID_SHAPE[1])
    np.maximum.at(grid, (iy, ix), raw[raw_contact])
    # Max propagation preserves a structural crease. The following Gaussian
    # makes the displacement continuous across split triangle vertices.
    dilated = cv.dilate(grid, cv.getStructuringElement(cv.MORPH_ELLIPSE, (9, 9)))
    blurred = cv.GaussianBlur(dilated, (17, 17), 3.1)
    field = np.minimum(MAX_BAKED_DENT_M, np.maximum(grid, blurred * 0.86))
    sampled = _sample_grid(field, vertices[:, 1], vertices[:, 2])
    side_weight = 1.0 - _smooth(-0.68, 0.10, vertices[:, 0])
    body_surface = (wheel == 0) & np.isin(material, SURFACE_MATERIALS)
    # Geometry depends only on position after raster diffusion. Split vertices
    # at a material or smoothing boundary therefore receive the same offset.
    baked = np.where(body_surface, sampled * side_weight, 0.0)
    baked = np.minimum(baked, MAX_BAKED_DENT_M).astype(np.float32)

    channels = np.zeros((len(vertices), 3), np.float32)
    channels[:, 0] = baked
    channels[:, 1] = raw
    channels[:, 2] = np.clip((baked - raw * 0.35) / MAX_BAKED_DENT_M, 0.0, 1.0)
    channels[wheel != 0] = 0.0
    audit = {
        "schema": "emulsion-contact-deformation-v1",
        "contact_frame_range": [min(contacted_frames), max(contacted_frames)],
        "searched_frames": int(len(near_frames)),
        "contacted_frames": int(len(contacted_frames)),
        "direct_vertex_frame_hits": direct_vertex_frames,
        "direct_vertices": int(np.count_nonzero(raw_contact)),
        "diffused_vertices": int(np.count_nonzero(baked > 0.0005)),
        "maximum_direct_intrusion_m": float(raw.max()),
        "maximum_baked_dent_m": float(baked.max()),
        "wheel_vertices_changed": int(np.count_nonzero(channels[wheel != 0])),
        "nonfinite_values": int(np.count_nonzero(~np.isfinite(channels))),
    }
    assert audit["wheel_vertices_changed"] == 0 and audit["nonfinite_values"] == 0
    return channels, audit


def load_or_build(
    model_path: Path,
    world_path: Path,
    cache_path: Path | None = None,
    report_path: Path | None = None,
) -> np.ndarray:
    """Load a matching cache or build one without modifying either input."""
    model_path = Path(model_path)
    world_path = Path(world_path)
    key = _sha256(model_path) + ":" + _sha256(world_path)
    if cache_path is not None and Path(cache_path).is_file():
        cached = np.load(cache_path, allow_pickle=False)
        if str(cached["key"]) == key:
            return np.asarray(cached["channels"], np.float32)
    with np.load(model_path, allow_pickle=False) as source:
        model = {name: source[name] for name in source.files}
    with np.load(world_path, allow_pickle=False) as source:
        world = {name: source[name] for name in source.files}
    channels, audit = build_channels(model, world)
    audit.update(model_sha256=key.split(":")[0], world_sha256=key.split(":")[1])
    if cache_path is not None:
        cache_path = Path(cache_path)
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(cache_path, key=np.asarray(key), channels=channels)
    if report_path is not None:
        report_path = Path(report_path)
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(audit, ensure_ascii=False, indent=2) + "\n")
    return channels


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path)
    parser.add_argument("world", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    channels = load_or_build(args.model, args.world, args.output, args.report)
    print(json.dumps({"vertices": len(channels), "maximum_m": float(channels[:, 0].max())}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
