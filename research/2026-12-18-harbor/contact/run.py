#!/usr/bin/env python3
"""Run the native-contact revision from t=0 and preserve coupled interfaces."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
COUPLED = ROOT / "research/2026-12-18-harbor/coupled"
DYNAMICS = ROOT / "research/2026-12-18-harbor/dynamics"
for path in (HERE, COUPLED, DYNAMICS):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))

import contact_solver  # type: ignore  # noqa: E402
import pickup_solver  # type: ignore  # noqa: E402


def panel_audit(model) -> dict:
    panels = []
    for geom in range(model.ngeom):
        name = model.geom(geom).name
        user = model.geom_user[geom]
        if not name or user[3] <= 0:
            continue
        axis = int(user[0])
        direction = float(user[1])
        travel = direction * (float(model.geom_pos[geom, axis]) - float(user[2]))
        panels.append({
            "name": name,
            "travel_m": round(travel, 6),
            "maximum_travel_m": round(float(user[3]), 6),
            "resistance_n": round(float(user[4]), 3),
            "absorbed_work_j": round(max(0.0, travel) * float(user[4]), 3),
        })
    active = [panel for panel in panels if panel["travel_m"] > 1e-6]
    return {
        "active_panel_count": len(active),
        "total_absorbed_work_j": round(sum(panel["absorbed_work_j"] for panel in active), 3),
        "panels": panels,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("library", type=Path)
    parser.add_argument("config", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    _sim, world = contact_solver.install_model_patch()
    config = json.loads(args.config.read_text())
    simulation = world.World(args.library, {"exit": config["exit_assist"]})
    simulation.reset()
    simulation.set_pair(config["interceptors"])
    pickup_solver.add_final_bend_separation(
        simulation, float(config["final_bend_extra_separation_m"])
    )
    summary = simulation.advance(64, True)
    simulation.export(args.output, summary)
    result = {
        "config": str(args.config),
        "library": str(args.library),
        "duration_s": 64,
        "solver_hz": 240,
        "output_hz": 120,
        "summary": summary.tolist(),
        "events": simulation.events(),
        "plasticity": panel_audit(simulation.m),
        "force_revision": {
            "post_damage_virtual_suspension": False,
            "post_damage_air_drag": "0.5*rho*CdA*speed^2, rho=1.225, CdA=0.8",
            "post_damage_yaw_control": False,
            "post_hit_native_wheel_road_contact": True,
            "post_hit_road_contact_proxy_radius_m": 0.20,
            "post_hit_wheel_road_friction": 0.85,
            "struck_wheel_vertical_compression_m": 0.18,
            "road_contact_activation": "after the native vault impact raises damage above 0.18"
        }
    }
    (args.output / "coupled.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
