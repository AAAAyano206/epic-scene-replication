"""Deterministic independent traffic reactions for the harbour pile-up.

The model integrates longitudinal acceleration with delayed perception and an
IDM-style gap term.  A small, bounded lateral controller gives only selected
drivers a useful escape route.  Positions are expressed in the existing street
coordinates and sampled at 96 Hz so the Blender adapter can interpolate them.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import sys
from dataclasses import dataclass, asdict
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills/harbor-impact"))
from sequence import sample

BASE = ROOT / "research/2026-12-14-harbor-aftershock"
LOG = BASE / "logs"
RATE = 96
DT = 1 / RATE
DURATION = 7.7


@dataclass(frozen=True)
class Driver:
    name: str
    lane: float
    y0: float
    speed: float
    desired: float
    reaction: float
    brake: float
    steer: float
    color: str


def drivers() -> list[Driver]:
    rng = np.random.default_rng(88531)
    items: list[Driver] = []
    # Approach traffic follows the accident direction.  Higher indices start
    # progressively farther behind and therefore see the shock wave later.
    for lane in range(2):
        for index in range(8):
            name = f"Approach.{lane}.{index}"
            stop_time = 4.14 + index * 0.21 + 0.18 * lane
            items.append(
                Driver(
                    name=name,
                    lane=1.79 + lane * 3.60 + rng.uniform(-0.11, 0.11),
                    y0=(
                        15.9 - 6.98 * index - 2.35 * lane - 2.68 * stop_time * stop_time
                    ),
                    speed=15.5 + 0.35 * index + 0.3 * lane + rng.uniform(-0.35, 0.35),
                    desired=18.0 + 0.4 * index + rng.uniform(-0.3, 0.4),
                    reaction=0.30
                    + 0.08 * index
                    + 0.05 * lane
                    + rng.uniform(-0.035, 0.035),
                    brake=8.4 + rng.uniform(-0.35, 0.45),
                    steer=rng.uniform(0.55, 1.0),
                    color="approach",
                )
            )
    # Two oncoming lanes.  These cars do not share the obstacle, but brake and
    # yield after observing debris entering the road.
    source_rng = random.Random(30)
    queue_y = {}
    for ordinal in range(30):
        lane, index = divmod(ordinal, 15)
        source_rng.choice(range(9))
        source_rng.uniform(-0.15, 0.15)
        offset = 6.72 * index + lane * 3 + source_rng.uniform(-0.45, 0.45)
        velocity = 9.1 + lane * 0.64
        if index < 4 and lane == 0:
            queue_y[ordinal] = -33 - 11 * (3 - index) - velocity * 2.5
        else:
            queue_y[ordinal] = 74 + offset - (4 - lane * 4) * 6.72
    for lane in range(2):
        for index in range(15):
            ordinal = index + 15 * lane
            items.append(
                Driver(
                    name=f"Queue.{ordinal:02d}",
                    lane=-5.46 if lane == 0 else -1.76,
                    y0=queue_y[ordinal],
                    speed=7.5 + 0.3 * lane + rng.uniform(-0.35, 0.35),
                    desired=8.7 + rng.uniform(-0.25, 0.35),
                    reaction=0.58 + 0.075 * index + rng.uniform(-0.07, 0.07),
                    brake=5.2 + rng.uniform(-0.4, 0.5),
                    steer=rng.uniform(0.35, 0.65),
                    color="queue",
                )
            )
    return items


def smoothstep(value: float) -> float:
    value = min(1.0, max(0.0, value))
    return value * value * (3 - 2 * value)


def moving_obstacles(time: np.ndarray) -> dict[int, np.ndarray]:
    """Rear-most occupied point of the frozen main accident in each lane."""

    lanes = [1.79, 5.39]
    sizes = {
        "black": (1.00, 2.45),
        "silver": (0.95, 2.325),
        "bus": (1.25, 5.25),
        "amber": (0.965, 2.35),
    }
    tracks = {lane: np.full(len(time), 1e5, dtype="f8") for lane in range(2)}
    for step, at in enumerate(time):
        for car, (half_width, half_length) in sizes.items():
            pose = sample(car, float(at))
            yaw = 2 * math.atan2(float(pose[6]), float(pose[3]))
            span_x = abs(math.cos(yaw)) * half_width + abs(math.sin(yaw)) * half_length
            span_y = abs(math.sin(yaw)) * half_width + abs(math.cos(yaw)) * half_length
            for lane, x in enumerate(lanes):
                if abs(float(pose[0]) - x) <= span_x + 1.18:
                    limit = float(pose[1]) - span_y - 2.45 - 1.00
                    tracks[lane][step] = min(tracks[lane][step], limit)
    return tracks


def integrate(with_accident: bool = True) -> dict:
    specs = drivers()
    count = round(DURATION * RATE) + 1
    time = np.arange(count) / RATE
    obstacles = moving_obstacles(time)
    state: dict[str, np.ndarray] = {}
    events: list[dict] = []
    safety_projections = 0
    # The first major crash begins at physical 0.394 s.  Traffic receives the
    # signal independently.  Each lane has its own virtual obstacle.
    crash = 0.39375
    for spec in specs:
        direction = 1 if spec.color == "approach" else -1
        x = np.full(count, spec.lane, dtype="f8")
        y = np.empty(count, dtype="f8")
        v = np.empty(count, dtype="f8")
        yaw = np.zeros(count, dtype="f8")
        y[0], v[0] = spec.y0, spec.speed
        reacted = False
        lane_index = 0 if spec.lane < 3.5 else 1
        for step in range(1, count):
            t = time[step - 1]
            trigger = crash + spec.reaction
            active = with_accident and t >= trigger
            # Free-road term with a delayed obstacle term. Approach traffic
            # stops short of y=8.5. Oncoming traffic slows beside y=32.
            acceleration = 1.8 * (1 - (v[step - 1] / spec.desired) ** 4)
            if active:
                if not reacted:
                    events.append(
                        {"vehicle": spec.name, "time": round(t, 4), "kind": "brake"}
                    )
                    reacted = True
                obstacle = (
                    float(obstacles[lane_index][step - 1])
                    if spec.color == "approach"
                    else 50.0
                )
                gap = direction * (obstacle - y[step - 1]) - 2.6
                desired_gap = 2.8 + 1.05 * v[step - 1]
                if gap > 0:
                    acceleration -= 2.6 * (desired_gap / max(0.8, gap)) ** 2
                    acceleration = min(
                        acceleration,
                        -(v[step - 1] ** 2) / (2 * max(0.8, gap)),
                    )
                else:
                    acceleration = -spec.brake
                if spec.color == "queue":
                    # Oncoming drivers lift independently when debris crosses
                    # the centre line even while the obstacle is still distant.
                    acceleration -= 3.4 * math.exp(-(t - trigger) / 1.45)
                acceleration = max(-spec.brake, acceleration)
                # Three clearly different evasive choices. Cars with no open
                # lane remain straight, while two leaders make a short swerve.
                local = spec.name.rsplit(".", 1)[-1]
                index = int(local)
                if spec.color == "approach" and index in (0, 2, 5):
                    phase = smoothstep((t - trigger) / 0.55) * (
                        1 - smoothstep((t - trigger - 0.9) / 0.8)
                    )
                    # Escape away from the adjacent live lane. This preserves
                    # independent amplitudes without sending two cars head-on.
                    sign = -1 if int(spec.name.split(".")[1]) == 0 else 1
                    shift = sign * spec.steer * phase
                    x[step] = spec.lane + shift
                else:
                    x[step] = spec.lane
            else:
                x[step] = spec.lane
            v[step] = max(0.0, v[step - 1] + acceleration * DT)
            y[step] = y[step - 1] + direction * 0.5 * (v[step - 1] + v[step]) * DT
        state[spec.name] = np.stack([x, y, v, yaw], axis=1)

    # Reintegrate followers with continuous car-following acceleration. Their
    # individual accident reaction remains in the free-speed trace, while the
    # leader gap is observed continuously. No position projection is used.
    by_name = {item.name: item for item in specs}
    lanes = [[f"Approach.{lane}.{i}" for i in range(8)] for lane in range(2)] + [
        [f"Queue.{i + 15 * lane:02d}" for i in range(15)] for lane in range(2)
    ]
    for names in lanes:
        direction = 1 if names[0].startswith("Approach") else -1
        for front, rear in zip(names, names[1:]):
            leader = state[front]
            follower = state[rear]
            free = follower.copy()
            spec = by_name[rear]
            for step in range(1, count):
                gap = max(
                    0.35,
                    direction * (leader[step - 1, 1] - follower[step - 1, 1]) - 4.9,
                )
                closing = follower[step - 1, 2] - leader[step - 1, 2]
                desired_gap = 2.2 + 1.05 * follower[step - 1, 2]
                desired_gap += (
                    follower[step - 1, 2] * closing / (2 * math.sqrt(1.8 * spec.brake))
                )
                free_acceleration = (free[step, 2] - free[step - 1, 2]) / DT
                acceleration = min(
                    free_acceleration,
                    1.8 * (1 - (max(1.0, desired_gap) / gap) ** 2),
                )
                acceleration = max(-spec.brake, acceleration)
                follower[step, 2] = max(0.0, follower[step - 1, 2] + acceleration * DT)
                follower[step, 1] = (
                    follower[step - 1, 1]
                    + direction * 0.5 * (follower[step - 1, 2] + follower[step, 2]) * DT
                )

    # Use the final path for orientation. atan2(0,-0) would turn a
    # stationary oncoming car through a half-turn. Blend out steering at rest.
    for key, rows in state.items():
        if key.startswith("Queue."):
            rows[:, 3] = 0.0
        else:
            dx = np.gradient(rows[:, 0]) * RATE
            rows[:, 3] = -np.arctan2(dx, np.maximum(0.91, rows[:, 2]))
        assert np.max(np.abs(rows[:, 3])) < 0.42, key

    # Same-direction rear-clearance audit. The coarse body envelope is 4.9 m.
    min_gap = 1e9
    min_pair = None
    collisions = []
    for names in lanes:
        direction = 1 if names[0].startswith("Approach") else -1
        for step in range(count):
            for front, rear in zip(names, names[1:]):
                gap = direction * (state[front][step, 1] - state[rear][step, 1]) - 4.9
                if gap < min_gap:
                    min_gap, min_pair = float(gap), [front, rear, step]
                if gap < -0.001:
                    collisions.append([step, front, rear, float(gap)])
    return {
        "engine": "independent delayed IDM-style integration",
        "rate": RATE,
        "duration": DURATION,
        "with_accident": with_accident,
        "drivers": [asdict(item) for item in specs],
        "events": events,
        "minimum_approach_gap_m": round(min_gap, 4),
        "minimum_pair": min_pair,
        "collisions": collisions,
        "safety_projection_samples": safety_projections,
        "obstacle_limits": {
            str(lane): values.round(6).tolist() for lane, values in obstacles.items()
        },
        "time": time.tolist(),
        "state": {name: values.round(6).tolist() for name, values in state.items()},
    }


def summarize(result: dict, counterfactual: dict) -> dict:
    stopped = []
    reductions = []
    lateral = []
    for name, rows in result["state"].items():
        values = np.asarray(rows)
        free = np.asarray(counterfactual["state"][name])
        if values[-1, 2] < 0.3:
            stopped.append(name)
        reductions.append(float(np.max(free[:, 2] - values[:, 2])))
        lateral.append(float(np.ptp(values[:, 0])))
    return {
        "vehicles": len(result["state"]),
        "independent_reaction_times": len(
            {event["time"] for event in result["events"]}
        ),
        "reaction_time_range_s": [
            min(e["time"] for e in result["events"]),
            max(e["time"] for e in result["events"]),
        ],
        "stopped": len(stopped),
        "stopped_names": stopped,
        "meaningful_braking": int(sum(delta > 2.0 for delta in reductions)),
        "evasive_lane_shifts": int(sum(shift > 0.3 for shift in lateral)),
        "maximum_lateral_shift_m": round(max(lateral), 3),
        "minimum_approach_gap_m": result["minimum_approach_gap_m"],
        "collision_count": len(result["collisions"]),
        "counterfactual_events": len(counterfactual["events"]),
        "safety_projection_samples": result["safety_projection_samples"],
        "counterfactual_max_speed_difference_mps": round(
            max(
                abs(
                    np.asarray(result["state"][name])[:, 2]
                    - np.asarray(counterfactual["state"][name])[:, 2]
                ).max()
                for name in result["state"]
            ),
            3,
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=LOG / "traffic-motion.json")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    result = integrate(True)
    counterfactual = integrate(False)
    summary = summarize(result, counterfactual)
    assert not result["collisions"]
    assert summary["independent_reaction_times"] >= 24
    assert summary["meaningful_braking"] >= 20
    assert summary["evasive_lane_shifts"] >= 4
    args.output.write_text(json.dumps(result, ensure_ascii=False))
    (args.output.parent / "traffic-counterfactual.json").write_text(
        json.dumps(counterfactual, ensure_ascii=False)
    )
    (args.output.parent / "traffic-summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n"
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
