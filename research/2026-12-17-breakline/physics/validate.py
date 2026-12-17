#!/usr/bin/env python3
"""Validate the frozen Breakline rigid-body cache and continuity contract."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np


OUT_HZ = 120
PREFIX_END_FRAME = 46 * OUT_HZ
PREFIX_SHA256 = "fba9f1217d9e90f8b09814dd6941db41e27f0a76393788171f9777eb5ff86df1"
EXPECTED_NAMES = ["gold", "blue", "vault"] + [f"police{i}" for i in range(10)]


def longest_true_run(mask: np.ndarray) -> int:
    padded = np.pad(mask.astype(np.int8), (1, 1))
    edges = np.flatnonzero(np.diff(padded))
    return int(np.max(edges[1::2] - edges[::2], initial=0))


def interval_gap(a0: float, a1: float, b0: float, b1: float) -> float:
    return max(a0 - b1, b0 - a1, 0.0)


def protagonist_clearance(state: np.ndarray, road: dict, geom_name: str) -> float:
    geom = next(item for item in road["static_collision_geometry"] if item["name"] == geom_name)
    gx, gy, _ = geom["center"]
    hx, hy, _ = geom["half_size"]
    minimum = math.inf
    dimensions = ((1.05, 2.60), (1.05, 2.60), (1.55, 1.50))
    for body_index, (half_width, half_length) in enumerate(dimensions):
        body = state[:, body_index]
        relevant = np.abs(body[:, 1] - gy) <= hy + half_length
        for row in body[relevant]:
            yaw = float(row[3])
            x_extent = abs(math.cos(yaw)) * half_width + abs(math.sin(yaw)) * half_length
            minimum = min(minimum, interval_gap(float(row[0] - x_extent),
                                                  float(row[0] + x_extent), gx - hx, gx + hx))
    return float(minimum)


def validate(state_path: Path, events_path: Path, road_path: Path) -> dict:
    with np.load(state_path) as archive:
        state = archive["state"]
        tension = archive["tension"]
        rope_distance = archive["rope_distance"]
        collision_min_z = archive["collision_min_z"]
        names = archive["names"].tolist()
        hz = int(archive["hz"])
    events = json.loads(events_path.read_text())
    road = json.loads(road_path.read_text())

    prefix_hash = hashlib.sha256(state[: PREFIX_END_FRAME + 1].tobytes()).hexdigest()
    impact_by_pair: dict[tuple[str, str], float] = {}
    for event in events:
        pair = tuple(sorted((event["a"], event["b"])))
        impact_by_pair[pair] = impact_by_pair.get(pair, 0.0) + float(event["impulse"])

    metrics = {
        "state_shape": list(state.shape),
        "tension_shape": list(tension.shape),
        "hz": hz,
        "names": names,
        "finite": bool(np.isfinite(state).all() and np.isfinite(tension).all()),
        "prefix_sha256": prefix_hash,
        "rope_distance_max_m": [round(float(x), 5) for x in rope_distance.max(axis=0)],
        "collision_geom_min_z_m": round(float(collision_min_z.min()), 5),
        "collision_geom_final_min_z_m": round(float(collision_min_z[-1].min()), 5),
        "police8_roll_range_deg": round(float(np.degrees(np.ptp(state[:, 11, 5]))), 3),
        "police9_roll_range_deg": round(float(np.degrees(np.ptp(state[:, 12, 5]))), 3),
        "police8_final_roll_deg": round(float(np.degrees(state[-1, 11, 5])), 3),
        "police9_final_roll_deg": round(float(np.degrees(state[-1, 12, 5])), 3),
        "police8_final_speed_mps": round(float(state[-1, 11, 10]), 5),
        "police9_final_speed_mps": round(float(state[-1, 12, 10]), 5),
        "police8_longest_origin_above_2m_s": round(
            longest_true_run(state[:, 11, 2] > 2.0) / OUT_HZ, 4
        ),
        "vault_police8_impulse_ns": round(
            impact_by_pair.get(tuple(sorted(("vault", "police8"))), 0.0), 2
        ),
        "vault_police9_impulse_ns": round(
            impact_by_pair.get(tuple(sorted(("vault", "police9"))), 0.0), 2
        ),
        "trip_p9_ramp_protagonist_clearance_m": round(
            protagonist_clearance(state, road, "trip_p9_ramp"), 4
        ),
        "trip_p8_protagonist_clearance_m": round(
            protagonist_clearance(state, road, "trip_p8"), 4
        ),
    }
    checks = {
        "schema": state.shape == (7681, 13, 11) and tension.shape == (7681, 2),
        "identity_order": names == EXPECTED_NAMES and hz == OUT_HZ,
        "finite": metrics["finite"],
        "frozen_prefix": prefix_hash == PREFIX_SHA256,
        "rope_extension_bounded": float(rope_distance.max()) <= 5.25,
        "contact_penetration_bounded": float(collision_min_z.min()) >= -0.025,
        "settled_without_ground_overlap": float(collision_min_z[-1].min()) >= -0.002,
        "police8_real_rollover": metrics["police8_roll_range_deg"] >= 180.0,
        "police9_real_rollover": metrics["police9_roll_range_deg"] >= 170.0,
        "both_wrecks_settled": max(metrics["police8_final_speed_mps"],
                                    metrics["police9_final_speed_mps"]) <= 0.10,
        "police8_airtime_bounded": metrics["police8_longest_origin_above_2m_s"] <= 1.25,
        "two_vault_contacts": metrics["vault_police8_impulse_ns"] >= 3000.0
                              and metrics["vault_police9_impulse_ns"] >= 50000.0,
        "trip_geometries_clear_protagonists": min(
            metrics["trip_p9_ramp_protagonist_clearance_m"],
            metrics["trip_p8_protagonist_clearance_m"],
        ) >= 0.50,
    }
    return {"passed": all(checks.values()), "checks": checks, "metrics": metrics}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", type=Path, default=Path(__file__).with_name("state.npz"))
    parser.add_argument("--events", type=Path, default=Path(__file__).with_name("events.json"))
    parser.add_argument("--road", type=Path, default=Path(__file__).with_name("road.json"))
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("validation.json"))
    args = parser.parse_args()
    result = validate(args.state, args.events, args.road)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
