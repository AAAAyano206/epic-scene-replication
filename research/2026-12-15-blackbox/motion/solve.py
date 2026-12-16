#!/usr/bin/env python3
"""Solve a deterministic 300 s six-car motion design.

The public speed table is intentionally simple for editorial and sound.  The
detailed table records the same continuous solution in SI units, including
arc length, longitudinal acceleration, wheel angular velocity, lane offset,
route, and camera design.  It is a design truth, not telemetry extracted from
generated images.
"""

from __future__ import annotations

import csv
import hashlib
import json
import math
import sys
from dataclasses import dataclass
from pathlib import Path


ROOT = Path(__file__).resolve().parent
SCHEDULE = ROOT / "schedule.json"
PUBLIC = ROOT / "speed.csv"
DETAILED = ROOT / "state.csv"
CAMERA = ROOT / "camera.csv"
REPORT = ROOT / "checks.json"

VEHICLES = ("red", "blue", "yellow", "gray", "stripe", "amber")
RADII = {"red": 0.342, "blue": 0.350, "yellow": 0.347,
         "gray": 0.356, "stripe": 0.371, "amber": 0.374}
DT = 0.01
OUTPUT_DT = 0.1
DURATION = 300.0


def smoother(u: float) -> tuple[float, float, float]:
    """Quintic position blend and first two derivatives with respect to u."""
    u = min(1.0, max(0.0, u))
    return (
        10*u**3 - 15*u**4 + 6*u**5,
        30*u**2 - 60*u**3 + 30*u**4,
        60*u - 180*u**2 + 120*u**3,
    )


@dataclass(frozen=True)
class Sample:
    v: float
    a: float
    jerk: float


def speed_at(knots: list[list[float]], t: float) -> Sample:
    for index in range(len(knots) - 1):
        t0, k0 = knots[index]
        t1, k1 = knots[index + 1]
        if t <= t1 + 1e-9:
            span = t1 - t0
            if span <= 0:
                raise ValueError("speed knot times must increase")
            blend, d1, d2 = smoother((t - t0) / span)
            dv = (k1 - k0) / 3.6
            return Sample(k0 / 3.6 + dv * blend, dv * d1 / span,
                          dv * d2 / (span * span))
    return Sample(knots[-1][1] / 3.6, 0.0, 0.0)


def smooth_between(t: float, start: float, end: float, a: float, b: float) -> float:
    if t <= start:
        return a
    if t >= end:
        return b
    return a + (b - a) * smoother((t - start) / (end - start))[0]


def route_and_lane(name: str, t: float) -> tuple[str, float, int]:
    """Return editorial route name, lateral metres, and nominal lane index."""
    if t < 54:
        return "auction", 0.0, 0
    if t < 67:
        lanes = {"red": 0, "yellow": -1, "blue": 1, "gray": 0,
                 "stripe": -1, "amber": 1}
        lane = lanes[name]
        return "launch", lane * 3.65, lane
    if t < 96:
        if name in ("yellow", "stripe"):
            return "warehouse-upper", (-0.5 if name == "yellow" else 0.5) * 3.65, 0
        if name in ("red", "gray"):
            return "warehouse-lower", (-0.5 if name == "red" else 0.5) * 3.65, 0
        return "freight-yard", (-0.5 if name == "blue" else 0.5) * 3.65, 0
    if t < 113:
        if name in ("yellow", "stripe"):
            return "wet-quay", (-0.5 if name == "yellow" else 0.5) * 3.65, 0
        if name in ("red", "gray"):
            return "intercept", (-0.5 if name == "red" else 0.5) * 3.65, 0
        return "rail-approach", (-0.5 if name == "blue" else 0.5) * 3.65, 0
    if t < 135:
        if name in ("blue", "amber"):
            return "rail-crossing", (-0.5 if name == "blue" else 0.5) * 3.65, 0
        if name in ("red", "gray"):
            return "tunnel-approach", (-0.5 if name == "red" else 0.5) * 3.65, 0
        return "quay-link", (-0.5 if name == "yellow" else 0.5) * 3.65, 0
    if t < 180:
        if name in ("red", "gray"):
            # Left red/right gray, tightening to a side-swipe clearance.
            base = -1.70 if name == "red" else 1.70
            close = -0.54 if name == "red" else 0.54
            offset = smooth_between(t, 166, 174, base, close)
            offset = smooth_between(t, 174, 180, offset, base)
            return "tunnel", offset, -1 if name == "red" else 1
        return "quay-link", (-0.5 if name in ("yellow", "blue") else 0.5) * 3.65, 0
    if t < 220:
        if name == "stripe" and t >= 199:
            return "barrier-runoff", 0.0, 0
        if name in ("red", "gray"):
            return "tunnel-exit", (-0.5 if name == "red" else 0.5) * 3.65, 0
        lanes = {"yellow": -1, "blue": 1, "stripe": 0,
                 "red": -1, "gray": 0, "amber": 1}
        lane = lanes[name]
        return "merge-chase", lane * 3.65, lane
    if t < 255:
        if name == "gray" and t >= 246:
            lateral = smooth_between(t, 246, 251, 2.6, 5.8)
            return "bridge-runoff", lateral, 1
        lanes = {"blue": -1, "red": 0, "gray": 0,
                 "yellow": 1, "stripe": -1, "amber": 1}
        lane = lanes[name]
        lateral = lane * 3.70
        if name == "gray" and t >= 238:
            # The antagonist pulls half a lane right before its 246 s loss of
            # control, then traverses onto the shoulder while dissipating speed.
            lateral = smooth_between(t, 238, 246, 0.0, 2.6)
        return "bridge", lateral, lane
    return "dock", {"blue": -1, "red": 0, "yellow": 1,
                    "gray": 0, "stripe": -1, "amber": 1}[name] * 3.65, 0


def route_start(name: str, route: str) -> float:
    """Shot-local longitudinal placement at an editorial geography change.

    Odometer distance never resets.  Scene distance does reset because the
    film cuts between non-contiguous branches of the port road network.
    """
    placements = {
        "launch": {"yellow": 30, "red": 5, "stripe": -18,
                   "blue": 2, "gray": -32, "amber": -38},
        "warehouse-upper": {"yellow": 22, "stripe": -8},
        "warehouse-lower": {"red": 16, "gray": -32},
        "freight-yard": {"blue": 12, "amber": -26},
        "wet-quay": {"yellow": 24, "stripe": -14},
        "intercept": {"red": 12, "gray": -26},
        "rail-approach": {"blue": 12, "amber": -24},
        "rail-crossing": {"blue": 14, "amber": -26},
        "tunnel-approach": {"red": 14, "gray": -18},
        "tunnel": {"red": 16, "gray": -10},
        "quay-link": {"yellow": 25, "blue": -12, "stripe": -22,
                      "amber": -45, "red": 10, "gray": -10},
        "merge-chase": {"yellow": 28, "blue": -18,
                        "stripe": -8, "amber": -50},
        "barrier-runoff": {"stripe": 0},
        "tunnel-exit": {"red": 16, "gray": -14},
        "bridge": {"red": 22, "gray": -35, "blue": -34,
                   "yellow": -38, "stripe": -120, "amber": -160},
        "bridge-runoff": {"gray": 0},
        "dock": {"red": 24, "blue": 2, "yellow": -18,
                 "gray": -100, "stripe": -140, "amber": -170},
    }
    return float(placements.get(route, {}).get(name, 0.0))


def camera_design(t: float) -> tuple[str, str, float, float, float]:
    """One continuous camera rig within each editorial beat."""
    beats = [
        (0,14,"accident-replay","locked-low",35,1.0,0),
        (14,54,"auction","dolly-character",50,1.6,0),
        (54,67,"launch","rear-chase",32,1.1,19),
        (67,96,"warehouse","split-level-crane",28,4.8,24),
        (96,113,"wet-quay","low-side-track",45,0.55,11),
        (113,135,"rail","front-quarter-chase",38,1.15,17),
        (135,166,"tunnel-catch","rear-chase",30,1.0,15),
        (166,180,"tunnel-sideswipe","low-side-track",48,0.45,8),
        (180,199,"merge","long-lens-chase",72,1.3,23),
        (199,210,"barrier-impact","impact-orbit",32,1.8,13),
        (210,220,"escape","rear-chase",34,1.1,19),
        (220,255,"bridge","helicopter-chase",40,8.5,31),
        (255,270,"dock-arrival","braking-dolly",42,1.4,15),
        (270,300,"dock-dialogue","locked-character",58,1.7,0),
    ]
    for start,end,beat,rig,lens,height,lead in beats:
        if t < end or end == 300:
            return beat, rig, lens, height, lead
    raise AssertionError


def solve() -> dict:
    cfg = json.loads(SCHEDULE.read_text())
    knots = cfg["vehicles"]
    if tuple(knots) != VEHICLES:
        raise ValueError(f"vehicle order must be {VEHICLES}")
    steps = round(DURATION / DT)
    output_every = round(OUTPUT_DT / DT)
    distance = {name: 0.0 for name in VEHICLES}
    scene_distance = {name: 0.0 for name in VEHICLES}
    current_route = {name: "auction" for name in VEHICLES}
    previous = {name: speed_at(knots[name], 0).v for name in VEHICLES}
    rows = []
    speed_rows = []
    camera_rows = []
    extrema = {name: {"max_speed_kmh": 0.0, "max_accel_mps2": -1e9,
                      "min_accel_mps2": 1e9, "max_abs_jerk_mps3": 0.0,
                      "distance_m": 0.0} for name in VEHICLES}
    route_gaps = []
    for step in range(steps + 1):
        t = step * DT
        now = {name: speed_at(knots[name], t) for name in VEHICLES}
        if step:
            for name in VEHICLES:
                distance[name] += 0.5 * (previous[name] + now[name].v) * DT
                route, _, _ = route_and_lane(name, t)
                if route != current_route[name]:
                    current_route[name] = route
                    scene_distance[name] = route_start(name, route)
                else:
                    scene_distance[name] += 0.5 * (previous[name] + now[name].v) * DT
                previous[name] = now[name].v
        if step % output_every:
            continue
        public = {"t": f"{t:.1f}"}
        same_route: dict[str, list[tuple[float,str,float]]] = {}
        for name in VEHICLES:
            sample = now[name]
            route, lateral, lane = route_and_lane(name, t)
            rpm = sample.v / (2 * math.pi * RADII[name]) * 60
            public[name] = f"{sample.v * 3.6:.3f}"
            rows.append({
                "t": f"{t:.1f}", "vehicle": name, "route": route, "lane": lane,
                "odometer_m": f"{distance[name]:.4f}",
                "scene_s_m": f"{scene_distance[name]:.4f}",
                "lateral_m": f"{lateral:.4f}",
                "speed_kmh": f"{sample.v*3.6:.3f}", "accel_mps2": f"{sample.a:.5f}",
                "jerk_mps3": f"{sample.jerk:.5f}",
                "wheel_rad_s": f"{sample.v/RADII[name]:.5f}",
                "wheel_rpm": f"{rpm:.3f}", "wheel_radius_m": f"{RADII[name]:.3f}"
            })
            if sample.v > 1.0:
                same_route.setdefault(route, []).append((scene_distance[name], name, lateral))
            ex = extrema[name]
            ex["max_speed_kmh"] = max(ex["max_speed_kmh"], sample.v * 3.6)
            ex["max_accel_mps2"] = max(ex["max_accel_mps2"], sample.a)
            ex["min_accel_mps2"] = min(ex["min_accel_mps2"], sample.a)
            ex["max_abs_jerk_mps3"] = max(ex["max_abs_jerk_mps3"], abs(sample.jerk))
            ex["distance_m"] = distance[name]
        for route, actors in same_route.items():
            for i, (s0, n0, l0) in enumerate(actors):
                for s1, n1, l1 in actors[:i]:
                    # Only call it a longitudinal gap if lateral overlap is plausible.
                    if abs(l0 - l1) < 2.2:
                        route_gaps.append((abs(s0-s1), t, route, n0, n1))
        speed_rows.append(public)
        beat, rig, lens, height, lead = camera_design(t)
        camera_rows.append({"t": f"{t:.1f}", "beat": beat, "rig": rig,
                            "lens_mm": lens, "height_m": height,
                            "lead_distance_m": lead})

    for path, fieldnames, data in (
        (PUBLIC, ("t", *VEHICLES), speed_rows),
        (DETAILED, tuple(rows[0]), rows),
        (CAMERA, tuple(camera_rows[0]), camera_rows),
    ):
        with path.open("w", newline="") as stream:
            writer = csv.DictWriter(stream, fieldnames=fieldnames)
            writer.writeheader()
            writer.writerows(data)

    regular = []
    impact = []
    for row in rows:
        a = abs(float(row["accel_mps2"]))
        t = float(row["t"])
        name = row["vehicle"]
        event = (name == "stripe" and 199 <= t <= 210) or (
                 name == "gray" and 246 <= t <= 251) or (
                 name == "amber" and 126 <= t <= 132) or (
                 name == "blue" and 199 <= t <= 205)
        (impact if event else regular).append(a)
    active_gaps = [item for item in route_gaps if item[1] >= 54]
    min_gap = min(active_gaps, default=(math.inf,))[0]
    checks = {
        "solver": "piecewise quintic C2 speed law; 100 Hz trapezoidal distance integration",
        "duration_s": DURATION, "integration_hz": round(1/DT),
        "public_rows": len(speed_rows), "detailed_rows": len(rows),
        "public_columns": ["t", *VEHICLES], "vehicle_extrema": extrema,
        "max_abs_regular_accel_mps2": max(regular),
        "max_abs_event_accel_mps2": max(impact),
        "minimum_same_route_same_lane_center_gap_m": min_gap,
        "minimum_estimated_bumper_gap_m": min_gap - 5.1,
        "minimum_gap_context": next(({"t":t,"route":r,"vehicles":[a,b]}
                                     for g,t,r,a,b in sorted(active_gaps) if g == min_gap), None),
        "route_out_of_bounds_samples": sum(
            abs(float(row["lateral_m"])) > 6.2 for row in rows),
        "road_plus_shoulder_bound_m": 6.2,
        "notes": [
            "speed.csv is a director/sound design input, not measured image speed",
            "collision and emergency-exit windows are separated from normal tyre-limited acceleration",
            "route-local gaps are not compared across split-level warehouse branches"
        ]
    }
    for path in (PUBLIC, DETAILED, CAMERA):
        checks[path.name + "_sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
    REPORT.write_text(json.dumps(checks, ensure_ascii=False, indent=2) + "\n")
    return checks


if __name__ == "__main__":
    try:
        result = solve()
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except Exception as exc:
        print(f"motion solve failed: {exc}", file=sys.stderr)
        raise
