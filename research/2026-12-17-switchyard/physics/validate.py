#!/usr/bin/env python3
"""Validate the released Switchyard 13-body solve from exported evidence."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np


HZ = 120
NAMES = ["gold", "blue", "vault"] + [f"police{i}" for i in range(10)]
EXPECTED_SHA256 = {
    "state": "6d303033d513b1d1308f9b28d89bbfd83ff69358ba7fa5176c5320efbfd121c5",
    "events": "6cf236a74faf414c1042132b69677da5fb4a900765c55aeffdee8120ab3afe5f",
    "audit": "606b235e3ad9eb124af61b932a8d4574107a485cbdcbf31a7c191ca6c71727f9",
}


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def rotations(state: np.ndarray) -> np.ndarray:
    """Build Rz(yaw) Rx(pitch) Ry(roll), the exporter convention."""
    yaw, pitch, roll = (state[..., i] for i in (3, 4, 5))
    cy, sy = np.cos(yaw), np.sin(yaw)
    cp, sp = np.cos(pitch), np.sin(pitch)
    cr, sr = np.cos(roll), np.sin(roll)
    out = np.empty(state.shape[:-1] + (3, 3))
    out[..., 0, 0] = cy * cr - sy * sp * sr
    out[..., 0, 1] = -sy * cp
    out[..., 0, 2] = cy * sr + sy * sp * cr
    out[..., 1, 0] = sy * cr + cy * sp * sr
    out[..., 1, 1] = cy * cp
    out[..., 1, 2] = sy * sr - cy * sp * cr
    out[..., 2, 0] = -cp * sr
    out[..., 2, 1] = sp
    out[..., 2, 2] = cp * cr
    return out


def signed_point_box(local: np.ndarray, half: np.ndarray) -> np.ndarray:
    q = np.abs(local) - half
    return np.linalg.norm(np.maximum(q, 0.0), axis=-1) + np.minimum(np.max(q, axis=-1), 0.0)


def rope_police_clearance(state: np.ndarray, rotation: np.ndarray) -> tuple[float, list[list[float]]]:
    results = np.full((2, 10), np.inf)
    for rope, truck in enumerate((0, 1)):
        start = state[:, truck, :3] + np.einsum("tij,j->ti", rotation[:, truck], [0, -2.64, .54])
        side = -1.22 if rope == 0 else 1.22
        end = state[:, 2, :3] + np.einsum("tij,j->ti", rotation[:, 2], [side, 1.53, .55])
        for police in range(3, 13):
            centre = state[:, police, :3] + np.einsum("tij,j->ti", rotation[:, police], [0, 0, .8])
            minimum = math.inf
            for amount in np.linspace(0.0, 1.0, 37):
                point = start * (1.0 - amount) + end * amount - centre
                local = np.einsum("tji,tj->ti", rotation[:, police], point)
                minimum = min(minimum, float(signed_point_box(local, np.array([1., 2.525, .75])).min()))
            results[rope, police - 3] = minimum
    return float(results.min()), np.round(results, 4).tolist()


def planar_penetration(a: np.ndarray, b: np.ndarray,
                       half_a: np.ndarray, half_b: np.ndarray) -> np.ndarray:
    result = np.zeros(len(a))
    for frame, (left, right) in enumerate(zip(a, b)):
        ca, sa = math.cos(float(left[3])), math.sin(float(left[3]))
        cb, sb = math.cos(float(right[3])), math.sin(float(right[3]))
        axes_a = np.array([[ca, -sa], [sa, ca]])
        axes_b = np.array([[cb, -sb], [sb, cb]])
        delta = right[:2] - left[:2]
        depth = math.inf
        for axis in (*axes_a.T, *axes_b.T):
            radius_a = float(np.sum(half_a * np.abs(axes_a.T @ axis)))
            radius_b = float(np.sum(half_b * np.abs(axes_b.T @ axis)))
            overlap = radius_a + radius_b - abs(float(delta @ axis))
            if overlap < 0:
                depth = 0.0
                break
            depth = min(depth, overlap)
        result[frame] = depth
    return result


def segment_distance(points: np.ndarray, start: np.ndarray, end: np.ndarray) -> np.ndarray:
    line = end - start
    amount = np.clip(((points - start) * line).sum(axis=1) / float(line @ line), 0.0, 1.0)
    return np.linalg.norm(points - (start + amount[:, None] * line), axis=1)


def road_offset(points: np.ndarray) -> np.ndarray:
    centreline = np.array([[0., 0.], [0., 300.], [340., 300.], [340., 640.], [700., 640.]])
    return np.min([segment_distance(points, a, b) for a, b in zip(centreline[:-1], centreline[1:])], axis=0)


def validate(state_path: Path, events_path: Path, audit_path: Path) -> dict:
    with np.load(state_path) as archive:
        state = archive["state"]
        tension = archive["tension"]
        distance = archive["rope_distance"]
        collision_min_z = archive["collision_min_z"]
        names = archive["names"].tolist()
        hz = int(archive["hz"])
    events = json.loads(events_path.read_text())
    audit = json.loads(audit_path.read_text())
    artifacts = {"state": sha256(state_path), "events": sha256(events_path), "audit": sha256(audit_path)}
    rotation = rotations(state)
    orthogonality_error = float(np.max(np.abs(rotation @ np.swapaxes(rotation, -1, -2) - np.eye(3))))

    direct = [event for event in events if event["a"] == "vault" and event["b"] in ("police8", "police9")]
    direct.sort(key=lambda event: event["t"])
    hit_names = [event["b"] for event in direct]
    hit_gap = float(direct[1]["t"] - direct[0]["t"]) if len(direct) == 2 else math.inf
    hit_impulses = [float(event["impulse"]) for event in direct]

    up_z = rotation[:, 11:13, 2, 2]
    tilt = np.arccos(np.clip(up_z, -1.0, 1.0))
    tilt_max = np.max(tilt, axis=0)
    roll_travel = np.ptp(np.unwrap(state[:, 11:13, 5], axis=0), axis=0)
    inverted_seconds = np.sum(up_z < 0.0, axis=0) / HZ
    height_max = np.max(state[:, 11:13, 2], axis=0)
    final_speed = state[-1, 11:13, 10]

    rope_clearance, rope_matrix = rope_police_clearance(state, rotation)
    protagonist_steps = np.linalg.norm(np.diff(state[:, :3, :3], axis=0), axis=2)
    all_steps = np.linalg.norm(np.diff(state[:, :, :3], axis=0), axis=2)

    truck_vault = []
    for truck in (0, 1):
        depth = planar_penetration(state[:, truck], state[:, 2], np.array([1.05, 2.60]), np.array([1.55, 1.50]))
        frame = int(np.argmax(depth))
        truck_vault.append({"truck": names[truck], "max_m": round(float(depth[frame]), 5),
                            "time_s": round(frame / HZ, 4)})
    deepest_truck_vault = max(item["max_m"] for item in truck_vault)

    watched = (0, 1, 2, 11, 12)
    road_max = {names[i]: float(road_offset(state[:, i, :2]).max()) for i in watched}
    radius = {"gold": 2.81, "blue": 2.81, "vault": 2.16, "police8": 2.72, "police9": 2.72}
    building_envelope = max(road_max[name] + radius[name] for name in road_max)
    stunt_names = {"police8", "police9"}
    truck_stunt_events = [e for e in events if {e["a"], e["b"]} & {"gold", "blue"}
                          and {e["a"], e["b"]} & stunt_names]
    other_stunt_events = [e for e in events if {e["a"], e["b"]} & stunt_names
                          and ({e["a"], e["b"]} - stunt_names - {"vault"})]

    bends = ((10.0, 18.0), (29.0, 37.0), (49.0, 56.0))
    heading_ranges = []
    for begin, end in bends:
        sample = np.unwrap(state[int(begin * HZ):int(end * HZ) + 1, 2, 3])
        heading_ranges.append(float(np.ptp(sample)))

    contact = audit.get("contact_window", {})
    metrics = {
        "artifact_sha256": artifacts,
        "schema": {"state": list(state.shape), "tension": list(tension.shape), "hz": hz, "names": names},
        "euler_convention": "Rz(yaw) Rx(pitch) Ry(roll)",
        "rotation_orthogonality_max_error": orthogonality_error,
        "bend_heading_range_deg": [round(float(np.degrees(x)), 3) for x in heading_ranges],
        "direct_vault_hits": direct,
        "direct_hit_gap_s": round(hit_gap, 4),
        "rollover": {
            names[11 + i]: {
                "max_tilt_deg": round(float(np.degrees(tilt_max[i])), 3),
                "roll_travel_deg": round(float(np.degrees(roll_travel[i])), 3),
                "inverted_seconds": round(float(inverted_seconds[i]), 4),
                "max_lower_origin_height_m": round(float(height_max[i]), 5),
                "final_speed_mps": round(float(final_speed[i]), 7),
                "final_up_z": round(float(up_z[-1, i]), 6),
            } for i in range(2)
        },
        "rope": {
            "max_length_m": [round(float(x), 5) for x in distance.max(axis=0)],
            "min_sampled_police_obb_clearance_m": round(rope_clearance, 5),
            "per_rope_per_police_clearance_m": rope_matrix,
            "audit_line_overlap_seconds": float(contact.get("line_overlap", math.nan)),
        },
        "intersection": {
            "truck_stunt_events": truck_stunt_events,
            "other_police_stunt_events": other_stunt_events,
            "audit_truck_stunt_impulse_ns": float(contact.get("truck_clips", math.nan)),
            "max_truck_vault_planar_penetration_m": deepest_truck_vault,
            "truck_vault_details": truck_vault,
            "truck_vault_contact_impulse_ns": float(contact.get("truck_vault_impulse", math.nan)),
        },
        "road": {
            "max_centreline_offset_m": {name: round(value, 5) for name, value in road_max.items()},
            "conservative_building_envelope_m": round(building_envelope, 5),
            "street_half_width_m": 14.0,
            "building_front_offset_m": 19.0,
        },
        "continuity": {
            "max_protagonist_step_m_at_120hz": round(float(protagonist_steps.max()), 6),
            "max_any_body_step_m_at_120hz": round(float(all_steps.max()), 6),
        },
        "ground": {
            "vault_collision_box_min_z_m": round(float(collision_min_z[:, 2].min()), 5),
            "police8_collision_box_min_z_m": round(float(collision_min_z[:, 11].min()), 5),
            "police9_collision_box_min_z_m": round(float(collision_min_z[:, 12].min()), 5),
        },
    }
    checks = {
        "locked_artifacts_match": artifacts == EXPECTED_SHA256,
        "schema_and_identity": state.shape == (7681, 13, 11) and tension.shape == (7681, 2)
                               and names == NAMES and hz == HZ,
        "finite": bool(np.isfinite(state).all() and np.isfinite(tension).all()),
        "three_strong_turns": all(value >= math.radians(65) for value in heading_ranges),
        "two_direct_vault_hits": hit_names == ["police8", "police9"]
                                 and hit_gap <= 2.0 and min(hit_impulses, default=0.0) >= 10000.0,
        "two_physical_rollovers": bool(np.all(tilt_max >= math.radians(170))
                                       and np.all(roll_travel >= math.radians(175))
                                       and np.all(height_max >= 1.5)),
        "wrecks_settled": bool(np.all(final_speed <= .05)),
        "rope_does_not_enter_police_boxes": rope_clearance > .10 and contact.get("line_overlap") == 0.0,
        "tow_trucks_do_not_hit_stunt_cars": not truck_stunt_events and contact.get("truck_clips") == 0.0,
        "other_police_do_not_hit_stunt_cars": not other_stunt_events and contact.get("approach_contact") == 0.0,
        "no_body_teleport": float(all_steps.max()) <= .35,
        "route_within_street_and_building_envelope": max(road_max.values()) <= 14.0
                                                      and building_envelope <= 19.0,
        "no_deep_truck_vault_pass_through": deepest_truck_vault <= .20,
        "soft_ground_penetration_bounded": float(collision_min_z[:, 2].min()) >= -.18
                                            and float(collision_min_z[:, 11:13].min()) >= -.02,
    }
    return {"passed": all(checks.values()), "checks": checks, "metrics": metrics,
            "limitations": [
                "Tow trucks and the vault remain in sustained soft contact at three bends; total reported impulse is %.2f N·s." % float(contact.get("truck_vault_impulse", math.nan)),
                "The vault collision box reaches %.3f m below the nominal road plane during a tilted transient." % float(collision_min_z[:, 2].min()),
                "Rope clearance is sampled at 37 points per segment per 120 Hz frame; the native 240 Hz solver independently reports zero overlap time.",
                "Road-bound checks cover both tow trucks, the vault and two stunt police against the route street and 19 m building envelope.",
            ]}


def main() -> int:
    here = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", type=Path, default=here / "state.npz")
    parser.add_argument("--events", type=Path, default=here / "events.json")
    parser.add_argument("--audit", type=Path, default=here / "audit.json")
    parser.add_argument("--output", type=Path, default=here / "validation.json")
    args = parser.parse_args()
    result = validate(args.state, args.events, args.audit)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
