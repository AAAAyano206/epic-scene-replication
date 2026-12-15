"""Self-tests for the deterministic chase motion."""

from __future__ import annotations

import json
import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import motion  # noqa: E402
import route  # noqa: E402


def _obb(state, spec):
    yaw = state["yaw"]
    f = np.array([math.cos(yaw), math.sin(yaw)])
    l = np.array([-math.sin(yaw), math.cos(yaw)])
    c = np.array([state["x"], state["y"]]) + f * ((spec["front"] - spec["rear"]) * 0.5)
    return c, f, l, (spec["front"] + spec["rear"]) * 0.5, spec["halfwidth"]


def _penetration(a, b):
    ca, fa, la, ha, wa = a
    cb, fb, lb, hb, wb = b
    delta = cb - ca
    depths = []
    for axis in (fa, la, fb, lb):
        distance = abs(float(np.dot(delta, axis)))
        ra = ha * abs(float(np.dot(fa, axis))) + wa * abs(float(np.dot(la, axis)))
        rb = hb * abs(float(np.dot(fb, axis))) + wb * abs(float(np.dot(lb, axis)))
        depths.append(ra + rb - distance)
    return min(depths) if min(depths) >= 0 else 0.0


def _sat_clearance(a, b):
    ca, fa, la, ha, wa = a
    cb, fb, lb, hb, wb = b
    delta = cb - ca
    depths = []
    for axis in (fa, la, fb, lb):
        distance = abs(float(np.dot(delta, axis)))
        ra = ha * abs(float(np.dot(fa, axis))) + wa * abs(float(np.dot(la, axis)))
        rb = hb * abs(float(np.dot(fb, axis))) + wb * abs(float(np.dot(lb, axis)))
        depths.append(ra + rb - distance)
    return max(0.0, -min(depths))


def run_checks():
    required = {"x", "y", "yaw", "s", "d", "speed", "pitch", "roll", "heave", "brake", "wheels"}
    wheel_fields = {"steer", "spin", "slip"}
    max_penetration = 0.0
    max_rail_excess = 0.0
    max_step = 0.0
    contact_clearance = {"red-black": (float("inf"), None), "black-silver": (float("inf"), None)}
    unplanned_clearance = float("inf")
    previous = None
    samples = []

    for t in np.linspace(0.0, 60.0, 7201):
        state = motion.at(float(t))
        assert set(state) == {"red", "black", "silver"}
        for name, car in state.items():
            assert set(car) == required
            assert set(car["wheels"]) == {"FR", "FL", "RR", "RL"}
            assert all(set(w) == wheel_fields for w in car["wheels"].values())
            assert all(math.isfinite(v) for key, v in car.items() if key != "wheels")
            assert -1e-9 <= car["brake"] <= 1.0 + 1e-9
            assert car["speed"] >= -1e-9
            assert abs(car["d"]) <= 5.8
            for wheel in car["wheels"].values():
                assert -1e-9 <= wheel["slip"] <= 1.0 + 1e-9

            # Project the four vehicle corners on the road normal at its axle
            # centre.  Guardrail excess is allowed only by 3 cm numerical pad.
            _, _, road_yaw = route.frame(car["s"], car["d"])
            relative_yaw = car["yaw"] - road_yaw
            spec = motion.VEHICLES[name]
            lateral_extent = (spec["halfwidth"] * abs(math.cos(relative_yaw)) +
                              max(spec["front"], spec["rear"]) * abs(math.sin(relative_yaw)))
            max_rail_excess = max(max_rail_excess, abs(car["d"]) + lateral_extent - 7.0)

        for first, second in (("red", "black"), ("red", "silver"), ("black", "silver")):
            first_obb = _obb(state[first], motion.VEHICLES[first])
            second_obb = _obb(state[second], motion.VEHICLES[second])
            max_penetration = max(max_penetration, _penetration(first_obb, second_obb))
            clearance = _sat_clearance(first_obb, second_obb)
            key = f"{first}-{second}"
            if key in contact_clearance and clearance < contact_clearance[key][0]:
                contact_clearance[key] = (clearance, float(t))
            planned = ((first, second) == ("red", "black") and 52.15 <= t <= 52.35) or (
                (first, second) == ("black", "silver") and 54.10 <= t <= 54.35)
            if not planned:
                unplanned_clearance = min(unplanned_clearance, clearance)
        if previous is not None:
            for name in state:
                step = math.hypot(state[name]["x"] - previous[name]["x"],
                                  state[name]["y"] - previous[name]["y"])
                max_step = max(max_step, step)
        previous = state
        if round(t, 6) in (0.0, 49.0, 52.25, 54.2, 56.0, 60.0):
            samples.append({"t": round(float(t), 3), "state": state})

    s49 = motion.at(49.0)["red"]["s"]
    assert 600.0 <= s49 <= 650.0
    assert motion.at(60.0)["red"]["s"] - motion.at(56.0)["red"]["s"] > 60.0
    assert motion.at(60.0)["silver"]["s"] - motion.at(0.0)["silver"]["s"] > 500.0
    assert motion.at(60.0)["black"]["speed"] < 0.05
    assert motion.at(51.0)["red"]["brake"] > 0.8
    assert max(abs(motion.at(t)["red"]["yaw"] - route.frame(
        motion.at(t)["red"]["s"], motion.at(t)["red"]["d"])[2]) for t in np.linspace(50.5, 52.5, 81)) > math.radians(12)
    assert max_penetration <= 0.003
    assert max_rail_excess <= 0.03
    assert max_step < 0.25

    # Wheel rotation is cumulative and braking creates measurable slip.  The
    # inner front wheel must steer farther than the outer on the left bend.
    for name in ("red", "black", "silver"):
        for wheel in ("FR", "FL", "RR", "RL"):
            spin = [motion.at(t)[name]["wheels"][wheel]["spin"] for t in np.linspace(0, 60, 601)]
            assert min(np.diff(spin)) >= -1e-7
    bend = motion.at(49.5)["red"]["wheels"]
    assert bend["FL"]["steer"] > bend["FR"]["steer"] > 0
    assert motion.at(51.0)["red"]["wheels"]["RR"]["slip"] > 0.6

    event_ids = [event["id"] for event in motion.events]
    assert event_ids == ["near-pass-1", "near-pass-2", "hard-brake", "red-black-impact",
                         "black-silver-impact", "red-escape"]
    assert all(48.0 <= event["t0"] <= 56.0 for event in motion.events[2:5])
    assert motion.events[3]["damage"] == "visible-plastic-deformation"
    assert motion.events[4]["damage"] == "visible-plastic-deformation"
    assert motion.events[3]["relative_speed"] > 4.0
    assert motion.events[4]["relative_speed"] > 2.0
    assert contact_clearance["red-black"][0] < 0.005
    assert contact_clearance["black-silver"][0] < 0.005
    assert unplanned_clearance > 0.01

    # A second read of the exact same time must be bit-for-bit stable.
    assert motion.at(52.25) == motion.at(52.25)
    return {
        "schema": 1,
        "clock_hz": motion.FPS,
        "duration_seconds": motion.DURATION,
        "sample_count": len(motion.TIMES),
        "red_s_at_49": s49,
        "red_escape_distance_56_60": motion.at(60.0)["red"]["s"] - motion.at(56.0)["red"]["s"],
        "silver_total_distance": motion.at(60.0)["silver"]["s"] - motion.at(0.0)["silver"]["s"],
        "black_final_speed": motion.at(60.0)["black"]["speed"],
        "max_obb_penetration_m": max_penetration,
        "max_guardrail_excess_m": max(0.0, max_rail_excess),
        "max_position_step_at_120hz_m": max_step,
        "closest_red_black": {"clearance_m": contact_clearance["red-black"][0],
                              "time": contact_clearance["red-black"][1]},
        "closest_black_silver": {"clearance_m": contact_clearance["black-silver"][0],
                                 "time": contact_clearance["black-silver"][1]},
        "minimum_unplanned_clearance_m": unplanned_clearance,
        "red_peak_brake": max(motion.at(t)["red"]["brake"] for t in np.linspace(49, 53, 481)),
        "red_peak_rear_slip": max(motion.at(t)["red"]["wheels"]["RR"]["slip"] for t in np.linspace(49, 54, 601)),
        "events": list(motion.events),
        "limitations": [
            "轨迹是导演关键帧加确定性运动学，不是整车多体有限元求解。",
            "碰撞使用定向包围盒接触约束和冲量标定响应，不预测真实车型的褶皱拓扑。",
            "轮胎滑移为接地点速度差和车身侧偏的工程近似，未求解胎压与温度。",
            "护栏只做不越界与停车判据，几何变形交给渲染资产。",
        ],
        "samples": samples,
    }


if __name__ == "__main__":
    print(json.dumps(run_checks(), ensure_ascii=False, indent=2))
