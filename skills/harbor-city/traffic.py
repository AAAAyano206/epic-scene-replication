"""Deterministic traffic choreography for the harbor-city experiment.

Coordinates are metres.  ``+Y`` is the forward direction of the two east-side
lanes, ``+X`` points toward the bus bay, and rotations are radians about ``+Z``.
The module has no Blender dependency so choreography can be verified before a
rendering process is started.
"""

from __future__ import annotations

import hashlib
import math
from typing import Iterable

FPS = 24
DURATION = 6.0
DIMENSIONS = {
    "sport": (4.70, 1.93),
    "suv": (4.90, 2.00),
    "sedan": (4.65, 1.90),
    "bus": (10.50, 2.50),
}

_COLORS = (
    "2f596e",
    "cabf9b",
    "7e8b80",
    "ce9b37",
    "42664d",
    "e3dfd1",
    "8d3d35",
    "60718b",
    "2d3438",
    "a7b0b6",
    "725c47",
    "315f80",
)
_KINDS = ("sedan", "sedan", "suv", "sport", "sedan", "suv")
_HERO_BACKGROUND_COLORS = {
    # Freeze the two cars nearest the black SUV for visual continuity in the
    # 20-car hero shot.  Their cool, quiet colors cannot be mistaken for red.
    "f-left--01": "6d7f7c",
    "f-left-+01": "69737d",
}


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _smoothstep(value: float) -> float:
    value = _clamp(value, 0.0, 1.0)
    return value * value * (3.0 - 2.0 * value)


def _pulse(t: float, start: float, end: float) -> float:
    """Integral of a unit acceleration active on ``[start, end]``."""
    return 0.5 * (max(t - start, 0.0) ** 2 - max(t - end, 0.0) ** 2)


def _gate(t: float, start: float, end: float) -> float:
    """Unit acceleration contribution to velocity."""
    return max(t - start, 0.0) - max(t - end, 0.0)


def _profile(
    t: float,
    speed: float,
    events: Iterable[tuple[float, float, float]],
) -> tuple[float, float, float]:
    travel = speed * t
    velocity = speed
    acceleration = 0.0
    for start, end, amount in events:
        travel += amount * _pulse(t, start, end)
        velocity += amount * _gate(t, start, end)
        if start <= t < end:
            acceleration += amount
    return travel, max(velocity, 0.0), acceleration


def _main_profiles(t: float, delay: float) -> dict[str, dict[str, float | bool]]:
    # Delaying the bus also delays the visible response.  Black remains an
    # independent lane-change opportunity and is intentionally unaffected.
    bus_travel, bus_speed, _ = _profile(t, 10.2, ())
    red_events = (
        (1.15 + delay, 2.55 + delay, -4.2),
        (3.20 + delay, 5.20 + delay, 1.8),
    )
    silver_events = (
        (1.62 + delay, 3.12 + delay, -4.0),
        (3.72 + delay, 5.72 + delay, 1.5),
    )
    red_travel, red_speed, red_accel = _profile(t, 17.0, red_events)
    silver_travel, silver_speed, silver_accel = _profile(t, 17.2, silver_events)
    black_travel, black_speed, _ = _profile(t, 19.5, ())

    # A 1.8 s lane change limits peak lateral speed to 3.0 m/s and peak
    # heading to about 16.4 degrees at the bus's 10.2 m/s forward speed.
    merge_start = 0.60 + delay
    merge_duration = 1.80
    merge_u = _clamp((t - merge_start) / merge_duration, 0.0, 1.0)
    merge = _smoothstep(merge_u)
    lateral_speed = 0.0
    if merge_start < t < merge_start + merge_duration:
        lateral_speed = (5.4 - 9.0) * 6.0 * merge_u * (1.0 - merge_u) / merge_duration
    bus_yaw = math.atan2(-lateral_speed, bus_speed)
    return {
        "red": {
            "x": 5.4,
            "y": -22.0 + red_travel,
            "travel": red_travel,
            "speed": red_speed,
            "brake": red_accel < -0.1,
            "yaw": 0.0,
        },
        "black": {
            "x": 1.8,
            "y": -31.0 + black_travel,
            "travel": black_travel,
            "speed": black_speed,
            "brake": False,
            "yaw": 0.0,
        },
        "silver": {
            "x": 5.4,
            "y": -38.0 + silver_travel,
            "travel": silver_travel,
            "speed": silver_speed,
            "brake": silver_accel < -0.1,
            "yaw": 0.0,
        },
        "bus": {
            "x": 9.0 + (5.4 - 9.0) * merge,
            "y": 18.0 + bus_travel,
            "travel": bus_travel,
            "speed": bus_speed,
            "brake": False,
            "yaw": bus_yaw,
        },
    }


def _actor(
    actor_id: str,
    kind: str,
    color: str,
    x: float,
    y: float,
    yaw: float,
    speed: float,
    brake: bool,
    travel: float,
) -> dict[str, object]:
    return {
        "id": actor_id,
        "kind": kind,
        "color": color,
        "x": float(x),
        "y": float(y),
        "z": 0.0,
        "yaw": float(yaw),
        "speed": float(speed),
        "brake": bool(brake),
        "travel": float(travel),
    }


def _stable_unit(seed: int, name: str) -> float:
    digest = hashlib.blake2b(f"{seed}:{name}".encode(), digest_size=8).digest()
    return int.from_bytes(digest, "little") / float(2**64)


def _background_candidates(seed: int) -> list[dict[str, object]]:
    """Create stable traffic slots, ordered to populate all approaches early."""
    groups: list[list[dict[str, object]]] = [[], [], [], [], [], [], [], []]

    # Left forward lane.  All cars share the leader's mean velocity but have a
    # very small deterministic velocity offset, so they do not form a rigid grid.
    # Keep every vehicle on the modeled -130..160 m road for all six seconds.
    for k in range(-10, 7):
        if k == 0:
            continue
        groups[0].append({"id": f"f-left-{k:+03d}", "stream": "left", "slot": k})

    # The forward right lane has a deliberately empty action pocket between the
    # silver car and bus.  Traffic ahead follows the bus, traffic behind carries
    # the braking wave without entering the action pocket.
    for k in range(1, 6):
        groups[1].append(
            {"id": f"f-right-front-{k:02d}", "stream": "right-front", "slot": k}
        )
    for k in range(1, 10):
        groups[2].append(
            {"id": f"f-right-rear-{k:02d}", "stream": "right-rear", "slot": k}
        )

    # Two oncoming lanes use unequal phases and velocities to avoid a tiled look.
    for lane_index, x in enumerate((-1.8, -5.4)):
        for k in range(19):
            groups[3 + lane_index].append(
                {
                    "id": f"oncoming-{lane_index}-{k:02d}",
                    "stream": "oncoming",
                    "slot": k,
                    "lane": lane_index,
                    "x": x,
                }
            )

    # Cross-street vehicles remain outside the main carriageway during this six
    # second shot.  They are moving departures rather than parked decoration.
    for intersection_index, y_center in enumerate((-36.0, 52.0)):
        group = groups[5 + intersection_index]
        for side in (-1, 1):
            for k in range(10):
                group.append(
                    {
                        "id": f"cross-{intersection_index}-{side:+d}-{k:02d}",
                        "stream": "cross",
                        "slot": k,
                        "side": side,
                        "intersection": intersection_index,
                        "y_center": y_center,
                    }
                )

    # A second, offset cross-street stream supplies the 100+ stress case.
    for intersection in range(2):
        for side in (-1, 1):
            for k in range(10):
                groups[7].append(
                    {
                        "id": f"cross-far-{intersection}-{side:+d}-{k:02d}",
                        "stream": "cross-far",
                        "slot": k,
                        "side": side,
                        "intersection": intersection,
                    }
                )

    groups[0].sort(key=lambda item: (abs(int(item["slot"])), int(item["slot"])))
    groups[1].sort(key=lambda item: int(item["slot"]))
    groups[2].sort(key=lambda item: int(item["slot"]))
    for lane_index in (0, 1):
        spacing = 11.05 if lane_index == 0 else 11.25
        groups[3 + lane_index].sort(
            key=lambda item: abs(151.0 - spacing * int(item["slot"]) - lane_index * 4.7)
        )
    groups[5].sort(key=lambda item: int(item["slot"]))
    groups[6].sort(key=lambda item: int(item["slot"]))
    groups[7].sort(key=lambda item: int(item["slot"]))

    # Round robin keeps the 20-car scene varied rather than filling one stream.
    result: list[dict[str, object]] = []
    index = 0
    while any(index < len(group) for group in groups):
        for group in groups:
            if index < len(group):
                result.append(group[index])
        index += 1
    return result


def _background_actor(
    spec: dict[str, object], t: float, delay: float, seed: int
) -> dict[str, object]:
    actor_id = str(spec["id"])
    phase = _stable_unit(seed, actor_id)
    kind = _KINDS[int(phase * len(_KINDS)) % len(_KINDS)]
    color = _HERO_BACKGROUND_COLORS.get(
        actor_id,
        _COLORS[int(_stable_unit(seed + 17, actor_id) * len(_COLORS)) % len(_COLORS)],
    )
    stream = str(spec["stream"])
    slot = int(spec["slot"])

    if stream == "left":
        base_y = -31.0 + 11.15 * slot
        velocity_offset = (phase - 0.5) * 0.10
        travel = (19.5 + velocity_offset) * t
        return _actor(
            actor_id,
            kind,
            color,
            1.8,
            base_y + travel,
            0.0,
            19.5 + velocity_offset,
            False,
            travel,
        )

    if stream == "right-front":
        base_y = 18.0 + 13.0 * slot
        velocity_offset = (phase - 0.5) * 0.08
        travel = (10.2 + velocity_offset) * t
        return _actor(
            actor_id,
            kind,
            color,
            5.4,
            base_y + travel,
            0.0,
            10.2 + velocity_offset,
            False,
            travel,
        )

    if stream == "right-rear":
        main = _main_profiles(t, delay)["silver"]
        # A sub-decimetre ease gives each follower a distinct trajectory while
        # preserving ample clearance throughout the short scene.
        ease = 0.08 * math.sin(math.pi * t / DURATION + phase * math.pi)
        travel = float(main["travel"]) + ease - 0.08 * math.sin(phase * math.pi)
        speed = float(main["speed"]) + 0.08 * math.pi / DURATION * math.cos(
            math.pi * t / DURATION + phase * math.pi
        )
        return _actor(
            actor_id,
            kind,
            color,
            5.4,
            -38.0 - 11.8 * slot + travel,
            0.0,
            speed,
            bool(main["brake"]),
            travel,
        )

    if stream == "oncoming":
        lane = int(spec["lane"])
        spacing = 11.05 if lane == 0 else 11.25
        base_y = 151.0 - spacing * slot - lane * 4.7
        speed = 13.3 + lane * 0.8 + (phase - 0.5) * 0.10
        travel = -speed * t
        return _actor(
            actor_id,
            kind,
            color,
            float(spec["x"]),
            base_y + travel,
            math.pi,
            speed,
            False,
            travel,
        )

    if stream == "cross":
        side = int(spec["side"])
        intersection = int(spec["intersection"])
        y_center = float(spec["y_center"])
        lane_y = y_center + side * 1.8
        # Vehicles move away from the intersection, maintaining a clear box.
        base_x = side * (16.0 + 5.70 * slot + intersection * 0.12)
        speed = 1.50 + (phase - 0.5) * 0.02
        travel = side * speed * t
        # Blender's positive Z rotation turns local +Y toward world -X.
        yaw = math.pi / 2 if side < 0 else -math.pi / 2
        return _actor(
            actor_id, kind, color, base_x + travel, lane_y, yaw, speed, False, travel
        )

    # Far cross traffic uses the other lane on each cross street.
    side = int(spec["side"])
    intersection = int(spec["intersection"])
    lane_y = (-36.0, 52.0)[intersection] - side * 1.8
    base_x = side * (16.25 + 5.70 * slot)
    speed = 1.42 + (phase - 0.5) * 0.02
    travel = side * speed * t
    yaw = math.pi / 2 if side < 0 else -math.pi / 2
    return _actor(
        actor_id, kind, color, base_x + travel, lane_y, yaw, speed, False, travel
    )


def scene(
    t: float, count: int = 20, delay: float = 0.0, seed: int = 137
) -> list[dict[str, object]]:
    """Return an ordered, deterministic snapshot of the traffic scene.

    The first four entries always have IDs ``red``, ``black``, ``silver`` and
    ``bus``.  ``delay`` shifts the bus merge and the two dependent braking
    responses.  Counts from 4 through 150 are supported by the frozen layout.
    """
    if not math.isfinite(t) or not 0.0 <= t <= DURATION:
        raise ValueError(f"t must be finite and in [0, {DURATION}]")
    if not isinstance(count, int) or not 4 <= count <= 150:
        raise ValueError("count must be an integer in [4, 150]")
    if not math.isfinite(delay) or not 0.0 <= delay <= 1.0:
        raise ValueError("delay must be finite and in [0, 1]")
    if not isinstance(seed, int):
        raise TypeError("seed must be an integer")

    profiles = _main_profiles(t, delay)
    result = [
        _actor("red", "sport", "b71924", **profiles["red"]),
        _actor("black", "suv", "11171c", **profiles["black"]),
        _actor("silver", "sedan", "aeb8c0", **profiles["silver"]),
        _actor("bus", "bus", "1e8a8a", **profiles["bus"]),
    ]
    for spec in _background_candidates(seed)[: count - 4]:
        result.append(_background_actor(spec, t, delay, seed))
    return result


def crash(t: float, seed: int = 137) -> dict[str, object]:
    """Return a separate, physically motivated rollover vignette.

    Impact occurs at 1.20 seconds.  The vehicle translates and yaws after a
    front-corner strike.  Its centre follows a short ballistic arc and settles
    into a damped roll.  Debris pieces use independent ballistic trajectories.
    This data does not alter :func:`scene`.
    """
    if not math.isfinite(t) or not 0.0 <= t <= DURATION:
        raise ValueError(f"t must be finite and in [0, {DURATION}]")
    if not isinstance(seed, int):
        raise TypeError("seed must be an integer")

    impact = 1.20
    pre_speed = 18.0
    if t < impact:
        vehicle = {
            "x": 1.8,
            "y": -22.0 + pre_speed * t,
            "z": 0.0,
            "yaw": 0.0,
            "pitch": 0.0,
            "roll": 0.0,
            "speed": pre_speed,
            "deformation": 0.0,
        }
        active = False
    else:
        tau = t - impact
        horizontal_speed = pre_speed * math.exp(-0.62 * tau)
        y_after = pre_speed * (1.0 - math.exp(-0.62 * tau)) / 0.62
        flight_z = max(0.0, 3.0 * tau - 0.5 * 9.81 * tau * tau)
        settle = 1.48 * (1.0 - math.exp(-3.4 * tau))
        bounce = 0.24 * math.exp(-1.55 * tau) * math.sin(8.2 * tau)
        vehicle = {
            "x": 1.8 - 1.25 * (1.0 - math.exp(-1.1 * tau)),
            "y": -22.0 + pre_speed * impact + y_after,
            # Root height is continuous at impact.  A renderer can add the
            # roll-dependent clearance needed for its actual vehicle mesh.
            "z": flight_z,
            "yaw": 1.10 * (1.0 - math.exp(-1.25 * tau)),
            "pitch": 0.18 * math.exp(-1.1 * tau) * math.sin(5.0 * tau),
            "roll": settle + bounce,
            "speed": horizontal_speed,
            "deformation": 0.32 * (1.0 - math.exp(-9.0 * tau)),
        }
        active = True

    debris: list[dict[str, object]] = []
    for index in range(18):
        phase = _stable_unit(seed + index * 37, "debris")
        launch = impact + 0.015 * (index % 4)
        tau = max(t - launch, 0.0)
        vx = (phase - 0.5) * 7.0
        vy = 5.0 + (index % 5) * 0.55
        vz = 2.3 + ((index * 7) % 9) * 0.32
        z = max(0.0, 0.35 + vz * tau - 0.5 * 9.81 * tau * tau)
        debris.append(
            {
                "id": f"debris-{index:02d}",
                "active": t >= launch,
                "x": 1.8 + vx * tau,
                "y": -22.0 + pre_speed * impact + vy * tau,
                "z": z,
                "yaw": (index + 1) * 2.1 * tau,
                "scale": 0.06 + 0.025 * (index % 5),
            }
        )

    return {
        "active": active,
        "impact_time": impact,
        "vehicle": vehicle,
        "contact": {
            "x": 1.8,
            "y": -22.0 + pre_speed * impact,
            "z": 0.0,
            "normal": (-0.72, -0.69, 0.0),
            "closing_speed": pre_speed,
        },
        "debris": debris,
    }
