#!/usr/bin/env python3
"""Validate pickup hitches, cables, overrun and final-bend direct contacts."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation


def rotations(state: np.ndarray) -> np.ndarray:
    angles = state[:, :, [5, 4, 3]].reshape(-1, 3)
    return Rotation.from_euler("yxz", angles).as_matrix().reshape(len(state), 13, 3, 3)


def points(state: np.ndarray, matrix: np.ndarray) -> tuple[np.ndarray, ...]:
    def local(body: int, offset: tuple[float, float, float]) -> np.ndarray:
        return state[:, body, :3] + np.einsum("tij,j->ti", matrix[:, body], offset)

    # The vault state uses its bottom-centre reference.  Its two lug heights are
    # therefore +0.55 m in that exported frame.
    gold_hitch = local(0, (-0.67, -2.88, 0.55))
    blue_hitch = local(1, (0.67, -2.88, 0.55))
    vault_right = local(2, (1.22, 1.53, 0.55))
    vault_left = local(2, (-1.22, 1.53, 0.55))
    return gold_hitch, vault_right, blue_hitch, vault_left


def segment_distance(a0: np.ndarray, a1: np.ndarray, b0: np.ndarray, b1: np.ndarray) -> float:
    """Shortest distance between two finite 3-D segments."""
    u, v, w = a1 - a0, b1 - b0, a0 - b0
    aa, bb, cc = float(u @ u), float(u @ v), float(v @ v)
    dd, ee = float(u @ w), float(v @ w)
    denom = aa * cc - bb * bb
    s_num, s_den = denom, denom
    t_num, t_den = denom, denom
    if denom < 1e-12:
        s_num, s_den = 0.0, 1.0
        t_num, t_den = ee, cc
    else:
        s_num, t_num = bb * ee - cc * dd, aa * ee - bb * dd
        if s_num < 0:
            s_num, t_num, t_den = 0.0, ee, cc
        elif s_num > s_den:
            s_num, t_num, t_den = s_den, ee + bb, cc
    if t_num < 0:
        t_num = 0.0
        if -dd < 0:
            s_num = 0.0
        elif -dd > aa:
            s_num = s_den
        else:
            s_num, s_den = -dd, aa
    elif t_num > t_den:
        t_num = t_den
        if -dd + bb < 0:
            s_num = 0.0
        elif -dd + bb > aa:
            s_num = s_den
        else:
            s_num, s_den = -dd + bb, aa
    s = 0.0 if abs(s_num) < 1e-12 else s_num / s_den
    t = 0.0 if abs(t_num) < 1e-12 else t_num / t_den
    return float(np.linalg.norm(w + s * u - t * v))


def validate(pack_dir: Path, output: Path) -> dict:
    data = np.load(pack_dir / "state.npz", allow_pickle=False)
    state = data["state"].astype(float)
    hz = int(data["hz"])
    names = [str(value) for value in data["names"]]
    events = json.loads((pack_dir / "events.json").read_text())
    matrix = rotations(state)
    gold_hitch, vault_right, blue_hitch, vault_left = points(state, matrix)

    gold_length = np.linalg.norm(gold_hitch - vault_right, axis=1)
    blue_length = np.linalg.norm(blue_hitch - vault_left, axis=1)
    geometric_length = np.column_stack((gold_length, blue_length))
    rope_error = np.abs(geometric_length - data["rope_distance"])
    cable_clearance = np.array(
        [
            segment_distance(gold_hitch[i], vault_right[i], blue_hitch[i], vault_left[i])
            for i in range(len(state))
        ]
    )

    direct = [
        event
        for event in events
        if event["a"] == "vault" and event["b"] in ("police8", "police9")
    ]
    first_by_body: dict[str, dict] = {}
    for event in direct:
        first_by_body.setdefault(event["b"], event)
    first_impact = min((float(event["t"]) for event in direct), default=64.0)

    # Positive longitudinal lag means the vault remains behind the midpoint of
    # the towing pair.  Evaluate before the first final-bend impact, which can
    # legitimately redirect the vault.
    forward = matrix[:, 0, :, 1] + matrix[:, 1, :, 1]
    forward /= np.maximum(np.linalg.norm(forward, axis=1, keepdims=True), 1e-9)
    tow_midpoint = 0.5 * (state[:, 0, :3] + state[:, 1, :3])
    lag = np.einsum("ti,ti->t", tow_midpoint - state[:, 2, :3], forward)
    climax_first = round(46.0 * hz)
    preimpact_last = min(len(state), round(first_impact * hz) + 1)
    overtaking = lag[climax_first:preimpact_last] < 0
    exit_tow = state[-1, :2, :2]

    up = matrix[:, 11:13, :, 2]
    tilt = np.arccos(np.clip(up[:, :, 2], -1.0, 1.0))
    damage = state[:, 11:13, 8]
    final_speed = state[-1, 11:13, 10]
    window_tow_vault = [
        event
        for event in events
        if {event["a"], event["b"]} & {"gold", "blue"}
        and "vault" in (event["a"], event["b"])
        and float(event["end"]) >= 51.0
    ]

    metrics = {
        "schema": {"state": list(state.shape), "hz": hz, "names": names},
        "hitch_mapping": {
            "gold": "local x=-0.67 to vault local x=+1.22",
            "blue": "local x=+0.67 to vault local x=-1.22",
            "maximum_rope_distance_error_m": round(float(rope_error.max()), 6),
            "minimum_cable_to_cable_clearance_m": round(float(cable_clearance.min()), 6),
            "minimum_clearance_time_s": round(float(cable_clearance.argmin() / hz), 4),
        },
        "tow_vault_longitudinal_lag": {
            "minimum_from_46s_to_final_impact_m": round(
                float(lag[climax_first:preimpact_last].min()), 6
            ),
            "minimum_time_s": round(
                float((climax_first + lag[climax_first:preimpact_last].argmin()) / hz), 4
            ),
            "temporary_negative_lag_duration_s": round(float(overtaking.sum() / hz), 4),
        },
        "tow_exit": {
            "gold_xy_m": [round(float(value), 4) for value in exit_tow[0]],
            "blue_xy_m": [round(float(value), 4) for value in exit_tow[1]],
            "separation_m": round(float(np.linalg.norm(exit_tow[0] - exit_tow[1])), 4),
        },
        "first_direct_hit_by_body": first_by_body,
        "maximum_tilt_deg": [round(float(math.degrees(value)), 3) for value in tilt.max(axis=0)],
        "maximum_damage": [round(float(value), 6) for value in damage.max(axis=0)],
        "final_wreck_speed_mps": [round(float(value), 6) for value in final_speed],
        "tow_vault_contacts_at_or_after_51s": window_tow_vault,
    }
    checks = {
        "schema_and_finite": state.shape == (7681, 13, 11)
        and hz == 120
        and names[:3] == ["gold", "blue", "vault"]
        and bool(np.isfinite(state).all()),
        "remapped_hitches_match_rope_cache": float(rope_error.max()) <= 0.01,
        "cables_do_not_cross": float(cable_clearance.min()) >= 0.08,
        "temporary_midpoint_overtake_is_collision_free": not window_tow_vault,
        "tow_exit_stays_inside_road_bounds": bool(np.all((exit_tow[:, 1] >= 630) & (exit_tow[:, 1] <= 650)))
        and float(np.linalg.norm(exit_tow[0] - exit_tow[1])) <= 12.0,
        "two_unique_final_bend_direct_hits": set(first_by_body) == {"police8", "police9"}
        and all(56.0 <= float(event["t"]) <= 59.5 for event in first_by_body.values()),
        "both_police_roll_past_90deg": bool(np.all(tilt.max(axis=0) >= math.pi / 2)),
        "damage_is_persistent": bool(np.all(np.diff(damage, axis=0) >= -1e-7))
        and bool(np.all(damage.max(axis=0) >= 0.99)),
        "no_tow_vault_contact_in_climax": not window_tow_vault,
        # This candidate deliberately uses the unmodified rigid shell.  A
        # downstream mesh cache is not bidirectional structural mechanics.
        "bidirectional_structural_feedback": False,
    }
    action_checks = {key: value for key, value in checks.items() if key != "bidirectional_structural_feedback"}
    result = {
        "passed": all(checks.values()),
        "action_passed": all(action_checks.values()),
        "checks": checks,
        "metrics": metrics,
        "limitations": [
            "The run is a continuous MuJoCo rigid-body solve, not finite-element body-structure simulation.",
            "A tested collision-envelope shrink proxy reduced the second rollover and was rejected rather than presented as structural truth.",
            "The structure cache is downstream render deformation and does not feed forces back into this accepted rigid-body candidate.",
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
