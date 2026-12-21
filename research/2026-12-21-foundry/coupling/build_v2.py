#!/usr/bin/env python3
"""Closed-loop two-rail rollover/contact co-simulation.

Each 1/480 s substep evaluates the updated body pose, rail compression and
compression rate, computes a new road reaction, advances irreversible rail
collapse, and feeds the reaction difference back to vertical and roll motion.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from build import START, STOP, VEHICLES, reaction, sha, shell_feedback


MASS = 1600.0
INERTIA = 780.0
HALF_TRACK = 0.86
ELASTIC = 2_800_000.0
HARDENING = 260_000.0
YIELD = 22_000.0
GROUND_K = 2_100_000.0
GROUND_C = 24_000.0
VISCOSITY = 32_000.0
MAX_CRUSH = 0.19


def integrate(base_force: np.ndarray, gate: np.ndarray, hz: int):
    count = len(gate)
    substeps = 4
    dt = 1.0 / (hz * substeps)
    qz = np.zeros(count); angle = np.zeros(count)
    vz = np.zeros(count); omega = np.zeros(count)
    plastic = np.zeros((count, 2)); compression = np.zeros((count, 2))
    force = np.zeros((count, 2)); dissipated = np.zeros(count)
    rail_x = np.array((-HALF_TRACK, HALF_TRACK))
    current_force = np.zeros(2)
    p = np.zeros(2)
    z = theta = zdot = w = 0.0
    for frame in range(1, count):
        for substep in range(substeps):
            u = (substep + 1) / substeps
            f0 = base_force[frame - 1] * (1 - u) + base_force[frame] * u
            g = gate[frame - 1] * (1 - u) + gate[frame] * u
            f = current_force.copy()
            pdot = np.zeros(2)
            # Fixed-point contact/material loop at the updated pose.
            for _ in range(7):
                elastic = f / ELASTIC
                total = p + elastic
                yield_force = YIELD + HARDENING * p
                pdot = np.clip(np.maximum(0.0, f - yield_force) / VISCOSITY, 0.0, 2.3)
                gap = z + total + theta * rail_x
                gap_rate = zdot + pdot + w * rail_x
                candidate = np.maximum(0.0, f0 - g * (GROUND_K * gap + GROUND_C * gap_rate))
                candidate = np.minimum(candidate, 240_000.0)
                f = 0.58 * f + 0.42 * candidate
            p_next = np.minimum(MAX_CRUSH, p + pdot * dt)
            dissipated[frame] += float(np.sum((YIELD + HARDENING * p) * (p_next - p)))
            p = np.maximum(p, p_next)
            delta = f - f0
            az = delta.sum() / MASS
            # Virtual work gives d(height)/d(theta)=x.  Therefore the right
            # rail supplies positive generalized roll force and the left rail
            # supplies negative force around the inverted equilibrium.
            alpha = HALF_TRACK * (delta[1] - delta[0]) / INERTIA
            # Small velocity-proportional loss represents substructure inertia
            # omitted by the two-rail reduction. It cannot create a rebound.
            if g > 0:
                az -= 1.8 * zdot
                alpha -= 1.5 * w
            zdot += az * dt; z += zdot * dt
            w += alpha * dt; theta += w * dt
            current_force = f
        qz[frame], angle[frame] = z, theta
        vz[frame], omega[frame] = zdot, w
        plastic[frame] = p
        force[frame] = current_force
        compression[frame] = p + current_force / ELASTIC
    return dict(qz=qz, angle=angle, vz=vz, omega=omega, plastic=plastic,
                compression=compression, force=force, dissipated=dissipated)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--strain", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args(); args.output.mkdir(parents=True, exist_ok=True)
    with np.load(args.state, allow_pickle=False) as source:
        state_pack = {key: source[key] for key in source.files}
    with np.load(args.strain, allow_pickle=False) as source:
        strain_pack = {key: source[key] for key in source.files}
    base_state = state_pack["state"].astype(np.float64)
    state = base_state.copy()
    minimum_z = state_pack["collision_min_z"].astype(np.float64)
    hz = int(state_pack["hz"]); rest = strain_pack["rest"].astype(np.float64)
    shell = strain_pack["displacement"].copy(); audit = []; histories = {}
    for slot, (body, name) in enumerate(VEHICLES):
        drive, gate = reaction(base_state, minimum_z, body, hz)
        result = integrate(drive, gate, hz)
        state[:, body, 2] += result["qz"]
        state[:, body, 5] += result["angle"]
        shell[:, slot] = shell_feedback(shell[:, slot], rest, result["compression"][START:STOP + 1])
        active = np.flatnonzero(result["plastic"].max(axis=1) > 1e-5)
        histories[f"{name}_compression_m"] = result["compression"].astype(np.float32)
        histories[f"{name}_plastic_m"] = result["plastic"].astype(np.float32)
        histories[f"{name}_reaction_n"] = result["force"].astype(np.float32)
        histories[f"{name}_body_correction"] = np.column_stack((result["qz"], result["angle"])).astype(np.float32)
        audit.append({
            "vehicle": name,
            "first_plastic_frame": None if not len(active) else int(active[0]),
            "maximum_plastic_left_right_m": np.round(result["plastic"].max(axis=0), 6).tolist(),
            "maximum_total_compression_left_right_m": np.round(result["compression"].max(axis=0), 6).tolist(),
            "maximum_closed_loop_reaction_kn": round(float(result["force"].max() / 1000), 3),
            "dissipated_plastic_energy_kj": round(float(result["dissipated"].sum() / 1000), 3),
            "final_body_z_change_m": round(float(result["qz"][-1]), 6),
            "final_roll_change_deg": round(float(np.degrees(result["angle"][-1])), 6),
            "maximum_added_vertical_speed_m_s": round(float(np.abs(result["vz"]).max()), 5),
        })
    state_pack["state"] = state.astype(np.float32)
    np.savez_compressed(args.output / "state.npz", **state_pack)
    strain_pack["displacement"] = shell
    strain_pack["solver"] = np.asarray("foundry-closed-loop-roof-coupling-v2")
    strain_pack["source_state_sha256"] = np.asarray(sha(args.state))
    np.savez_compressed(args.output / "strain.npz", **strain_pack)
    np.savez_compressed(args.output / "history.npz", **histories)
    report = {"schema": "foundry-closed-loop-roof-coupling-v2", "hz": hz,
              "substep_hz": hz * 4, "vehicles": audit,
              "source_state_sha256": sha(args.state), "source_strain_sha256": sha(args.strain),
              "output_state_sha256": sha(args.output / "state.npz"),
              "output_strain_sha256": sha(args.output / "strain.npz")}
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2)); return 0


if __name__ == "__main__":
    raise SystemExit(main())
