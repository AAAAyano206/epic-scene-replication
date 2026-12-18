#!/usr/bin/env python3
"""Run and export one complete pickup-calibrated Switchyard solve.

This intentionally starts at t=0.  It does not assemble a final collision from
the search checkpoint.  The pair configuration is explicit so the resulting
cache can be reproduced and reviewed even when it fails the action gate.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from pickup_solver import add_final_bend_separation, install_model_patch


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("library", type=Path)
    parser.add_argument("config", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    install_model_patch()
    import world  # type: ignore

    config = json.loads(args.config.read_text())
    pair = config["interceptors"]
    if len(pair) != 2 or any(len(item) != 5 for item in pair):
        raise ValueError("interceptors must contain two [x,y,yaw,dispatch,speed] rows")

    simulation = world.World(args.library, {"exit": config.get("exit_assist", [0, 0, 0, 0])})
    simulation.reset()
    simulation.set_pair(pair)
    add_final_bend_separation(simulation, float(config.get("final_bend_extra_separation_m", 0.0)))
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
    }
    (args.output / "solve.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n"
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
