#!/usr/bin/env python3
"""Compare a cable/body contact replay against the locked bend10 pack."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def _json(path: Path):
    return json.loads(path.read_text())


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _vehicles(report: dict) -> dict[str, dict]:
    return {vehicle["name"]: vehicle for vehicle in report["vehicles"]}


def _hits(path: Path) -> dict[str, dict]:
    return {
        event["b"]: event for event in _json(path)
        if event.get("a") == "vault" and event.get("b") in {"police8", "police9"}
    }


def compare(reference: Path, candidate: Path, output: Path) -> dict:
    ref_hits = _hits(reference / "physics/events.json")
    new_hits = _hits(candidate / "physics/events.json")
    ref_structure = _vehicles(_json(reference / "structure/validation.json"))
    new_structure = _vehicles(_json(candidate / "structure/validation.json"))
    ref_state = np.load(reference / "physics/state.npz", allow_pickle=False)["state"]
    new_state = np.load(candidate / "physics/state.npz", allow_pickle=False)["state"]
    changes = {}
    for body, name in ((11, "police8"), (12, "police9")):
        changes[name] = {
            "impact_time_delta_s": round(float(new_hits[name]["t"]) - float(ref_hits[name]["t"]), 4),
            "impact_impulse_delta_ns": round(
                float(new_hits[name]["impulse"]) - float(ref_hits[name]["impulse"]), 2
            ),
            "final_position_delta_m": round(
                float(np.linalg.norm(new_state[-1, body, :3] - ref_state[-1, body, :3])), 4
            ),
            "maximum_structure_displacement_delta_m": round(
                float(new_structure[name]["maximum_displacement_m"])
                - float(ref_structure[name]["maximum_displacement_m"]), 5
            ),
            "final_structure_displacement_delta_m": round(
                float(new_structure[name]["final_displacement_m"])
                - float(ref_structure[name]["final_displacement_m"]), 5
            ),
            "yielded_member_delta": int(new_structure[name]["yielded_members"])
            - int(ref_structure[name]["yielded_members"]),
        }
    tow_delta = [
        float(np.linalg.norm(new_state[-1, body, :3] - ref_state[-1, body, :3])) for body in (0, 1)
    ]
    reference_impact = _json(reference / "impact/events.json")
    candidate_impact = _json(candidate / "impact/events.json")
    old_kiosk = next(event for event in reference_impact if event["name"] == "sweep_kiosk")
    new_kiosk = next(event for event in candidate_impact if event["name"] == "sweep_kiosk")
    action = _json(candidate / "physics/action-validation.json")
    checks = {
        "two_vault_hits_are_preserved": set(new_hits) == {"police8", "police9"},
        "action_gate_passed": bool(action["action_passed"]),
        "both_rollovers_remain": bool(action["checks"]["both_police_roll_past_90deg"]),
        "both_wrecks_finish_within_1_2m": all(
            changes[name]["final_position_delta_m"] < 1.2 for name in ("police8", "police9")
        ),
        "both_tow_cars_finish_within_1_2m": max(tow_delta) < 1.2,
        "street_chain_replay_completed": len(candidate_impact) > 0,
        "structure_replay_passed": _json(candidate / "structure/validation.json")["status"] == "pass",
    }
    result = {
        "passed": all(checks.values()),
        "selected_for_picture": all(checks.values()),
        "checks": checks,
        "tow_car_final_position_delta_m": [round(value, 4) for value in tow_delta],
        "changes": changes,
        "street_chain_change": {
            "sweep_kiosk_time_delta_s": round(float(new_kiosk["t"]) - float(old_kiosk["t"]), 5),
            "sweep_kiosk_impulse_delta_ns": round(
                float(new_kiosk["impulse"]) - float(old_kiosk["impulse"]), 3
            ),
        },
        "artifacts": {
            "physics_state_sha256": _sha(candidate / "physics/state.npz"),
            "structure_cache_sha256": _sha(candidate / "structure/structure-cache.npz"),
            "impact_cache_sha256": _sha(candidate / "impact/debris.npz"),
        },
        "decision": (
            "weak03 retains two-way cable/body reaction and the locked action geography. "
            "It is selected over the stronger contact replay, which displaced police9 by more than 16 m."
        ),
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--candidate", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = compare(args.reference, args.candidate, args.output)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["passed"] else 1)
