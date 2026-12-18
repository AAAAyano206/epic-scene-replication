#!/usr/bin/env python3
"""Validate post-impact contact dynamics and emit render-facing key frames.

This check deliberately separates action continuity from model fidelity.  A
candidate can preserve both native impacts and rollovers while still carrying
an explicit tyre/contact-proxy limitation; the latter is reported rather than
hidden behind the pass flag.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation


HZ = 120
POLICE = ((11, "police8", 0), (12, "police9", 2))
WHEELS = ((-0.80, -1.46), (0.80, -1.46), (-0.80, 1.46), (0.80, 1.46))


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def rotations(state: np.ndarray) -> np.ndarray:
    angles = state[:, :, [5, 4, 3]].reshape(-1, 3)
    return Rotation.from_euler("yxz", angles).as_matrix().reshape(len(state), 13, 3, 3)


def visual_tyre_bottom(
    state: np.ndarray,
    matrix: np.ndarray,
    body: int,
    impacted_wheel: int,
    compressed_after_hit: bool,
) -> np.ndarray:
    """Approximate the four visible 0.34 m tyre bottoms against road z=0.

    The accepted contact experiment moves only the actually struck wheel
    centre upward by 0.18 m after its native damage event.  Lateral plastic
    travel does not materially change this vertical diagnostic, so it remains
    intentionally excluded from this conservative check.
    """
    values = []
    damaged = state[:, body, 8] > 0.18
    for wheel, (x, y) in enumerate(WHEELS):
        z = np.full(len(state), 0.34)
        if compressed_after_hit and wheel == impacted_wheel:
            z[damaged] += 0.18
        local = np.column_stack((np.full(len(state), x), np.full(len(state), y), z))
        centre = state[:, body, :3] + np.einsum("tij,tj->ti", matrix[:, body], local)
        values.append(centre[:, 2] - 0.34)
    return np.column_stack(values)


def sustained_below(speed: np.ndarray, first_frame: int, threshold: float) -> int:
    later_high = np.flatnonzero(speed[first_frame:] > threshold)
    return first_frame if not len(later_high) else first_frame + int(later_high[-1]) + 1


def first_after(values: np.ndarray, first_frame: int, predicate) -> int:
    matches = np.flatnonzero(predicate(values[first_frame:]))
    return first_frame if not len(matches) else first_frame + int(matches[0])


def frame_record(label: str, frame: int, **extra: object) -> dict[str, object]:
    return {
        "label": label,
        "absolute_frame_120hz": int(frame),
        "segment_frame_from_51s_120hz": int(frame - 51 * HZ),
        "time_s": round(frame / HZ, 4),
        **extra,
    }


def motion_metrics(pack: Path, compressed_after_hit: bool) -> tuple[dict, dict]:
    with np.load(pack / "state.npz", allow_pickle=False) as data:
        state = data["state"].astype(float)
        hz = int(data["hz"])
        names = list(map(str, data["names"]))
    events = json.loads((pack / "events.json").read_text())
    matrix = rotations(state)
    direct = {
        event["b"]: event
        for event in events
        if event["a"] == "vault" and event["b"] in {"police8", "police9"}
    }
    vehicles: dict[str, dict] = {}
    sequence: dict[str, list[dict]] = {}
    for body, name, impacted_wheel in POLICE:
        hit = direct.get(name)
        hit_frame = round(float(hit["t"]) * hz) if hit else 0
        tyre = visual_tyre_bottom(state, matrix, body, impacted_wheel, compressed_after_hit)
        up = matrix[:, body, :, 2]
        tilt = np.degrees(np.arccos(np.clip(up[:, 2], -1.0, 1.0)))
        apex = hit_frame + int(np.argmax(state[hit_frame:, body, 2]))
        tyre_clearance = tyre.min(axis=1)
        airborne_peak = hit_frame + int(np.argmax(tyre_clearance[hit_frame:]))
        landing = first_after(tyre_clearance, airborne_peak, lambda value: value <= 0.02)
        roll_90 = first_after(tilt, hit_frame, lambda value: value >= 90.0)
        settle_05 = sustained_below(state[:, body, 10], hit_frame, 0.05)
        minimum_index = np.unravel_index(np.argmin(tyre[hit_frame:]), tyre[hit_frame:].shape)
        minimum_frame = hit_frame + int(minimum_index[0])
        vehicles[name] = {
            "hit_time_s": None if not hit else float(hit["t"]),
            "hit_impulse_ns": None if not hit else float(hit["impulse"]),
            "maximum_body_height_m": round(float(state[apex, body, 2]), 6),
            "maximum_body_height_time_s": round(apex / hz, 4),
            "maximum_tilt_deg": round(float(tilt.max()), 4),
            "first_90deg_time_s": round(roll_90 / hz, 4),
            "visual_tyre_minimum_z_m": round(float(tyre[minimum_frame, minimum_index[1]]), 6),
            "visual_tyre_minimum_time_s": round(minimum_frame / hz, 4),
            "visual_tyre_minimum_wheel": int(minimum_index[1]),
            "landing_time_s": round(landing / hz, 4),
            "speed_at_57_8_or_60_0_mps": round(
                float(state[round((57.8 if name == "police8" else 60.0) * hz), body, 10]), 6
            ),
            "settle_below_0_05_mps_time_s": round(settle_05 / hz, 4),
            "final_speed_mps": round(float(state[-1, body, 10]), 8),
            "final_xyz_m": [round(float(value), 4) for value in state[-1, body, :3]],
        }
        sequence[name] = [
            frame_record("native_vault_impact", hit_frame),
            frame_record("body_apex", apex),
            frame_record("visual_tyre_road_return", landing),
            frame_record("first_90deg_roll", roll_90),
            frame_record("worst_visual_tyre_depth", minimum_frame),
            frame_record("sustained_below_0.05_mps", settle_05),
        ]
    return {
        "schema": {"state": list(state.shape), "hz": hz, "names": names},
        "vehicles": vehicles,
    }, sequence


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--action", type=Path, required=True)
    parser.add_argument("--structure", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--frames", type=Path, required=True)
    args = parser.parse_args()

    reference, _ = motion_metrics(args.reference, compressed_after_hit=False)
    candidate, sequence = motion_metrics(args.candidate, compressed_after_hit=True)
    source = json.loads(args.source.read_text())
    action = json.loads(args.action.read_text())
    structure = json.loads(args.structure.read_text())
    old = reference["vehicles"]
    new = candidate["vehicles"]
    exact_hits = all(
        math.isclose(old[name]["hit_time_s"], new[name]["hit_time_s"], abs_tol=1e-4)
        and math.isclose(old[name]["hit_impulse_ns"], new[name]["hit_impulse_ns"], abs_tol=0.01)
        for _, name, _ in POLICE
    )
    old_worst = min(old[name]["visual_tyre_minimum_z_m"] for _, name, _ in POLICE)
    new_worst = min(new[name]["visual_tyre_minimum_z_m"] for _, name, _ in POLICE)
    force = source["force_revision"]
    checks = {
        "action_gate_preserved": bool(action["action_passed"]),
        "two_native_impacts_are_exactly_preserved": exact_hits,
        "both_police_roll_past_90deg": all(new[name]["maximum_tilt_deg"] >= 90 for _, name, _ in POLICE),
        "both_police_settle_below_0_05_mps_by_64s": all(
            new[name]["settle_below_0_05_mps_time_s"] <= 64 for _, name, _ in POLICE
        ),
        "post_hit_virtual_drive_and_yaw_control_removed":
            force["post_damage_virtual_suspension"] is False
            and force["post_damage_yaw_control"] is False,
        "post_hit_drag_is_quadratic_aerodynamic_only":
            force["post_damage_air_drag"] == "0.5*rho*CdA*speed^2, rho=1.225, CdA=0.8",
        "worst_visual_tyre_depth_improves": new_worst > old_worst,
        "visual_tyre_depth_stays_above_minus_0_16m_proxy_gate": new_worst >= -0.16,
        "render_structure_cache_passed": structure["status"] == "pass",
        "no_tow_vault_contact_in_climax": bool(action["checks"]["no_tow_vault_contact_in_climax"]),
    }
    result = {
        "passed": all(checks.values()),
        "checks": checks,
        "reference": reference,
        "candidate": candidate,
        "differences": {
            "police8_speed_at_57_8s_delta_mps": round(
                new["police8"]["speed_at_57_8_or_60_0_mps"]
                - old["police8"]["speed_at_57_8_or_60_0_mps"], 6
            ),
            "police8_maximum_tilt_delta_deg": round(
                new["police8"]["maximum_tilt_deg"] - old["police8"]["maximum_tilt_deg"], 4
            ),
            "police8_visual_tyre_minimum_delta_m": round(
                new["police8"]["visual_tyre_minimum_z_m"]
                - old["police8"]["visual_tyre_minimum_z_m"], 6
            ),
            "police9_speed_at_60s_delta_mps": round(
                new["police9"]["speed_at_57_8_or_60_0_mps"]
                - old["police9"]["speed_at_57_8_or_60_0_mps"], 6
            ),
            "police9_visual_tyre_minimum_delta_m": round(
                new["police9"]["visual_tyre_minimum_z_m"]
                - old["police9"]["visual_tyre_minimum_z_m"], 6
            ),
            "fleet_worst_visual_tyre_minimum_delta_m": round(new_worst - old_worst, 6),
        },
        "artifacts": {
            "state_sha256": sha256(args.candidate / "state.npz"),
            "events_sha256": sha256(args.candidate / "events.json"),
            "source_sha256": sha256(args.source),
        },
        "limitations": [
            "The 0.20 m road-contact spheres are a stability proxy, not a sprung wheel, hub, control-arm and tyre model.",
            "The visual 0.34 m tyre diagnostic still reaches below road z=0; the -0.16 m gate prevents the earlier deep failure but does not prove production contact fidelity.",
            "Police9 visual tyre depth regresses relative to the frozen candidate even though the fleet worst case improves.",
            "Cable-to-police contact remains absent from the solver; the existing cable-clearance action gate checks cable crossing, not collision feedback.",
            "The structural cache is downstream render deformation and is not a finite-element force feedback solve.",
        ],
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    args.frames.write_text(json.dumps({"hz": HZ, "sequence": sequence}, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
