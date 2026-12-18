#!/usr/bin/env python3
"""Compare the optional sampled cable-contact experiment to the final cache."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def hits(payload: dict) -> dict[str, dict]:
    return {
        event["b"]: event
        for event in payload["events"]
        if event["a"] == "vault" and event["b"] in {"police8", "police9"}
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--experiment", type=Path, required=True)
    parser.add_argument("--action", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    reference = json.loads(args.reference.read_text())
    experiment = json.loads(args.experiment.read_text())
    action = json.loads(args.action.read_text())
    old_hits, new_hits = hits(reference), hits(experiment)
    changes = {}
    for name in ("police8", "police9"):
        changes[name] = {
            "impact_time_delta_s": round(new_hits[name]["t"] - old_hits[name]["t"], 4),
            "impact_impulse_delta_ns": round(new_hits[name]["impulse"] - old_hits[name]["impulse"], 2),
        }
    old_overlap, new_overlap = reference["summary"][9], experiment["summary"][9]
    checks = {
        "action_gate_preserved": bool(action["action_passed"]),
        "two_direct_vault_hits_preserved": set(new_hits) == {"police8", "police9"},
        "both_roll_past_90deg": all(value >= 90 for value in action["metrics"]["maximum_tilt_deg"]),
        "both_settle_by_64s": all(value <= 0.05 for value in action["metrics"]["final_wreck_speed_mps"]),
        "sampled_cable_overlap_duration_reduced": new_overlap < old_overlap,
    }
    result = {
        "experiment_passed": all(checks.values()),
        "selected_for_final": False,
        "checks": checks,
        "changes": changes,
        "sampled_cable_police_overlap": {
            "reference_s": round(old_overlap, 6),
            "experiment_s": round(new_overlap, 6),
            "delta_s": round(new_overlap - old_overlap, 6),
            "reduction_percent": round(100 * (old_overlap - new_overlap) / old_overlap, 3),
        },
        "selection_reason": (
            "The penalty reaction is an uncalibrated sampled massless-cable proxy. "
            "It demonstrates two-way force sensitivity but changes the second impact impulse; "
            "the exact-impact final candidate remains the render handoff."
        ),
        "limitations": [
            "This is synthetic endpoint-distributed contact, not a capsule/catenary finite-element cable.",
            "The stiffness, damping and 45 kN cap have not been calibrated to cable construction or police bodywork.",
            "Overlap sampling uses 19 points along each cable and can miss sub-sample contact geometry.",
        ],
    }
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["experiment_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
