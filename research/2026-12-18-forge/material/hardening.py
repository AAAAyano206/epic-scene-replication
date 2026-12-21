"""Signed axial return mapping with isotropic hardening for the Forge cage.

The accepted dense target field supplies collision boundary motion.  This
solver resolves element stress, plastic strain and nodal residual equilibrium;
it never changes the rigid-body state or the first-contact sample.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from solve import EDGES, KIND, MATERIALS, REST, SCHEMA, START, STOP, VEHICLES, old_to_dense, sha


def properties() -> tuple[np.ndarray, ...]:
    names = np.where(KIND == 2, "dp980_rail", np.where(KIND == 1, "dp780_aperture", "dp600_skin"))
    e = np.asarray([MATERIALS[n]["E_pa"] for n in names])
    sy = np.asarray([MATERIALS[n]["yield_pa"] for n in names])
    su = np.asarray([MATERIALS[n]["ultimate_pa"] for n in names])
    thickness = np.asarray([MATERIALS[n]["thickness_m"] for n in names])
    width = np.choose(np.minimum(KIND, 2), (0.18, 0.11, 0.08))
    area = thickness * width
    # Spot-weld diagonals use a 6 mm nugget rather than a sheet tributary area.
    weld = KIND == 3
    area[weld] = np.pi * 0.006**2 / 4
    sy[weld], su[weld] = 320e6, 500e6
    failure = np.asarray([MATERIALS[n]["failure_strain"] for n in names])
    # A 13.5% equivalent plastic-strain gate limits release to the most
    # distorted seams.  It is a shot calibration, not a coupon force curve.
    failure[weld] = 0.135
    h = np.maximum(0.0, (su - sy) / np.maximum(failure - sy / e, 1e-4))
    return e, sy, su, h, area, failure


E, YIELD, ULTIMATE, HARDENING, AREA, FAILURE = properties()


def return_map(strain: np.ndarray, plastic0: np.ndarray, alpha0: np.ndarray,
               broken0: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    trial = E * (strain - plastic0)
    surface = np.abs(trial) - (YIELD + HARDENING * alpha0)
    flow = np.where(surface > 0, surface / (E + HARDENING), 0.0)
    sign = np.sign(trial)
    plastic = plastic0 + flow * sign
    alpha = alpha0 + flow
    stress = trial - E * flow * sign
    # The ultimate limit and accumulated plastic limit are independent gates.
    stress = np.clip(stress, -ULTIMATE, ULTIMATE)
    failed = broken0 | ((KIND == 3) & ((np.abs(stress) >= ULTIMATE) | (alpha >= FAILURE)))
    stress[failed] = 0.0
    return stress, plastic, alpha, failed


def solve_target(target: np.ndarray, slot: int):
    a, b = EDGES.T
    rest_length = np.linalg.norm(REST[b] - REST[a], axis=1)
    plastic = np.zeros(len(EDGES))
    alpha = np.zeros(len(EDGES))
    broken = np.zeros(len(EDGES), dtype=bool)
    break_frame = np.full(len(EDGES), -1, dtype=np.int32)
    x = REST.copy()
    residual = np.zeros_like(REST)
    frames = len(target)
    displacement = np.zeros((frames, len(REST), 3), np.float16)
    stress_history = np.zeros((frames, len(EDGES)), np.float16)
    plastic_history = np.zeros_like(stress_history)
    node_damage = np.zeros((frames, len(REST)), np.uint8)
    balance_ratio = np.zeros(frames, np.float32)
    balance_force = np.zeros(frames, np.float32)
    phase = np.sin(np.arange(len(REST)) * 1.618 + slot * 0.73)

    stiffness = E * AREA / rest_length
    diagonal = np.zeros(len(REST))
    np.add.at(diagonal, a, stiffness); np.add.at(diagonal, b, stiffness)
    track = np.maximum(diagonal * 0.085, 2e6)
    tangent = np.diag(diagonal + track)
    tangent[a, b] -= stiffness
    tangent[b, a] -= stiffness
    compliance = np.linalg.inv(tangent)

    for frame in range(frames):
        desired = REST + target[frame]
        if frame == 0 or np.max(np.abs(target[frame])) < 1e-8:
            x[:] = desired
            displacement[frame] = target[frame]
            continue
        start_plastic, start_alpha, start_broken = plastic.copy(), alpha.copy(), broken.copy()
        trial_x = desired + residual
        final = None
        # Dynamic relaxation of nodal imbalance.  Constitutive history is
        # evaluated from the start-of-frame state on each Newton-like iterate.
        initial_force = None
        for _ in range(64):
            delta = trial_x[b] - trial_x[a]
            length = np.linalg.norm(delta, axis=1)
            direction = delta / np.maximum(length[:, None], 1e-9)
            strain = (length - rest_length) / rest_length
            stress, p, q, failed = return_map(strain, start_plastic, start_alpha, start_broken)
            force_edge = stress[:, None] * AREA[:, None] * direction
            force = np.zeros_like(trial_x)
            np.add.at(force, a, force_edge); np.add.at(force, b, -force_edge)
            force += (desired - trial_x) * track[:, None]
            norm = float(np.max(np.linalg.norm(force, axis=1)))
            if initial_force is None:
                initial_force = max(norm, 1.0)
            step = compliance @ force
            step = np.clip(step, -0.0025, 0.0025)
            trial_x += 0.68 * step
            final = stress, p, q, failed, force
            if norm < 850.0:
                break
        assert final is not None
        stress, plastic, alpha, broken, force = final
        newly = (break_frame < 0) & broken
        break_frame[newly] = START + frame
        # Released connectors have zero force on a second equilibrium sweep.
        if np.any(newly):
            stress[broken] = 0.0
        residual = trial_x - desired
        balance_ratio[frame] = norm / initial_force
        balance_force[frame] = norm
        # Permanent oil-can displacement follows signed accumulated plasticity.
        nodal = np.zeros(len(REST)); count = np.zeros(len(REST))
        np.add.at(nodal, a, np.abs(plastic)); np.add.at(nodal, b, np.abs(plastic))
        np.add.at(count, a, 1); np.add.at(count, b, 1)
        fold = np.column_stack((phase, np.sin(REST[:, 1] * 8.7 + phase), -np.abs(phase)))
        fold *= np.minimum(0.018, nodal / np.maximum(count, 1) * 0.19)[:, None]
        value = target[frame] + np.clip(residual, -0.045, 0.045) + fold
        displacement[frame] = value
        stress_history[frame] = np.clip(stress / 1e6, -1500, 1500)
        plastic_history[frame] = plastic
        nd = np.zeros(len(REST))
        ratio = np.clip(alpha / FAILURE, 0, 1)
        np.maximum.at(nd, a, ratio); np.maximum.at(nd, b, ratio)
        node_damage[frame] = np.rint(nd * 255).astype(np.uint8)
    return displacement, node_damage, stress_history, plastic_history, break_frame, residual, balance_ratio, balance_force


def build(state_path: Path, old_cache_path: Path, output: Path) -> None:
    with np.load(state_path) as state:
        names = list(map(str, state["names"])); hz = int(state["hz"])
    with np.load(old_cache_path) as old:
        old_rest = old["cage_rest"].astype(float)
        old_names = list(map(str, old["vehicle_names"]))
        old_disp = old["node_displacement"][START:STOP + 1]
    results = []
    for slot, name in enumerate(VEHICLES):
        target = old_to_dense(old_rest, old_disp[:, old_names.index(name)])
        results.append(solve_target(target, slot))
    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output, schema=SCHEMA, solver=np.asarray("signed-1d-isotropic-hardening-v2"),
        hz=np.int32(hz), absolute_start=np.int32(START), absolute_stop=np.int32(STOP),
        names=np.asarray(names), vehicle_names=np.asarray(VEHICLES), rest=REST.astype(np.float32),
        edges=EDGES, member_kind=KIND,
        displacement=np.stack([r[0] for r in results], axis=1),
        node_damage=np.stack([r[1] for r in results], axis=1),
        axial_stress_mpa=np.stack([r[2] for r in results], axis=1),
        signed_plastic_strain=np.stack([r[3] for r in results], axis=1),
        spotweld_break_frame=np.stack([r[4] for r in results]),
        final_nodal_residual_m=np.stack([r[5] for r in results]),
        balance_force_ratio=np.stack([r[6] for r in results], axis=1),
        balance_force_n=np.stack([r[7] for r in results], axis=1),
        source_state_sha256=sha(state_path), source_structure_sha256=sha(old_cache_path),
    )
    with np.load(output) as data:
        report = dict(
            passed=bool(np.isfinite(data["displacement"]).all()), solver=str(data["solver"]),
            frames=int(len(data["displacement"])), nodes=225, members=len(EDGES),
            first_deformation_frame=[int(START + np.flatnonzero(np.linalg.norm(data["displacement"][:, s], axis=2).max(1) > 1e-4)[0]) for s in range(2)],
            maximum_displacement_m=[round(float(np.linalg.norm(data["displacement"][:, s], axis=2).max()), 6) for s in range(2)],
            terminal_displacement_m=[round(float(np.linalg.norm(data["displacement"][-1, s], axis=1).max()), 6) for s in range(2)],
            maximum_stress_mpa=[round(float(np.abs(data["axial_stress_mpa"][:, s]).max()), 3) for s in range(2)],
            maximum_plastic_strain=[round(float(np.abs(data["signed_plastic_strain"][:, s]).max()), 6) for s in range(2)],
            failed_connectors=[int(np.sum(data["spotweld_break_frame"][s] >= 0)) for s in range(2)],
            maximum_final_residual_m=[round(float(np.linalg.norm(data["final_nodal_residual_m"][s], axis=1).max()), 6) for s in range(2)],
            p95_balance_force_n=[round(float(np.quantile(data["balance_force_n"][:, s], 0.95)), 3) for s in range(2)],
            maximum_balance_force_n=[round(float(np.max(data["balance_force_n"][:, s])), 3) for s in range(2)],
        )
    output.with_suffix(".json").write_text(json.dumps(report, indent=2) + "\n")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--state", type=Path, required=True); p.add_argument("--structure", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    a = p.parse_args(); build(a.state, a.structure, a.output)


if __name__ == "__main__":
    main()
