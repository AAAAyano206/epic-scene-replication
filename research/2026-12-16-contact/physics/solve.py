#!/usr/bin/env python3
"""Planar two-vehicle tyre and compliant-crush contact dynamics.

The model is a previsualisation surrogate, not a reconstruction of a certified
vehicle crash test.  It deliberately keeps the equations and the exported
state small enough to audit frame by frame.
"""

from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Callable

import numpy as np


Vec = np.ndarray


@dataclass(frozen=True)
class Vehicle:
    name: str
    mass_kg: float
    yaw_inertia_kgm2: float
    front_axle_m: float
    rear_axle_m: float
    half_width_m: float
    front_overhang_m: float
    rear_overhang_m: float
    cornering_front_nprad: float
    cornering_rear_nprad: float
    tyre_mu: float
    drag_area_cd_m2: float
    target_speed: Callable[[float], float]
    steer: Callable[[float], float]
    lane_target: Callable[[float], float]
    contact_anchor_local_m: tuple[float, float]


@dataclass
class State:
    position_m: Vec
    velocity_mps: Vec
    yaw_rad: float
    yaw_rate_radps: float

    def copy(self) -> "State":
        return State(self.position_m.copy(), self.velocity_mps.copy(), self.yaw_rad, self.yaw_rate_radps)


@dataclass(frozen=True)
class ContactModel:
    black_member_stiffness_npm: float = 2.20e6
    yellow_member_stiffness_npm: float = 1.50e6
    yield_force_n: float = 10_000.0
    hardening_npm: float = 2.50e5
    damping_nsmpm: float = 18_000.0
    force_cap_n: float = 240_000.0

    @property
    def series_stiffness_npm(self) -> float:
        return 1.0 / (1.0 / self.black_member_stiffness_npm + 1.0 / self.yellow_member_stiffness_npm)


@dataclass
class ContactState:
    plastic_crush_m: float = 0.0
    impulse_ns: float = 0.0
    dissipated_j: float = 0.0
    active: bool = False


@dataclass
class Instant:
    time_s: float
    black: State
    yellow: State
    black_tyre_n: Vec
    yellow_tyre_n: Vec
    contact_active: bool
    contact_normal_world: Vec
    contact_world_m: Vec
    black_contact_local_m: Vec
    yellow_contact_local_m: Vec
    penetration_m: float
    elastic_crush_m: float
    plastic_crush_m: float
    normal_force_n: float
    normal_impulse_ns: float
    dissipated_j: float
    anchor_distance_m: float


@dataclass
class Result:
    samples: list[Instant]
    events: list[dict[str, float | str]]
    integration_step_s: float


def rotation(yaw_rad: float) -> Vec:
    """Local (right, forward) to world (+X right, +Y forward)."""
    c, s = math.cos(yaw_rad), math.sin(yaw_rad)
    return np.array(((c, -s), (s, c)), dtype=np.float64)


def cross2(a: Vec, b: Vec) -> float:
    return float(a[0] * b[1] - a[1] * b[0])


def point_kinematics(state: State, local_m: Vec) -> tuple[Vec, Vec, Vec]:
    arm = rotation(state.yaw_rad) @ local_m
    point = state.position_m + arm
    velocity = state.velocity_mps + state.yaw_rate_radps * np.array((-arm[1], arm[0]))
    return point, velocity, arm


def _smoothstep(a: float, b: float, value: float) -> float:
    if value <= a:
        return 0.0
    if value >= b:
        return 1.0
    u = (value - a) / (b - a)
    return u * u * (3.0 - 2.0 * u)


def build_case() -> tuple[Vehicle, Vehicle, State, State, ContactModel]:
    """Return the shot-87 previsualisation assumptions.

    Driver inputs are time-based, but no position, contact or damage state is
    keyframed.  The black SUV steers gently into the squeeze and then unwinds;
    the yellow car accelerates and opens its line after the attempted block.
    """

    def black_lane(t: float) -> float:
        return -2.85 + 1.60 * _smoothstep(0.00, 0.48, t) - 1.80 * _smoothstep(0.98, 1.42, t)

    def yellow_lane(t: float) -> float:
        return 1.05 * _smoothstep(0.88, 1.35, t) - 0.45 * _smoothstep(2.00, 3.00, t)

    black = Vehicle(
        name="black_square_suv",
        mass_kg=2440.0,
        yaw_inertia_kgm2=4720.0,
        front_axle_m=1.47,
        rear_axle_m=-1.43,
        half_width_m=1.03,
        front_overhang_m=2.34,
        rear_overhang_m=-2.20,
        cornering_front_nprad=88_000.0,
        cornering_rear_nprad=98_000.0,
        tyre_mu=0.91,
        drag_area_cd_m2=1.02,
        target_speed=lambda t: 25.7 - 0.4 * _smoothstep(1.05, 2.20, t),
        steer=lambda t: 0.0,
        lane_target=black_lane,
        contact_anchor_local_m=(1.03, 2.05),
    )
    yellow = Vehicle(
        name="yellow_low_sports_car",
        mass_kg=1535.0,
        yaw_inertia_kgm2=2350.0,
        front_axle_m=1.35,
        rear_axle_m=-1.32,
        half_width_m=0.95,
        front_overhang_m=2.18,
        rear_overhang_m=-2.12,
        cornering_front_nprad=77_000.0,
        cornering_rear_nprad=82_000.0,
        tyre_mu=1.02,
        drag_area_cd_m2=0.62,
        target_speed=lambda t: 23.65 + 2.9 * _smoothstep(0.92, 2.45, t),
        steer=lambda t: -0.040 * (_smoothstep(0.88, 1.05, t) - _smoothstep(1.65, 2.10, t)),
        lane_target=yellow_lane,
        contact_anchor_local_m=(-0.95, -1.24),
    )
    black_state = State(np.array((-2.85, -5.76)), np.array((0.45, 25.80)), 0.0, 0.0)
    yellow_state = State(np.array((0.0, 0.0)), np.array((0.0, 23.65)), 0.0, 0.0)
    return black, yellow, black_state, yellow_state, ContactModel()


def steering_command(vehicle: Vehicle, state: State, time_s: float) -> float:
    body_velocity = rotation(state.yaw_rad).T @ state.velocity_mps
    lane_error = state.position_m[0] - vehicle.lane_target(time_s)
    # Positive steer turns the nose toward image-left.  Position, heading and
    # lateral-velocity feedback produce the visible counter-steer without
    # keyframing the path itself.
    return float(np.clip(
        vehicle.steer(time_s) + 0.045 * lane_error - 0.65 * state.yaw_rad
        + 0.030 * body_velocity[0] - 0.10 * state.yaw_rate_radps,
        -0.055,
        0.055,
    ))


def _tyre_and_road(vehicle: Vehicle, state: State, time_s: float) -> tuple[Vec, float, Vec]:
    """Return total road/aero force, yaw moment and four wheel lateral forces."""
    total = np.zeros(2, dtype=np.float64)
    moment = 0.0
    wheel_forces = np.zeros(4, dtype=np.float64)  # FL, FR, RL, RR; + is local right
    steer = steering_command(vehicle, state, time_s)
    axle_loads = (
        vehicle.mass_kg * 9.81 * (-vehicle.rear_axle_m) / (vehicle.front_axle_m - vehicle.rear_axle_m),
        vehicle.mass_kg * 9.81 * vehicle.front_axle_m / (vehicle.front_axle_m - vehicle.rear_axle_m),
    )
    for axle_index, (axle_y, delta, stiffness, load) in enumerate((
        (vehicle.front_axle_m, steer, vehicle.cornering_front_nprad, axle_loads[0]),
        (vehicle.rear_axle_m, 0.0, vehicle.cornering_rear_nprad, axle_loads[1]),
    )):
        _, point_velocity, arm = point_kinematics(state, np.array((0.0, axle_y)))
        wheel_rot = rotation(state.yaw_rad + delta)
        right_axis, forward_axis = wheel_rot[:, 0], wheel_rot[:, 1]
        lateral_speed = float(np.dot(point_velocity, right_axis))
        forward_speed = float(np.dot(point_velocity, forward_axis))
        slip_rad = math.atan2(lateral_speed, max(abs(forward_speed), 2.0))
        lateral_n = float(np.clip(-stiffness * slip_rad, -vehicle.tyre_mu * load, vehicle.tyre_mu * load))
        force = lateral_n * right_axis
        total += force
        moment += cross2(arm, force)
        wheel_forces[2 * axle_index:2 * axle_index + 2] = 0.5 * lateral_n

    body_forward = rotation(state.yaw_rad)[:, 1]
    longitudinal_speed = float(np.dot(state.velocity_mps, body_forward))
    speed_force = float(np.clip(1200.0 * (vehicle.target_speed(time_s) - longitudinal_speed), -5100.0, 4200.0))
    total += speed_force * body_forward
    speed = float(np.linalg.norm(state.velocity_mps))
    if speed > 1.0e-9:
        total -= 0.5 * 1.225 * vehicle.drag_area_cd_m2 * speed * state.velocity_mps
    # Differential braking / aligning torque proxy prevents the lane controller
    # from feeding a sideswipe yaw impulse into an unbounded spin.
    moment -= 10_000.0 * state.yaw_rate_radps
    return total, moment, wheel_forces


def body_polygon(vehicle: Vehicle, state: State) -> Vec:
    """Counter-clockwise convex body outline in world coordinates."""
    local = np.array((
        (-vehicle.half_width_m, vehicle.rear_overhang_m),
        (vehicle.half_width_m, vehicle.rear_overhang_m),
        (vehicle.half_width_m, vehicle.front_overhang_m),
        (-vehicle.half_width_m, vehicle.front_overhang_m),
    ))
    return local @ rotation(state.yaw_rad).T + state.position_m


def sat_overlap(black_poly: Vec, yellow_poly: Vec) -> tuple[float, Vec, Vec] | None:
    """Return minimum overlap, black-to-yellow normal and contact point.

    The separating-axis test uses both rectangles' face normals.  A clipped
    tangent interval supplies a deterministic point on the overlapping faces,
    which avoids a fixed contact anchor steering the force direction.
    """
    centre_delta = yellow_poly.mean(axis=0) - black_poly.mean(axis=0)
    best: tuple[float, Vec] | None = None
    for polygon in (black_poly, yellow_poly):
        edges = np.roll(polygon, -1, axis=0) - polygon
        for edge in edges[:2]:
            axis = np.array((-edge[1], edge[0]), dtype=np.float64)
            axis /= np.linalg.norm(axis)
            black_projection = black_poly @ axis
            yellow_projection = yellow_poly @ axis
            overlap = min(black_projection.max(), yellow_projection.max()) - max(black_projection.min(), yellow_projection.min())
            if overlap <= 0.0:
                return None
            if best is None or overlap < best[0]:
                if np.dot(axis, centre_delta) < 0.0:
                    axis = -axis
                best = (float(overlap), axis)
    assert best is not None
    penetration, normal = best
    tangent = np.array((-normal[1], normal[0]))
    bp_t, yp_t = black_poly @ tangent, yellow_poly @ tangent
    tangent_coordinate = 0.5 * (max(bp_t.min(), yp_t.min()) + min(bp_t.max(), yp_t.max()))
    black_surface = float(np.max(black_poly @ normal))
    yellow_surface = float(np.min(yellow_poly @ normal))
    normal_coordinate = 0.5 * (black_surface + yellow_surface)
    point = normal_coordinate * normal + tangent_coordinate * tangent
    return penetration, normal, point


def _contact(
    black: Vehicle,
    yellow: Vehicle,
    black_state: State,
    yellow_state: State,
    model: ContactModel,
    history: ContactState,
    dt: float,
) -> tuple[Vec, float, Vec, float, dict[str, float | bool | Vec]]:
    black_poly = body_polygon(black, black_state)
    yellow_poly = body_polygon(yellow, yellow_state)
    overlap = sat_overlap(black_poly, yellow_poly)
    if overlap is None:
        penetration = 0.0
        normal = np.array((1.0, 0.0), dtype=np.float64)
        contact_world = 0.5 * (black_state.position_m + yellow_state.position_m)
    else:
        penetration, normal, contact_world = overlap
    rb = contact_world - black_state.position_m
    ry = contact_world - yellow_state.position_m
    vb = black_state.velocity_mps + black_state.yaw_rate_radps * np.array((-rb[1], rb[0]))
    vy = yellow_state.velocity_mps + yellow_state.yaw_rate_radps * np.array((-ry[1], ry[0]))
    relative_normal_speed = float(np.dot(vy - vb, normal))
    closing_speed = max(-relative_normal_speed, 0.0)

    old_plastic = history.plastic_crush_m
    if penetration > 0.0:
        k = model.series_stiffness_npm
        candidate = max((k * penetration - model.yield_force_n) / (k + model.hardening_npm), 0.0)
        history.plastic_crush_m = max(history.plastic_crush_m, candidate)
        elastic = max(penetration - history.plastic_crush_m, 0.0)
        spring = k * elastic + model.hardening_npm * history.plastic_crush_m
        force_n = min(max(spring + model.damping_nsmpm * closing_speed, 0.0), model.force_cap_n)
        history.impulse_ns += force_n * dt
        history.dissipated_j += model.yield_force_n * max(history.plastic_crush_m - old_plastic, 0.0)
        active = force_n > 0.0
    else:
        elastic = 0.0
        force_n = 0.0
        active = False
    history.active = active

    force_yellow = force_n * normal
    force_black = -force_yellow
    moment_black = cross2(rb, force_black)
    moment_yellow = cross2(ry, force_yellow)
    black_local = rotation(black_state.yaw_rad).T @ (contact_world - black_state.position_m)
    yellow_local = rotation(yellow_state.yaw_rad).T @ (contact_world - yellow_state.position_m)
    details: dict[str, float | bool | Vec] = {
        "active": active,
        "normal": normal,
        "world": contact_world,
        "black_local": black_local,
        "yellow_local": yellow_local,
        "penetration": penetration,
        "elastic": elastic,
        "plastic": history.plastic_crush_m,
        "force": force_n,
        "impulse": history.impulse_ns,
        "dissipated": history.dissipated_j,
        "distance": float(np.linalg.norm(yellow_state.position_m - black_state.position_m)),
    }
    return force_black, moment_black, force_yellow, moment_yellow, details


def _advance(state: State, vehicle: Vehicle, force: Vec, moment: float, dt: float) -> None:
    state.velocity_mps += dt * force / vehicle.mass_kg
    state.yaw_rate_radps += dt * moment / vehicle.yaw_inertia_kgm2
    state.position_m += dt * state.velocity_mps
    state.yaw_rad += dt * state.yaw_rate_radps


def _snapshot(
    time_s: float,
    black_state: State,
    yellow_state: State,
    black_tyre: Vec,
    yellow_tyre: Vec,
    details: dict[str, float | bool | Vec],
) -> Instant:
    return Instant(
        time_s=time_s,
        black=black_state.copy(),
        yellow=yellow_state.copy(),
        black_tyre_n=black_tyre.copy(),
        yellow_tyre_n=yellow_tyre.copy(),
        contact_active=bool(details["active"]),
        contact_normal_world=np.asarray(details["normal"]).copy(),
        contact_world_m=np.asarray(details["world"]).copy(),
        black_contact_local_m=np.asarray(details["black_local"]).copy(),
        yellow_contact_local_m=np.asarray(details["yellow_local"]).copy(),
        penetration_m=float(details["penetration"]),
        elastic_crush_m=float(details["elastic"]),
        plastic_crush_m=float(details["plastic"]),
        normal_force_n=float(details["force"]),
        normal_impulse_ns=float(details["impulse"]),
        dissipated_j=float(details["dissipated"]),
        anchor_distance_m=float(details["distance"]),
    )


def solve(dt: float = 1.0 / 2400.0, frames: int = 158, fps: float = 24.0) -> Result:
    """Integrate and sample exactly ``frames`` states at ``fps``.

    Frame 157 is timestamped 157/24 s; the represented media duration is
    158/24 s.  Substeps are selected so each output timestamp lands exactly on
    an integration step.
    """
    if dt <= 0.0 or frames < 2 or fps <= 0.0:
        raise ValueError("dt, frames and fps must be positive")
    substeps = round(1.0 / (fps * dt))
    if substeps < 1 or not math.isclose(substeps * dt, 1.0 / fps, rel_tol=0.0, abs_tol=1.0e-12):
        raise ValueError("dt must divide the output frame interval exactly")
    black, yellow, sb, sy, contact_model = build_case()
    contact_history = ContactState()
    events: list[dict[str, float | str]] = []
    samples: list[Instant] = []
    was_active = False
    peak_force = -1.0
    peak_time = 0.0
    details: dict[str, float | bool | Vec] | None = None
    black_tyre = np.zeros(4)
    yellow_tyre = np.zeros(4)
    total_steps = (frames - 1) * substeps

    for step in range(total_steps + 1):
        time_s = step * dt
        road_b, road_m_b, black_tyre = _tyre_and_road(black, sb, time_s)
        road_y, road_m_y, yellow_tyre = _tyre_and_road(yellow, sy, time_s)
        cb, cmb, cy, cmy, details = _contact(black, yellow, sb, sy, contact_model, contact_history, dt)
        active = bool(details["active"])
        if active and not was_active:
            events.append({"type": "contact_begin", "time_s": time_s})
        if was_active and not active:
            events.append({"type": "contact_end", "time_s": time_s})
        if float(details["force"]) > peak_force:
            peak_force = float(details["force"])
            peak_time = time_s
        was_active = active
        if step % substeps == 0:
            samples.append(_snapshot(time_s, sb, sy, black_tyre, yellow_tyre, details))
        if step == total_steps:
            break
        _advance(sb, black, road_b + cb, road_m_b + cmb, dt)
        _advance(sy, yellow, road_y + cy, road_m_y + cmy, dt)
        if not all(np.all(np.isfinite(s.position_m)) and np.all(np.isfinite(s.velocity_mps)) for s in (sb, sy)):
            raise FloatingPointError(f"non-finite state at t={time_s:.6f}")
    if was_active:
        events.append({"type": "contact_open_at_end", "time_s": total_steps * dt})
    events.append({"type": "peak_force", "time_s": peak_time, "force_n": peak_force})
    return Result(samples, events, dt)

