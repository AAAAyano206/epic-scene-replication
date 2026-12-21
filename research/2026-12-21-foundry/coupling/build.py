#!/usr/bin/env python3
"""Couple roof/pillar plastic collapse back into the 120 Hz rollover state.

The accepted rigid-body solve remains the trajectory predictor.  This module
recovers ground reactions from its linear and angular acceleration, resolves
those reactions through two nonlinear roof rails, and feeds the resulting
support-height and roll correction back through a damped inertial response.
It is a reduced co-simulation for a picture, not a vehicle-safety model.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


START, STOP = 6120, 7680
VEHICLES = ((11, "police8"), (12, "police9"))
MASS_KG = 1600.0
ROLL_INERTIA_KGM2 = 780.0
ROOF_TRACK_M = 1.72
YIELD_FORCE_N = 32_000.0
ELASTIC_STIFFNESS_N_M = 2_800_000.0
POST_YIELD_STIFFNESS_N_M = 410_000.0
MAX_CRUSH_M = 0.19


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def smooth(values: np.ndarray, radius: int = 5, sigma: float = 2.0) -> np.ndarray:
    x = np.arange(-radius, radius + 1)
    kernel = np.exp(-0.5 * (x / sigma) ** 2)
    kernel /= kernel.sum()
    return np.convolve(values, kernel, mode="same")


def reaction(state: np.ndarray, minimum_z: np.ndarray, body: int, hz: int):
    """Infer left/right roof-rail load from inertial balance at road contact."""
    dt = 1.0 / hz
    z = state[:, body, 2].astype(np.float64)
    roll = np.unwrap(state[:, body, 5].astype(np.float64))
    az = smooth(np.gradient(np.gradient(z, dt), dt))
    angular = smooth(np.gradient(np.gradient(roll, dt), dt))
    normal = np.maximum(0.0, MASS_KG * (az + 9.81))
    moment = ROLL_INERTIA_KGM2 * angular
    inverted = np.clip((-np.cos(roll) - 0.50) / 0.45, 0.0, 1.0)
    proximity = np.clip((0.14 - minimum_z[:, body]) / 0.12, 0.0, 1.0)
    gate = inverted * proximity
    left = np.maximum(0.0, normal * 0.5 + moment / ROOF_TRACK_M) * gate
    right = np.maximum(0.0, normal * 0.5 - moment / ROOF_TRACK_M) * gate
    return np.column_stack((left, right)), gate


def collapse(force: np.ndarray) -> np.ndarray:
    elastic_yield = YIELD_FORCE_N / ELASTIC_STIFFNESS_N_M
    target = np.where(
        force <= YIELD_FORCE_N,
        force / ELASTIC_STIFFNESS_N_M,
        elastic_yield + (force - YIELD_FORCE_N) / POST_YIELD_STIFFNESS_N_M,
    )
    target = np.minimum(target, MAX_CRUSH_M)
    # Plastic shortening is irreversible.  Limit growth by a 3.0 m/s rail
    # collapse speed so a single acceleration sample cannot pop the roof.
    plastic = np.zeros_like(target)
    for frame in range(1, len(target)):
        plastic[frame] = np.maximum(
            plastic[frame - 1],
            np.minimum(target[frame], plastic[frame - 1] + 3.0 / 120.0),
        )
    return plastic


def inertial_follow(target: np.ndarray, hz: int, frequency: float, damping: float) -> np.ndarray:
    """Second-order support response, integrated at 4x the render clock."""
    position = np.zeros_like(target)
    velocity = np.zeros(target.shape[1], dtype=np.float64)
    step = 1.0 / (hz * 4)
    omega = 2 * np.pi * frequency
    for frame in range(1, len(target)):
        for substep in range(4):
            u = (substep + 1) / 4
            demand = target[frame - 1] * (1 - u) + target[frame] * u
            acceleration = omega**2 * (demand - position[frame - 1]) - 2 * damping * omega * velocity
            velocity += acceleration * step
            position[frame - 1] += velocity * step
        position[frame] = position[frame - 1]
    return position


def body_correction(state: np.ndarray, minimum_z: np.ndarray, body: int, hz: int):
    force, gate = reaction(state, minimum_z, body, hz)
    rails = collapse(force)
    average = rails.mean(axis=1)
    tilt = np.clip((rails[:, 0] - rails[:, 1]) / ROOF_TRACK_M, -0.055, 0.055)
    z = inertial_follow((-average * gate)[:, None], hz, 5.8, 0.94)[:, 0]
    angle = inertial_follow((tilt * gate)[:, None], hz, 7.2, 0.98)[:, 0]
    return rails, force, z, angle


def shell_feedback(displacement: np.ndarray, rest: np.ndarray, rails: np.ndarray) -> np.ndarray:
    """Move roof and aperture nodes inward while retaining Forge impact dents."""
    result = displacement.astype(np.float32)
    x = rest[:, 0]
    z = rest[:, 2]
    pillar = np.clip((z - 0.66) / 0.82, 0.0, 1.0)
    roof = np.clip((z - 1.12) / 0.35, 0.0, 1.0)
    side = np.clip((x / 0.94 + 1.0) * 0.5, 0.0, 1.0)
    crush = rails[:, 0, None] * (1.0 - side) + rails[:, 1, None] * side
    result[:, :, 2] -= crush * pillar
    # Door apertures pull inward as each roof rail shortens.  The centre roof
    # receives less lateral motion, preventing an artificial knife-edge fold.
    result[:, :, 0] -= np.sign(x)[None, :] * crush * roof * (0.22 + 0.17 * np.abs(x))[None, :]
    return result.astype(np.float16)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--strain", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)

    with np.load(args.state, allow_pickle=False) as source:
        state_pack = {key: source[key] for key in source.files}
    with np.load(args.strain, allow_pickle=False) as source:
        strain_pack = {key: source[key] for key in source.files}
    state = state_pack["state"].astype(np.float64)
    minimum_z = state_pack["collision_min_z"].astype(np.float64)
    hz = int(state_pack["hz"])
    names = list(map(str, state_pack["names"]))
    shell = strain_pack["displacement"].copy()
    rest = strain_pack["rest"].astype(np.float64)
    audit = []

    for slot, (body, name) in enumerate(VEHICLES):
        assert names[body] == name
        rails, force, dz, droll = body_correction(state, minimum_z, body, hz)
        state[:, body, 2] += dz
        state[:, body, 5] += droll
        shell[:, slot] = shell_feedback(shell[:, slot], rest, rails[START:STOP + 1])
        active = np.flatnonzero(rails.max(axis=1) > 1e-5)
        audit.append({
            "vehicle": name,
            "first_roof_collapse_frame": int(active[0]) if len(active) else None,
            "maximum_left_right_crush_m": np.round(rails.max(axis=0), 6).tolist(),
            "maximum_ground_reaction_kn": round(float(force.max() / 1000), 3),
            "final_body_z_change_m": round(float(dz[-1]), 6),
            "maximum_roll_correction_deg": round(float(np.degrees(np.abs(droll).max())), 5),
        })

    state_pack["state"] = state.astype(np.float32)
    np.savez_compressed(args.output / "state.npz", **state_pack)
    strain_pack["displacement"] = shell
    strain_pack["solver"] = np.asarray("foundry-inertial-roof-coupling-v1")
    strain_pack["source_state_sha256"] = np.asarray(sha(args.state))
    np.savez_compressed(args.output / "strain.npz", **strain_pack)
    report = {
        "schema": "foundry-roof-coupling-v1",
        "hz": hz,
        "vehicles": audit,
        "source_state_sha256": sha(args.state),
        "source_strain_sha256": sha(args.strain),
        "output_state_sha256": sha(args.output / "state.npz"),
        "output_strain_sha256": sha(args.output / "strain.npz"),
        "limitations": [
            "Reduced two-rail roof and pillar model, not a homologated full-vehicle finite-element solve.",
            "The accepted horizontal path and the two vault impact times remain frozen.",
            "Ground reaction is recovered from the accepted motion; suspension and tyre forces are not re-solved.",
        ],
    }
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
