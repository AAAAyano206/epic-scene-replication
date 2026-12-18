#!/usr/bin/env python3
"""Aggregate action, local-coupling and render-structure evidence."""
from __future__ import annotations

import argparse
import json
from pathlib import Path


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--action", type=Path, required=True)
    parser.add_argument("--comparison", type=Path, required=True)
    parser.add_argument("--structure", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()

    action = json.loads(args.action.read_text())
    comparison = json.loads(args.comparison.read_text())
    structure = json.loads(args.structure.read_text())
    active = [
        panel
        for panel in comparison["plasticity"]["panels"]
        if panel["travel_m"] > 1e-6
    ]
    active_names = {panel["name"] for panel in active}
    checks = {
        "rigid_action_gate_preserved": bool(action["action_passed"]),
        "local_coupling_comparison_passed": bool(comparison["passed"]),
        "render_structure_cache_passed": structure["status"] == "pass",
        "only_real_hit_zones_yielded": active_names
        == {"police8_crush_wheel_0", "police9_crush_wheel_2"},
        "no_tow_vault_contact_in_climax": bool(
            action["checks"]["no_tow_vault_contact_in_climax"]
        ),
        "tow_exit_stays_inside_road_bounds": bool(
            action["checks"]["tow_exit_stays_inside_road_bounds"]
        ),
    }
    result = {
        "passed": all(checks.values()),
        "checks": checks,
        "active_local_zones": active,
        "absorbed_work_j": comparison["plasticity"]["total_absorbed_work_j"],
        "limitations": [
            "This passes a local plastic collision-tile experiment, not a production finite-element vehicle model.",
            "Material yield, effective mass and resistance are engineering proxy parameters, not coupon-test calibration.",
            "The native direct contacts strike wheel/suspension probes; door and quarter-panel tiles remain inactive because they receive no native contact.",
        ],
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
