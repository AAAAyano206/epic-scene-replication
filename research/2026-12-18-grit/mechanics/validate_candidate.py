#!/usr/bin/env python3
"""Validate action continuity and all derived caches for a progressive hit."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pack", type=Path, required=True)
    parser.add_argument("--structure", type=Path, required=True)
    parser.add_argument("--impact", type=Path, required=True)
    parser.add_argument("--mechanics", type=Path, required=True)
    parser.add_argument("--solver", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    with np.load(args.pack / "state.npz", allow_pickle=False) as data:
        state = data["state"].astype(float)
        tension = data["tension"].astype(float)
        names = list(map(str, data["names"]))
        hz = int(data["hz"])
    events = json.loads((args.pack / "events.json").read_text())
    direct = [
        event for event in events
        if event["a"] == "vault" and event["b"] in {"police8", "police9"}
    ]
    direct.sort(key=lambda event: event["b"])
    vehicle = []
    for body, name in ((11, "police8"), (12, "police9")):
        hit = next(event for event in direct if event["b"] == name)
        first = round(hit["t"] * hz)
        matrix = Rotation.from_euler("yxz", state[:, body, [5, 4, 3]]).as_matrix()
        tilt = np.degrees(np.arccos(np.clip(matrix[:, 2, 2], -1, 1)))
        duration = (hit["end"] - hit["t"] + 1 / 240) * 1000
        vehicle.append({
            "name": name,
            "hit_time_s": hit["t"],
            "contact_duration_ms": round(duration, 4),
            "impulse_ns": hit["impulse"],
            "peak_step_impulse_ns": hit["peak_step_impulse"],
            "peak_fraction": round(hit["peak_step_impulse"] / hit["impulse"], 6),
            "maximum_tilt_deg": round(float(tilt[first:].max()), 4),
            "maximum_height_m": round(float(state[first:, body, 2].max()), 4),
            "final_xyz_m": np.round(state[-1, body, :3], 4).tolist(),
            "final_speed_mps": round(float(state[-1, body, 10]), 7),
        })
    with np.load(args.structure, allow_pickle=False) as data:
        structure_finite = all(np.isfinite(data[key]).all() for key in data.files if data[key].dtype.kind == "f")
        structure_displacement = np.linalg.norm(
            data["node_displacement"].astype(np.float64), axis=-1
        ).max(axis=(0, 2))
        glass = data["fracture_frame"]
    with np.load(args.impact / "debris.npz", allow_pickle=False) as data:
        debris_finite = all(np.isfinite(data[key]).all() for key in data.files)
        debris_frames = {key: list(data[key].shape) for key in data.files}
    impact_events = json.loads((args.impact / "events.json").read_text())
    impact_parts = json.loads((args.impact / "parts.json").read_text())
    solver = json.loads(args.solver.read_text())
    kiosk = [event for event in impact_events if event["name"] == "sweep_kiosk"]
    first_kiosk_distances = None
    first_kiosk_nearest = None
    if kiosk:
        first_kiosk_frame = min(round(kiosk[0]["t"] * hz), len(state) - 1)
        first_kiosk_point = np.asarray(kiosk[0]["point"][:2], dtype=float)
        first_kiosk_distances = np.linalg.norm(
            state[first_kiosk_frame, :, :2] - first_kiosk_point, axis=1
        )
        first_kiosk_nearest = names[int(np.argmin(first_kiosk_distances))]
    with np.load(args.mechanics, allow_pickle=False) as data:
        mechanics_schema = str(data["schema"])
        mechanics_frames = int(data["body_state"].shape[0])
        force = data["cable_endpoint_force_world"].astype(float)
        force_residual = np.linalg.norm(force[:, :, 0] + force[:, :, 1], axis=-1).max()
    final = state[-1]
    road = all(300 < final[body, 0] < 360 and 625 < final[body, 1] < 680 for body in (11, 12))
    # Current reverse-angle stage/aftermath.py stop, not the retired east-side
    # blocking coordinate used before the camera was moved west.
    backup_stop = np.array((303.25, 635.59))
    backup_clearance = np.linalg.norm(final[11:13, :2] - backup_stop, axis=1)
    post_contact = solver["post_direct_contact_impulse_ns"]
    sampled_overlap = solver["sampled_wheel_to_vault_skid_overlap_m"]
    sweep_audit = impact_parts["sweep_kiosk"]
    police9_roadside_depth = float(
        sweep_audit["maximum_vehicle_prop_penetration_m"].get("12", 0.0)
    )
    police9_roadside_steps = int(
        sweep_audit["vehicle_prop_contact_steps"].get("12", 0)
    )
    checks = {
        "schema_and_clock": state.shape == (7681, 13, 11) and hz == 120 and len(names) == 13,
        "two_direct_vault_impacts": len(direct) == 2 and {event["b"] for event in direct} == {"police8", "police9"},
        "both_contacts_span_multiple_substeps": all(row["contact_duration_ms"] >= 8.0 for row in vehicle),
        "neither_peak_is_the_entire_impulse": all(row["peak_fraction"] <= .75 for row in vehicle),
        "both_roll_past_90_degrees": all(row["maximum_tilt_deg"] >= 90 for row in vehicle),
        "both_settle_by_64_seconds": all(row["final_speed_mps"] <= .05 for row in vehicle),
        "wrecks_remain_inside_junction_bounds": road,
        "both_cables_remain_loaded": bool(np.all(tension.max(axis=0) > 20_000)),
        "structure_cache_is_finite_and_deforms_both": bool(structure_finite and np.all(structure_displacement[-2:] > .02)),
        "glass_fracture_is_recorded_for_both": bool(np.all(np.any(glass[-2:] >= 0, axis=1))),
        "street_debris_cache_is_finite": bool(debris_finite and debris_frames),
        "sweep_kiosk_is_physically_triggered": bool(kiosk),
        "first_wreck_triggers_sweep_kiosk": bool(
            kiosk
            and first_kiosk_nearest == "police8"
            and first_kiosk_distances[names.index("police8")] <= 3.0
        ),
        "no_sampled_wheel_vault_interpenetration": all(
            value <= .01 for value in sampled_overlap.values()
        ),
        "roadside_contact_penetration_below_4cm": police9_roadside_depth <= .04,
        "no_secondary_contact_with_tow_rig_or_other_police": all(
            value == 0 for row in post_contact.values() for value in row.values()
        ),
        "backup_police_staged_stop_is_clear": bool(np.all(backup_clearance > 6.0)),
        "mechanics_cache_matches_13_seconds": mechanics_schema == "slipway-mechanics-v1" and mechanics_frames == 1561,
        "cable_endpoint_force_is_balanced": float(force_residual) <= .02,
    }
    report = {
        "passed": all(checks.values()),
        "checks": checks,
        "vehicles": vehicle,
        "structure": {
            "maximum_displacement_m": np.round(structure_displacement[-2:], 5).tolist(),
            "glass_fracture_events": [int(np.sum(row >= 0)) for row in glass[-2:]],
        },
        "street": {
            "sweep_kiosk_events": len(kiosk),
            "first_sweep_kiosk_time_s": None if not kiosk else kiosk[0]["t"],
            "first_sweep_kiosk_nearest_body": first_kiosk_nearest,
            "police8_to_first_sweep_kiosk_m": None if not kiosk else round(
                float(first_kiosk_distances[names.index("police8")]), 4
            ),
            "police9_roadside_contact_steps_480hz": police9_roadside_steps,
            "police9_maximum_roadside_penetration_m": police9_roadside_depth,
            "debris_frames": debris_frames,
            "backup_police_stop_xy_m": backup_stop.tolist(),
            "backup_to_wreck_clearance_m": np.round(backup_clearance, 4).tolist(),
        },
        "contact": {
            "sampled_wheel_to_vault_skid_overlap_m": sampled_overlap,
            "post_direct_contact_impulse_ns": post_contact,
        },
        "artifacts": {
            "state_sha256": sha256(args.pack / "state.npz"),
            "events_sha256": sha256(args.pack / "events.json"),
            "structure_sha256": sha256(args.structure),
            "impact_sha256": sha256(args.impact / "debris.npz"),
            "mechanics_sha256": sha256(args.mechanics),
        },
        "limitations": [
            "The progressive crush model is a reduced native-contact proxy, not an homologated vehicle finite-element solve.",
            "Interpenetration is sampled at the 120 Hz render-state clock; native contact impulses are solved at 240 Hz.",
            "The backup police car is a separately staged aftermath curve and is not part of this 13-body MuJoCo world.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
