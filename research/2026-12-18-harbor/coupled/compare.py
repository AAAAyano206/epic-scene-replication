#!/usr/bin/env python3
"""Compare the coupled-shell experiment against the frozen rigid candidate."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation


def first_hits(events: list[dict]) -> dict[str, dict]:
    result: dict[str, dict] = {}
    for event in events:
        if event["a"] == "vault" and event["b"] in ("police8", "police9"):
            result.setdefault(event["b"], event)
    return result


def metrics(directory: Path) -> dict:
    data = np.load(directory / "state.npz", allow_pickle=False)
    state = data["state"].astype(float)
    events = json.loads((directory / "events.json").read_text())
    matrix = Rotation.from_euler(
        "yxz", state[:, :, [5, 4, 3]].reshape(-1, 3)
    ).as_matrix().reshape(len(state), 13, 3, 3)
    tilt = np.arccos(np.clip(matrix[:, 11:13, 2, 2], -1.0, 1.0))
    return {
        "state": state,
        "events": events,
        "hits": first_hits(events),
        "maximum_tilt_deg": np.degrees(tilt.max(axis=0)),
        "final_speed_mps": state[-1, 11:13, 10],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("reference", type=Path)
    parser.add_argument("coupled", type=Path)
    parser.add_argument("plasticity", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    reference = metrics(args.reference)
    coupled = metrics(args.coupled)
    plasticity = json.loads(args.plasticity.read_text())["plasticity"]
    start = 56 * 120
    delta = coupled["state"][start:, 11:13, :3] - reference["state"][start:, 11:13, :3]
    position_norm = np.linalg.norm(delta, axis=2)
    hit_comparison = {}
    for body in ("police8", "police9"):
        ref = reference["hits"].get(body)
        test = coupled["hits"].get(body)
        hit_comparison[body] = {
            "reference": ref,
            "coupled": test,
            "time_delta_s": None if not ref or not test else round(float(test["t"] - ref["t"]), 4),
            "impulse_delta_ns": None
            if not ref or not test
            else round(float(test["impulse"] - ref["impulse"]), 2),
        }

    checks = {
        "two_direct_hits_preserved": set(coupled["hits"]) == {"police8", "police9"},
        "both_roll_past_90deg": bool(np.all(coupled["maximum_tilt_deg"] >= 90.0)),
        "both_settle_by_64s": bool(np.all(coupled["final_speed_mps"] <= 0.05)),
        "at_least_one_local_panel_yields": plasticity["active_panel_count"] > 0,
        "plastic_work_is_finite_positive": math.isfinite(plasticity["total_absorbed_work_j"])
        and plasticity["total_absorbed_work_j"] > 0,
    }
    result = {
        "passed": all(checks.values()),
        "checks": checks,
        "hit_comparison": hit_comparison,
        "motion_difference_after_56s": {
            "rms_position_delta_m": [
                round(float(value), 5)
                for value in np.sqrt(np.mean(position_norm * position_norm, axis=0))
            ],
            "maximum_position_delta_m": [
                round(float(value), 5) for value in position_norm.max(axis=0)
            ],
            "reference_maximum_tilt_deg": [
                round(float(value), 3) for value in reference["maximum_tilt_deg"]
            ],
            "coupled_maximum_tilt_deg": [
                round(float(value), 3) for value in coupled["maximum_tilt_deg"]
            ],
            "reference_final_speed_mps": [
                round(float(value), 6) for value in reference["final_speed_mps"]
            ],
            "coupled_final_speed_mps": [
                round(float(value), 6) for value in coupled["final_speed_mps"]
            ],
        },
        "plasticity": plasticity,
        "limitations": [
            "The panels are rigid collision tiles with local plastic travel, not a finite-element shell.",
            "Absorbed work is an impulse-energy proxy and requires material calibration before production use.",
            "The experiment is accepted only if it preserves the two native direct contacts and rollovers.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
