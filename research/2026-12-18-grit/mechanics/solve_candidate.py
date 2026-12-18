#!/usr/bin/env python3
"""Run and export the chosen progressive-crush candidate from rest."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CONTACT = ROOT / "research/2026-12-18-harbor/contact"
DYNAMICS = ROOT / "research/2026-12-18-harbor/dynamics"
for module_path in (HERE, CONTACT, DYNAMICS):
    if str(module_path) not in sys.path:
        sys.path.insert(0, str(module_path))

import contact_solver  # type: ignore  # noqa: E402
import pickup_solver  # type: ignore  # noqa: E402
from search_interceptors import evaluate  # noqa: E402


def sampled_wheel_skid_overlap(
    simulation, events: list[dict], crush_speed_mps: float
) -> dict[str, float]:
    """Measure visible 120 Hz overlap using the progressively moved wheel.

    ``geom_pos`` is mutable in this reduced crush model.  Measuring every
    frame against the undeformed wheel centre therefore reports deformation
    travel as if it were penetration.  Reconstruct the exact bounded travel
    law from the recorded 240 Hz pair impulses and use that time-varying local
    centre instead.
    """
    state = simulation.pose.astype(float)
    matrix = Rotation.from_euler(
        "yxz", state[:, :, [5, 4, 3]].reshape(-1, 3)
    ).as_matrix().reshape(len(state), 13, 3, 3)
    result = {}
    for body, name, wheel_name, skid in (
        (11, "police8", "police8_crush_wheel_0", "skid3"),
        (12, "police9", "police9_crush_wheel_2", "skid0"),
    ):
        wheel_geom = simulation.m.geom(wheel_name).id
        user = simulation.m.geom_user[wheel_geom]
        axis, direction = int(user[0]), float(user[1])
        final_local = simulation.m.geom_pos[wheel_geom].copy()
        final_travel = max(0.0, direction * (final_local[axis] - user[2]))
        initial_local = final_local.copy()
        initial_local[axis] = user[2]
        initial_local[2] -= final_travel
        accumulated = 0.0
        travel = 0.0
        travel_240hz = []
        for impulse in simulation.pulses[:, 2, body, 0]:
            if impulse > 0:
                accumulated += impulse
                if accumulated > 1200:
                    energy = (accumulated * accumulated - 1200 * 1200) / (2 * 1350)
                    target = min(user[3], max(0.0, energy / user[4]))
                    increment = min(
                        max(0.0, user[3] - travel),
                        max(0.0, target - travel),
                        crush_speed_mps / 240,
                    )
                    travel += increment
            travel_240hz.append(travel)
        travel_120hz = np.r_[0.0, np.asarray(travel_240hz)[1::2]][:len(state)]
        local_wheel = np.tile(initial_local, (len(state), 1))
        local_wheel[:, axis] += direction * travel_120hz
        local_wheel[:, 2] += travel_120hz
        geom = simulation.m.geom(skid).id
        local_position = simulation.m.geom_pos[geom].copy()
        # The exporter records the vault base, 1.4 m below its MuJoCo origin.
        local_position[2] += 1.4
        local_rotation = Rotation.from_quat(
            simulation.m.geom_quat[geom][[1, 2, 3, 0]]
        ).as_matrix()
        wheel_world = state[:, body, :3] + np.einsum(
            "tij,tj->ti", matrix[:, body], local_wheel
        )
        skid_world = state[:, 2, :3] + np.einsum(
            "tij,j->ti", matrix[:, 2], local_position
        )
        skid_rotation = np.einsum("tij,jk->tik", matrix[:, 2], local_rotation)
        local = np.einsum("tji,tj->ti", skid_rotation, wheel_world - skid_world)
        delta = np.abs(local) - simulation.m.geom_size[geom]
        signed_distance = np.linalg.norm(np.maximum(delta, 0), axis=1)
        signed_distance += np.minimum(np.max(delta, axis=1), 0)
        hit = next(event for event in events if event["a"] == "vault" and event["b"] == name)
        centre = round(hit["t"] * 120)
        window = signed_distance[max(0, centre - 4):centre + 14]
        wheel_radius = float(simulation.m.geom_size[wheel_geom, 0])
        result[name] = round(float(np.maximum(0, wheel_radius - window).max()), 6)
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--tau", type=float, default=.048)
    parser.add_argument("--crush-speed-mps", type=float, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    _sim, world = contact_solver.install_model_patch()
    score, record, simulation = evaluate(
        world, args.library, config, np.zeros(8), args.tau
    )
    if simulation is None:
        raise RuntimeError(record.get("failure", "candidate solve failed"))
    events = simulation.events()
    post_contact = {}
    names = ["gold", "blue", "vault", *[f"police{index}" for index in range(10)]]
    for body, name in ((11, "police8"), (12, "police9")):
        hit = next(event for event in events if event["a"] == "vault" and event["b"] == name)
        first = round(hit["end"] * 240) + 1
        post_contact[name] = {
            other: round(float(simulation.pulses[first:, min(body, index), max(body, index), 0].sum()), 6)
            for index, other in enumerate(names) if index != body
        }
    hits = record["hit_time_s"]
    impulses = record["impulse_ns"]
    summary = np.asarray([
        *hits, *impulses, *np.radians(record["maximum_tilt_deg"]),
        *record["maximum_height_m"], record["tow_police_impulse_ns"],
        0.0, 0.0, record["tow_exit_speed_mps"], 0.0, 0.0,
        record["cross_street_offset_m"],
    ])
    args.output.mkdir(parents=True, exist_ok=True)
    simulation.export(args.output, summary)
    metadata = {
        "objective_for_original_stop_points": score,
        "contact_tau_s": args.tau,
        "candidate": record,
        "sampled_wheel_to_vault_skid_overlap_m": sampled_wheel_skid_overlap(
            simulation, events, args.crush_speed_mps
        ),
        "post_direct_contact_impulse_ns": post_contact,
        "provenance": {
            "library": str(args.library),
            "config": str(args.config),
            "duration_s": 64,
            "substep_hz": 240,
            "output_hz": 120,
            "body_pose_overrides_after_reset": 0,
            "crush_speed_mps": args.crush_speed_mps,
        },
    }
    (args.output / "candidate.json").write_text(json.dumps(metadata, indent=2) + "\n")
    print(json.dumps(metadata, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
