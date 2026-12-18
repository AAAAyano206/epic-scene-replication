#!/usr/bin/env python3
"""Recover accepted landing zones after progressive native-contact crush.

Every candidate is a complete 64 second MuJoCo run from rest.  The search may
change only the two interceptors' physical start position, dispatch time and
commanded speed.  It never changes a body pose after reset.
"""
from __future__ import annotations

import argparse
import json
import math
import sys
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


TARGET_TIME = np.array([56.5333, 58.9042])
TARGET_STOP = np.array([[317.5077, 642.2379], [339.4200, 656.8867]])


def direct_hits(events: list[dict]) -> list[dict] | None:
    hits = []
    for name in ("police8", "police9"):
        match = next((event for event in events if event["a"] == "vault" and event["b"] == name), None)
        if match is None:
            return None
        hits.append(match)
    return hits


def evaluate(world, library: Path, config: dict, vector: np.ndarray,
             tau: float) -> tuple[float, dict, object | None]:
    pair = np.asarray(config["interceptors"], dtype=float).copy()
    pair[:, [0, 1, 3, 4]] += vector.reshape(2, 4)
    simulation = world.World(library, {"exit": config["exit_assist"]})
    simulation.reset()
    simulation.set_pair(pair)
    pickup_solver.add_final_bend_separation(
        simulation, float(config["final_bend_extra_separation_m"])
    )
    for geom in range(simulation.m.ngeom):
        name = simulation.m.geom(geom).name or ""
        if name.startswith(("police8_crush_wheel_", "police9_crush_wheel_")):
            simulation.m.geom_solref[geom] = (tau, 1.6)
    summary = simulation.advance(64, True)
    events = simulation.events()
    hits = direct_hits(events)
    if hits is None:
        return 1e9, {"pair": pair.tolist(), "failure": "missing direct vault impact"}, None
    state = simulation.pose
    stops = state[-1, 11:13, :2]
    speeds = state[-1, 11:13, 10]
    angles = []
    heights = []
    for body, hit in zip((11, 12), hits):
        rotation = Rotation.from_euler("yxz", state[:, body, [5, 4, 3]]).as_matrix()
        angles.append(float(np.degrees(np.arccos(np.clip(rotation[:, 2, 2], -1, 1))).max()))
        first = round(hit["t"] * 120)
        heights.append(float(state[first:, body, 2].max()))
    times = np.array([hit["t"] for hit in hits])
    durations = np.array([(hit["end"] - hit["t"] + 1 / 240) * 1000 for hit in hits])
    stop_error = np.linalg.norm(stops - TARGET_STOP, axis=1)
    objective = float(np.square(stop_error).sum())
    objective += float(np.square((times - TARGET_TIME) * 14).sum())
    objective += float(np.square(np.maximum(0, 175 - np.asarray(angles)) * .45).sum())
    objective += float(np.square(np.maximum(0, 8.0 - durations) * 1.8).sum())
    objective += float(np.square(speeds * 18).sum())
    objective += float(np.square(np.maximum(0, np.asarray(heights) - 2.75) * 12).sum())
    objective += float((summary[14] - 8.5685) ** 2)
    objective += float((summary[11] - 11.3517) ** 2 * 4)
    if summary[8] > 1:
        objective += 1e4 + float(summary[8])
    record = {
        "objective": round(objective, 6),
        "pair": np.round(pair, 7).tolist(),
        "delta": np.round(vector.reshape(2, 4), 7).tolist(),
        "hit_time_s": times.tolist(),
        "contact_duration_ms": np.round(durations, 4).tolist(),
        "impulse_ns": [hit["impulse"] for hit in hits],
        "peak_step_impulse_ns": [hit["peak_step_impulse"] for hit in hits],
        "maximum_tilt_deg": np.round(angles, 4).tolist(),
        "maximum_height_m": np.round(heights, 4).tolist(),
        "final_xy_m": np.round(stops, 4).tolist(),
        "stop_error_m": np.round(stop_error, 4).tolist(),
        "final_speed_mps": np.round(speeds, 6).tolist(),
        "tow_exit_speed_mps": round(float(summary[11]), 5),
        "tow_police_impulse_ns": round(float(summary[8]), 4),
        "cross_street_offset_m": round(float(summary[14]), 4),
    }
    return objective, record, simulation


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--library", type=Path, required=True)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--trials", type=int, default=400)
    parser.add_argument("--tau", type=float, default=.048)
    parser.add_argument("--seed", type=int, default=28319)
    args = parser.parse_args()
    config = json.loads(args.config.read_text())
    _sim, world = contact_solver.install_model_patch()
    rng = np.random.default_rng(args.seed)
    # delta x, delta y, dispatch seconds and commanded m/s for each interceptor
    scale = np.array([8.0, 8.0, .75, 7.0] * 2)
    candidates = [np.zeros(8)]
    candidates.extend(rng.uniform(-1, 1, size=(args.trials - 1, 8)) * scale)
    top: list[tuple[float, dict]] = []
    for index, vector in enumerate(candidates):
        score, record, _ = evaluate(world, args.library, config, vector, args.tau)
        top.append((score, record))
        top.sort(key=lambda row: row[0])
        del top[12:]
        if index % 50 == 0:
            print(index, round(top[0][0], 3), top[0][1].get("stop_error_m"), flush=True)
    # Refine around the best random candidate with progressively smaller jitter.
    centre = np.asarray(top[0][1]["delta"]).reshape(-1)
    for radius in (.25, .10, .04):
        for _ in range(80):
            vector = centre + rng.normal(0, scale * radius)
            score, record, _ = evaluate(world, args.library, config, vector, args.tau)
            top.append((score, record))
            top.sort(key=lambda row: row[0])
            del top[12:]
            centre = np.asarray(top[0][1]["delta"]).reshape(-1)
        print("refine", radius, round(top[0][0], 3), top[0][1].get("stop_error_m"), flush=True)
    score, winner, simulation = evaluate(world, args.library, config, centre, args.tau)
    assert simulation is not None
    artifact = args.output / "candidate"
    simulation.export(artifact, np.array([
        *winner["hit_time_s"], *winner["impulse_ns"],
        *np.radians(winner["maximum_tilt_deg"]), *winner["maximum_height_m"],
        winner["tow_police_impulse_ns"], 0, 0, winner["tow_exit_speed_mps"], 0, 0,
        winner["cross_street_offset_m"],
    ]))
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output / "search.json").write_text(json.dumps({
        "tau_s": args.tau,
        "seed": args.seed,
        "random_trials": args.trials,
        "winner": winner,
        "shortlist": [row for _, row in top],
    }, indent=2) + "\n")
    print(json.dumps(winner, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
