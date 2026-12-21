#!/usr/bin/env python3
"""Build a reduced-order police-car safety-cell deformation cache.

The cache separates visible shell contact from four structural load paths.  It
does not alter rigid-body positions, rotations, contact events, or tyre motion.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


SURFACE_MATERIALS = np.array((0, 1, 2, 3, 4, 7, 8, 9, 10, 13, 14, 15), np.int16)
INNER_MATERIALS = np.array((7, 8, 14, 15), np.int16)
CACHE_SCHEMA = "parallax-reduced-structure-v1"


def smooth(a: float, b: float, x: np.ndarray) -> np.ndarray:
    u = np.clip((x - a) / (b - a), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def band(x: np.ndarray, a: float, b: float, c: float, d: float) -> np.ndarray:
    return smooth(a, b, x) * (1.0 - smooth(c, d, x))


def member_channels(model: dict[str, np.ndarray]) -> np.ndarray:
    """Return continuous membership weights for roof, pillars, sill and inner rail."""
    p = np.asarray(model["vertices"], np.float32)
    mat = np.asarray(model["mat"], np.int16).reshape(-1)
    wheel = np.asarray(model["wheel"], np.int16).reshape(-1)
    # All non-wheel vertices sharing a structural coordinate follow the same
    # member path.  This also moves glass seals, trim and inner cards with the
    # adjacent shell instead of opening cracks along duplicated mesh corners.
    body = wheel == 0
    cabin = band(p[:, 1], -1.91, -1.66, 0.91, 1.14)
    side = smooth(0.48, 0.79, np.abs(p[:, 0]))

    roof_skin = smooth(0.56, 0.73, p[:, 2]) * cabin
    roof_edge = side * smooth(0.43, 0.68, p[:, 2]) * cabin
    roof = np.maximum(roof_skin * 0.58, roof_edge)

    pillar_y = np.maximum.reduce(
        (
            band(p[:, 1], -1.84, -1.64, -1.38, -1.18),
            band(p[:, 1], -0.72, -0.52, -0.25, -0.04),
            band(p[:, 1], 0.57, 0.73, 0.98, 1.14),
        )
    )
    pillar = side * pillar_y * band(p[:, 2], -0.02, 0.19, 0.69, 0.82)

    sill = side * band(p[:, 1], -1.92, -1.65, 0.91, 1.17) * band(p[:, 2], -0.67, -0.59, -0.27, -0.15)
    inner = np.isin(mat, INNER_MATERIALS).astype(np.float32)
    inner *= np.maximum(roof * 0.88, np.maximum(pillar * 0.92, sill * 0.84))

    channels = np.column_stack((roof, pillar, sill, inner)).astype(np.float32)
    channels[~body] = 0.0
    return np.clip(channels, 0.0, 1.0)


def _bilinear_response(
    imposed: np.ndarray, stiffness: float, yield_force: float, hardening: float, rate_limit: float
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Monotonic bilinear response with a persistent plastic displacement."""
    state = np.zeros_like(imposed, np.float32)
    force = np.zeros_like(imposed, np.float32)
    plastic = np.zeros_like(imposed, np.float32)
    yield_disp = yield_force / stiffness
    previous = 0.0
    for i, target in enumerate(imposed):
        target = max(float(target), previous)
        target = min(target, previous + rate_limit)
        elastic_trial = stiffness * target
        if elastic_trial <= yield_force:
            force[i] = elastic_trial
        else:
            over = target - yield_disp
            force[i] = yield_force + stiffness * hardening * over
            plastic[i] = over * (1.0 - hardening)
        state[i] = target
        if i:
            plastic[i] = max(plastic[i], plastic[i - 1])
        previous = target
    return state, force, plastic


def solve_states(world: dict[str, np.ndarray]) -> tuple[np.ndarray, dict]:
    """Solve four monotonic reduced-order members on both sides of the safety cell."""
    crush = np.asarray(world["crush"], np.float32)
    if crush.ndim != 2 or crush.shape[1] != 2:
        raise ValueError(f"expected crush[F,2], got {crush.shape}")
    frames = len(crush)
    state = np.zeros((frames, 2, 4), np.float32)
    force = np.zeros((frames, 2, 3), np.float32)
    plastic = np.zeros((frames, 2, 3), np.float32)

    # Roof rail yields first, pillars take the next load increment, and the
    # rocker only moves after the upper safety cell has accumulated damage.
    specifications = (
        (0.0025, 0.96, 1.65e6, 73e3, 0.075, 0.0050),
        (0.0100, 0.76, 2.20e6, 91e3, 0.055, 0.0045),
        (0.0500, 0.22, 4.80e6, 118e3, 0.028, 0.0020),
    )
    for side in range(2):
        for member, (onset, gain, stiffness, yield_force, hardening, rate_limit) in enumerate(specifications):
            imposed = np.maximum.accumulate(np.maximum(0.0, crush[:, side] - onset) * gain)
            response, member_force, member_plastic = _bilinear_response(
                imposed, stiffness, yield_force, hardening, rate_limit
            )
            state[:, side, member] = response
            force[:, side, member] = member_force
            plastic[:, side, member] = member_plastic
        # Plastic hinge rotation follows permanent rail displacement.  The
        # clamp is a visual safety bound, not a measured material parameter.
        state[:, side, 3] = np.clip(plastic[:, side, 0] / 0.37, 0.0, 0.22)

    delta = np.diff(state, axis=0)
    increments = np.maximum(np.diff(state[..., :3], axis=0), 0.0)
    energy = np.sum(force[1:] * increments, axis=0) / 1000.0
    audit = {
        "schema": CACHE_SCHEMA,
        "frames": int(frames),
        "sides": ["negative_local_x", "positive_local_x"],
        "maximum_state": state.max(axis=0).round(7).tolist(),
        "maximum_force_kn": (force.max(axis=0) / 1000.0).round(3).tolist(),
        "maximum_plastic_displacement_m": plastic.max(axis=0).round(7).tolist(),
        "absorbed_energy_kj": energy.round(4).tolist(),
        "maximum_frame_increment_m": float(np.max(np.abs(delta[..., :3]))),
        "nonfinite_values": int(np.size(state) - np.count_nonzero(np.isfinite(state))),
        "monotonic_violations": int(np.count_nonzero(delta[..., :3] < -1e-7)),
    }
    return state, audit


def build(model_path: Path, world_path: Path, output_path: Path, audit_path: Path) -> dict:
    model = dict(np.load(model_path))
    world = dict(np.load(world_path))
    channels = member_channels(model)
    state, audit = solve_states(world)
    material = np.asarray(model["mat"]).reshape(-1)
    wheel = np.asarray(model["wheel"]).reshape(-1)
    _, coordinate_group = np.unique(np.asarray(model["vertices"], np.float32), axis=0, return_inverse=True)
    group_min = np.full((coordinate_group.max() + 1, 3), np.inf, np.float32)
    group_max = np.full_like(group_min, -np.inf)
    np.minimum.at(group_min, coordinate_group, channels[:, :3])
    np.maximum.at(group_max, coordinate_group, channels[:, :3])
    channel_gap = np.max(group_max - group_min, axis=1)
    audit.update(
        {
            "vertices": int(len(channels)),
            "weighted_vertices": [int(np.count_nonzero(channels[:, i] > 0.01)) for i in range(4)],
            "wheel_vertices_weighted": int(np.count_nonzero(channels[wheel > 0])),
            "surface_vertices_weighted": int(
                np.count_nonzero((channels[:, :3].max(axis=1) > 0.01) & np.isin(material, SURFACE_MATERIALS))
            ),
            "exact_coordinate_groups": int(len(channel_gap)),
            "member_channel_discontinuities": int(np.count_nonzero(channel_gap > 1e-7)),
            "maximum_member_channel_gap": float(channel_gap.max()),
            "model_sha256": hashlib.sha256(model_path.read_bytes()).hexdigest(),
            "world_sha256": hashlib.sha256(world_path.read_bytes()).hexdigest(),
        }
    )
    if (
        audit["nonfinite_values"]
        or audit["monotonic_violations"]
        or audit["wheel_vertices_weighted"]
        or audit["member_channel_discontinuities"]
    ):
        raise ValueError(audit)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    audit_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output_path,
        channels=channels,
        state=state,
        model_sha256=np.array(audit["model_sha256"]),
        world_sha256=np.array(audit["world_sha256"]),
        schema=np.array(CACHE_SCHEMA),
    )
    audit_path.write_text(json.dumps(audit, indent=2) + "\n")
    return audit


def load_or_build(
    model_path: Path, world_path: Path, output_path: Path, audit_path: Path
) -> tuple[np.ndarray, np.ndarray]:
    """Return a current cache, rebuilding when either source hash changes."""
    expected_model = hashlib.sha256(model_path.read_bytes()).hexdigest()
    expected_world = hashlib.sha256(world_path.read_bytes()).hexdigest()
    if output_path.exists():
        cache = np.load(output_path)
        current = (
            "schema" in cache
            and str(cache["schema"]) == CACHE_SCHEMA
            and str(cache["model_sha256"]) == expected_model
            and str(cache["world_sha256"]) == expected_world
        )
        if current:
            return np.asarray(cache["channels"], np.float32), np.asarray(cache["state"], np.float32)
    build(model_path, world_path, output_path, audit_path)
    cache = np.load(output_path)
    return np.asarray(cache["channels"], np.float32), np.asarray(cache["state"], np.float32)


def main() -> None:
    experiment = Path(__file__).resolve().parents[1]
    root = experiment.parents[1]
    parser = argparse.ArgumentParser()
    parser.add_argument("model", nargs="?", type=Path, default=root / ".runtime/recoil/models/police.npz")
    parser.add_argument("world", nargs="?", type=Path, default=experiment.parent / "2026-12-21-recoil/solve/world.npz")
    parser.add_argument("output", nargs="?", type=Path, default=root / ".runtime/parallax/structure.npz")
    parser.add_argument("audit", nargs="?", type=Path, default=experiment / "evidence/structure.json")
    args = parser.parse_args()
    print(json.dumps(build(args.model, args.world, args.output, args.audit), indent=2))


if __name__ == "__main__":
    main()
