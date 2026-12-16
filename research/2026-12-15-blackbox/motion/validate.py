#!/usr/bin/env python3
"""Independent consistency checks for the black-box motion design outputs."""

from __future__ import annotations

import csv
import hashlib
import json
import math
import subprocess
from collections import defaultdict
from pathlib import Path


HERE = Path(__file__).resolve().parent
VEHICLES = ("red", "blue", "yellow", "gray", "stripe", "amber")
RADII = {"red": 0.342, "blue": 0.350, "yellow": 0.347,
         "gray": 0.356, "stripe": 0.371, "amber": 0.374}
ROUTE_RADIUS = {
    "launch": 620, "warehouse-upper": 720, "warehouse-lower": 680,
    "freight-yard": 650, "wet-quay": 760, "intercept": 720,
    "rail-approach": 620, "rail-crossing": 900, "tunnel-approach": 720,
    "tunnel": 800, "quay-link": 720, "merge-chase": 850,
    "barrier-runoff": 1000, "tunnel-exit": 850, "bridge": 1050,
    "bridge-runoff": 1000, "dock": 600, "auction": 1000,
}


def fail(condition, message):
    if not condition:
        raise AssertionError(message)


def main():
    with (HERE / "speed.csv").open() as stream:
        speeds = list(csv.DictReader(stream))
    fail(tuple(speeds[0]) == ("t", *VEHICLES), "public header/order changed")
    fail(len(speeds) == 3001, "speed table must contain 3001 samples")
    times = [float(row["t"]) for row in speeds]
    fail(times[0] == 0 and times[-1] == 300, "time endpoints changed")
    fail(max(abs((b-a)-0.1) for a,b in zip(times,times[1:])) < 1e-8,
         "time step is not exactly 0.1 s")
    fail(all(float(row[v]) >= 0 for row in speeds for v in VEHICLES),
         "negative speed")

    by_vehicle = defaultdict(list)
    with (HERE / "state.csv").open() as stream:
        states = list(csv.DictReader(stream))
    fail(len(states) == 18006, "detailed table must have 6 x 3001 rows")
    for row in states:
        by_vehicle[row["vehicle"]].append(row)
    wheel_error = 0.0
    odometer_backstep = 0.0
    max_lateral_accel = (0.0, None)
    for name, rows in by_vehicle.items():
        last_odo = -1e9
        for row in rows:
            speed = float(row["speed_kmh"]) / 3.6
            wheel_error = max(wheel_error,
                              abs(float(row["wheel_rad_s"]) - speed / RADII[name]))
            odo = float(row["odometer_m"])
            odometer_backstep = min(odometer_backstep, odo-last_odo)
            last_odo = odo
            route = row["route"]
            lateral_accel = speed * speed / ROUTE_RADIUS[route]
            if lateral_accel > max_lateral_accel[0]:
                max_lateral_accel = (lateral_accel, (float(row["t"]), name, route))
    # Both source columns are intentionally rounded for a compact CSV.  The
    # bound is below the worst case implied by 0.001 km/h speed precision.
    fail(wheel_error < 1.0e-3, f"wheel angular speed mismatch {wheel_error}")
    fail(odometer_backstep >= -1e-8, "odometer moved backward")
    fail(max_lateral_accel[0] < 3.2, "designed curvature exceeds lateral limit")

    def speed(t, name):
        return float(speeds[round(t*10)][name])
    timeline = {
        "launch_moving_at_66": all(speed(66,name) > 65 for name in VEHICLES),
        "no_slow_pair_at_74": min(speed(74,"red"), speed(74,"stripe")) > 120,
        "rail_blue_continues_at_130": speed(130,"blue") > 145,
        "rail_amber_brakes_at_130": speed(130,"amber") < 35,
        "stripe_impact_entry_201": speed(201,"stripe") > 145,
        "stripe_stopped_210": speed(210,"stripe") == 0,
        "gray_running_246": speed(246,"gray") > 180,
        "gray_stopped_251": speed(251,"gray") == 0,
        "three_heroes_stopped_270": all(speed(270,name) == 0
                                        for name in ("red","blue","yellow")),
    }
    fail(all(timeline.values()), f"timeline assertion failed: {timeline}")

    checks = json.loads((HERE / "checks.json").read_text())
    fail(checks["minimum_estimated_bumper_gap_m"] > 0, "planned body overlap")
    fail(checks["route_out_of_bounds_samples"] == 0, "road boundary exceeded")
    result = {
        "status": "pass", "speed_rows": len(speeds), "state_rows": len(states),
        "wheel_speed_max_error_rad_s": wheel_error,
        "minimum_odometer_step_m": odometer_backstep,
        "max_curve_lateral_accel_mps2": max_lateral_accel[0],
        "max_curve_lateral_accel_context": max_lateral_accel[1],
        "minimum_estimated_bumper_gap_m": checks["minimum_estimated_bumper_gap_m"],
        "timeline": timeline,
    }
    movie = HERE / "bridge-previs.mp4"
    if movie.exists():
        probe = subprocess.run(["ffprobe","-v","error","-show_entries",
                                "format=duration:stream=width,height,r_frame_rate,nb_frames",
                                "-of","json",str(movie)], check=True,
                               text=True, capture_output=True)
        result["previs"] = json.loads(probe.stdout)
        decoded = subprocess.run(["ffmpeg","-v","error","-i",str(movie),
                                  "-f","framemd5","-"], check=True,
                                 text=True, capture_output=True)
        hashes = [line.rsplit(",",1)[-1].strip() for line in decoded.stdout.splitlines()
                  if line and not line.startswith("#")]
        result["previs"]["decoded_frames"] = len(hashes)
        result["previs"]["exact_duplicate_frames"] = len(hashes) - len(set(hashes))
        fail(len(hashes) == 192, "previs decode count changed")
        fail(result["previs"]["exact_duplicate_frames"] == 0,
             "previs contains exact duplicate decoded frames")
        truth = json.loads((HERE / "previs-evidence.json").read_text())["frames_truth"]
        visible = {name: sum(bool(frame["actors"][name]["centre_in_frame"])
                             for frame in truth)
                   for name in ("red","blue","yellow","gray")}
        result["previs"]["centre_visible_frames"] = visible
        fail(all(count > 0 for count in visible.values()),
             "a designed actor never enters the camera frame")
        result["delivery"] = {}
        for filename in ("bridge-previs.mp4", "bridge-previs.blend",
                         "previs-evidence.json", "speed.csv", "state.csv"):
            path = HERE / filename
            result["delivery"][filename] = {
                "bytes": path.stat().st_size,
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            }
    (HERE / "validation.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
