#!/usr/bin/env python3
"""Sweep native MuJoCo contact compliance without changing vehicle poses.

The accepted weak03 solver stays byte-for-byte unchanged.  Each trial modifies
only the named police shell contact parameters after model construction and
then runs the entire 64 second world from rest.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation


ROOT = Path(__file__).resolve().parents[3]
CONTACT = ROOT / "research/2026-12-18-harbor/contact"
DYNAMICS = ROOT / "research/2026-12-18-harbor/dynamics"
for module_path in (CONTACT, DYNAMICS):
    if str(module_path) not in sys.path:
        sys.path.insert(0, str(module_path))

import contact_solver  # type: ignore  # noqa: E402
import pickup_solver  # type: ignore  # noqa: E402


def _tilt_degrees(state: np.ndarray, body: int) -> np.ndarray:
    matrix = Rotation.from_euler("yxz", state[:, body, [5, 4, 3]]).as_matrix()
    return np.degrees(np.arccos(np.clip(matrix[:, 2, 2], -1.0, 1.0)))


def _settle_time(state: np.ndarray, body: int, first: int, threshold: float = 0.05) -> float:
    later = np.flatnonzero(state[first:, body, 10] > threshold)
    frame = first if not len(later) else first + int(later[-1]) + 1
    return round(frame / 120, 4)


def _direct(events: list[dict]) -> list[dict]:
    return [
        event for event in events
        if event["a"] == "vault" and event["b"] in {"police8", "police9"}
    ]


def run_trial(world, library: Path, config: dict, tau: float, damping: float,
              impedance: tuple[float, float, float]) -> tuple[dict, object, np.ndarray]:
    simulation = world.World(library, {"exit": config["exit_assist"]})
    simulation.reset()
    simulation.set_pair(config["interceptors"])
    pickup_solver.add_final_bend_separation(
        simulation, float(config["final_bend_extra_separation_m"])
    )
    changed = []
    for geom in range(simulation.m.ngeom):
        name = simulation.m.geom(geom).name or ""
        if name.startswith(("police8_crush_wheel_", "police9_crush_wheel_")):
            simulation.m.geom_solref[geom] = (tau, damping)
            simulation.m.geom_solimp[geom, :3] = impedance
            changed.append(name)
    started = time.monotonic()
    summary = simulation.advance(64, True)
    elapsed = time.monotonic() - started
    events = simulation.events()
    direct = _direct(events)
    state = simulation.pose
    rows = []
    for body, name in ((11, "police8"), (12, "police9")):
        hit = next((event for event in direct if event["b"] == name), None)
        first = 0 if hit is None else round(hit["t"] * 120)
        tilt = _tilt_degrees(state, body)
        rows.append({
            "name": name,
            "hit_time_s": None if hit is None else hit["t"],
            "contact_duration_ms": None if hit is None else round((hit["end"] - hit["t"] + 1 / 240) * 1000, 3),
            "impulse_ns": None if hit is None else hit["impulse"],
            "peak_step_impulse_ns": None if hit is None else hit["peak_step_impulse"],
            "peak_fraction": None if hit is None else round(hit["peak_step_impulse"] / hit["impulse"], 6),
            "maximum_tilt_deg": round(float(tilt.max()), 3),
            "maximum_height_m": round(float(state[first:, body, 2].max()), 4),
            "settle_time_s": _settle_time(state, body, first),
            "final_xyz_m": np.round(state[-1, body, :3], 4).tolist(),
            "final_speed_mps": round(float(state[-1, body, 10]), 6),
        })
    row = {
        "tau_s": tau,
        "damping_ratio": damping,
        "impedance": list(impedance),
        "modified_geoms": len(changed),
        "elapsed_s": round(elapsed, 3),
        "vehicles": rows,
        "tow_exit_speed_mps": round(float(summary[11]), 4),
        "cable_overlap_s": round(float(summary[9]), 4),
        "tow_police_contact_impulse_ns": round(float(summary[8]), 3),
        "other_police_contact_impulse_ns": round(float(summary[12]), 3),
        "tow_vault_contact_impulse_ns": round(float(summary[13]), 3),
        "cross_street_offset_m": round(float(summary[14]), 4),
    }
    return row, simulation, summary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    _sim, world = contact_solver.install_model_patch()
    trials = [
        (0.008, 1.60, (0.99, 0.999, 0.001)),
        (0.012, 1.60, (0.99, 0.999, 0.001)),
        (0.016, 1.60, (0.99, 0.999, 0.001)),
        (0.020, 1.60, (0.99, 0.999, 0.001)),
        (0.024, 1.60, (0.99, 0.999, 0.001)),
        (0.032, 1.60, (0.99, 0.999, 0.001)),
        (0.048, 1.60, (0.99, 0.999, 0.001)),
    ]
    report = []
    for tau, damping, impedance in trials:
        row, _, _ = run_trial(world, args.library, config, tau, damping, impedance)
        report.append(row)
        print(json.dumps(row, ensure_ascii=False), flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
