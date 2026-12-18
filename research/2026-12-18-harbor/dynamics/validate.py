#!/usr/bin/env python3
"""Validate the remapped 13-second finale without relying on render judgement."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np


HZ = 120
START_S = 46.0


def angle_delta(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    return np.arctan2(np.sin(a - b), np.cos(a - b))


def validate(pack_dir: Path, output: Path) -> dict:
    data = np.load(pack_dir / "state.npz", allow_pickle=False)
    state = data["state"]
    events = json.loads((pack_dir / "events.json").read_text())
    names = [str(value) for value in data["names"]]
    expected_frames = round(13 * HZ) + 1

    direct = [event for event in events if event["a"] == "vault" and event["b"] in ("police8", "police9")]
    direct.sort(key=lambda event: event["t"])
    direct_gap = float(direct[1]["t"] - direct[0]["t"]) if len(direct) == 2 else math.inf

    # Before the right turn, forward is approximately +Y.  Driver-left is -X.
    preturn = state[0]
    blue_left_margin = float(preturn[1, 0] - preturn[0, 0])
    # After the right turn, forward is approximately +X.  The outside line is +Y.
    after_turn = state[round(10 * HZ)]
    blue_outside_margin = float(after_turn[1, 1] - after_turn[0, 1])
    split_distance = np.linalg.norm(state[:, 0, :2] - state[:, 1, :2], axis=1)

    vault_delay = np.abs(angle_delta(state[:, 2, 3], 0.5 * (state[:, 0, 3] + state[:, 1, 3])))
    damage = state[:, 11:13, 8]
    damage_onset = []
    for column in range(2):
        indices = np.flatnonzero(damage[:, column] > 0)
        damage_onset.append(float(indices[0] / HZ) if len(indices) else math.inf)
    roll = np.unwrap(state[:, 11:13, 5], axis=0)
    roll_travel = np.ptp(roll, axis=0)
    final_wreck_speed = state[-1, 11:13, 10]
    max_step = float(np.linalg.norm(np.diff(state[:, :, :3], axis=0), axis=2).max())

    metrics = {
        "schema": {"state": list(state.shape), "hz": int(data["hz"]), "names": names},
        "identity": {
            "blue_driver_left_margin_m_before_turn": round(blue_left_margin, 5),
            "blue_outside_margin_m_after_turn": round(blue_outside_margin, 5),
        },
        "split": {
            "start_distance_m": round(float(split_distance[0]), 5),
            "maximum_distance_m": round(float(split_distance.max()), 5),
            "maximum_time_s": round(float(split_distance.argmax() / HZ), 4),
        },
        "inertial_swing": {
            "maximum_vault_to_mean_truck_heading_deg": round(float(np.degrees(vault_delay.max())), 3),
            "maximum_time_s": round(float(vault_delay.argmax() / HZ), 4),
        },
        "direct_hits": direct,
        "direct_hit_gap_s": round(direct_gap, 4),
        "wrecks": {
            "damage_onset_s": [round(value, 4) for value in damage_onset],
            "maximum_damage": [round(float(value), 5) for value in damage.max(axis=0)],
            "roll_travel_deg": [round(float(np.degrees(value)), 3) for value in roll_travel],
            "final_speed_mps": [round(float(value), 6) for value in final_wreck_speed],
        },
        "continuity": {"maximum_body_step_m_at_120hz": round(max_step, 6)},
    }
    checks = {
        "schema_and_finite": state.shape == (expected_frames, 13, 11)
        and names[:3] == ["gold", "blue", "vault"] and int(data["hz"]) == HZ
        and bool(np.isfinite(state).all()),
        "blue_is_driver_left_before_turn": blue_left_margin < -5.0,
        "blue_is_outside_after_right_turn": blue_outside_margin > 5.0,
        "tow_vehicles_visibly_diverge": float(split_distance.max()) >= 10.0,
        "vault_has_inertial_heading_lag": float(vault_delay.max()) >= math.radians(35),
        "two_direct_vault_hits": [event["b"] for event in direct] == ["police8", "police9"]
        and direct_gap < 1.0 and min((event["impulse"] for event in direct), default=0) >= 10000,
        "persistent_damage_starts_after_hits": len(direct) == 2
        and all(onset >= direct[index]["t"] for index, onset in enumerate(damage_onset))
        and bool(np.all(np.diff(damage, axis=0) >= -1e-7))
        and bool(np.all(damage[-1] >= 0.99)),
        "two_distinct_rollover_outcomes": bool(np.all(roll_travel >= math.radians(175)))
        and abs(float(roll_travel[0] - roll_travel[1])) >= math.radians(150),
        "wrecks_settle_inside_window": bool(np.all(final_wreck_speed <= 0.05)),
        "no_teleport": max_step <= 0.35,
    }
    result = {
        "passed": all(checks.values()),
        "checks": checks,
        "metrics": metrics,
        "limitations": [
            "The validation proves continuous rigid-body motion and persistent damage state, not real-vehicle finite-element accuracy.",
            "Rendered deformation remains downstream of the rigid collision solve and is not fed back into the collision surface.",
            "The identity exchange is valid for the current equal-parameter tow vehicles; licensed production vehicle proxies require a fresh solve.",
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("pack", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = validate(args.pack, args.output)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
