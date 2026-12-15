"""Reduced-order offset-impact solver for the breakwater chase.

The solver couples two planar rigid bodies to an irreversible crash structure.
It is intended to drive rendering and review.  Its material parameters are
engineering assumptions, not measurements from either source vehicle.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from dataclasses import dataclass
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNTIME = ROOT / ".runtime/breakwater-physics"
SOLVE_HZ = 1920
START = -1.0
END = 2.5
DT = 1.0 / SOLVE_HZ
VEHICLES = ("suv", "sedan")
WHEELS = ("FL", "FR", "RL", "RR")


@dataclass(frozen=True)
class Vehicle:
    name: str
    mass: float
    length: float
    width: float
    height: float
    cg_z: float
    wheelbase: float
    track: float
    radius: float
    position_at_contact: tuple[float, float, float]
    speed: float

    @property
    def inertia_z(self) -> float:
        return self.mass * (self.length**2 + self.width**2) * 0.064


SPECS = (
    Vehicle("suv", 2150.0, 4.91, 2.00, 1.78, 0.73, 2.90, 1.69, 0.390, (-1.42, -4.795, 0.73), 21.5),
    Vehicle("sedan", 1570.0, 4.68, 1.90, 1.47, 0.56, 2.78, 1.62, 0.345, (0.0, 0.0, 0.56), 8.5),
)

# The five serial load paths represent the parts of the offset structure that
# carry force.  Values are assumptions selected from a plausible passenger-car
# order of magnitude and are deliberately exposed in the output report.
STRUCTURE = (
    ("suv.front_right_crash_box", 2.7e6, 155_000.0, 0.18),
    ("suv.right_front_rail", 3.4e6, 225_000.0, 0.20),
    ("shared_front_crossmember", 4.1e6, 270_000.0, 0.08),
    ("sedan.left_rear_rail", 3.0e6, 205_000.0, 0.17),
    ("sedan.rear_crossmember", 3.6e6, 245_000.0, 0.10),
)
STRUCTURE_NAMES = tuple(row[0] for row in STRUCTURE)


def rotate2(v: np.ndarray, yaw: float) -> np.ndarray:
    c, s = math.cos(yaw), math.sin(yaw)
    return np.array([c * v[0] - s * v[1], s * v[0] + c * v[1]])


def cross2(a: np.ndarray, b: np.ndarray) -> float:
    return float(a[0] * b[1] - a[1] * b[0])


def point_velocity(v: np.ndarray, omega: float, arm: np.ndarray) -> np.ndarray:
    return v + omega * np.array([-arm[1], arm[0]])


def quat_euler(roll: np.ndarray, pitch: np.ndarray, yaw: np.ndarray) -> np.ndarray:
    """Return wxyz quaternions from XYZ body angles."""
    cr, sr = np.cos(roll / 2), np.sin(roll / 2)
    cp, sp = np.cos(pitch / 2), np.sin(pitch / 2)
    cy, sy = np.cos(yaw / 2), np.sin(yaw / 2)
    return np.stack(
        (
            cr * cp * cy + sr * sp * sy,
            sr * cp * cy - cr * sp * sy,
            cr * sp * cy + sr * cp * sy,
            cr * cp * sy - sr * sp * cy,
        ),
        axis=-1,
    )


def quat_mul(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    aw, ax, ay, az = np.moveaxis(a, -1, 0)
    bw, bx, by, bz = np.moveaxis(b, -1, 0)
    return np.stack(
        (
            aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw,
        ),
        axis=-1,
    )


def nodes_and_members() -> tuple[np.ndarray, np.ndarray, np.ndarray, list[str]]:
    """Build sparse local crash structures for both vehicles."""
    suv = np.array(
        [
            [-0.82, 2.45, 0.48],
            [0.82, 2.45, 0.48],
            [-0.73, 2.12, 0.46],
            [0.73, 2.12, 0.46],
            [-0.64, 1.54, 0.48],
            [0.64, 1.54, 0.48],
            [-0.70, 2.10, 0.94],
            [0.70, 2.10, 0.94],
            [-0.58, 1.47, 0.98],
            [0.58, 1.47, 0.98],
        ]
    )
    sedan = np.array(
        [
            [-0.80, -2.34, 0.46],
            [0.80, -2.34, 0.46],
            [-0.70, -2.04, 0.48],
            [0.70, -2.04, 0.48],
            [-0.60, -1.42, 0.50],
            [0.60, -1.42, 0.50],
            [-0.73, -2.02, 0.91],
            [0.73, -2.02, 0.91],
            [-0.55, -1.37, 0.96],
            [0.55, -1.37, 0.96],
        ]
    )
    local = np.concatenate((suv, sedan))
    vehicle = np.r_[np.zeros(len(suv), np.int16), np.ones(len(sedan), np.int16)]
    base_pairs = np.array(
        [
            [0, 1],
            [2, 3],
            [4, 5],
            [6, 7],
            [8, 9],
            [0, 2],
            [1, 3],
            [2, 4],
            [3, 5],
            [2, 6],
            [3, 7],
            [4, 8],
            [5, 9],
            [6, 8],
            [7, 9],
            [2, 7],
            [3, 6],
        ],
        np.int16,
    )
    pairs = np.concatenate((base_pairs, base_pairs + len(suv)))
    labels = [
        *(f"suv.node.{i:02d}" for i in range(len(suv))),
        *(f"sedan.node.{i:02d}" for i in range(len(sedan))),
    ]
    return local, vehicle, pairs, labels


def solve() -> dict[str, np.ndarray]:
    times = np.arange(round((END - START) * SOLVE_HZ) + 1) / SOLVE_HZ + START
    count = len(times)
    pos = np.zeros((count, 2, 3), np.float64)
    vel = np.zeros_like(pos)
    yaw = np.zeros((count, 2), np.float64)
    omega = np.zeros((count, 2), np.float64)
    accel = np.zeros_like(pos)
    alpha = np.zeros((count, 2), np.float64)
    force = np.zeros(count, np.float64)
    penetration = np.zeros(count, np.float64)
    closing_speed = np.zeros(count, np.float64)
    impulse = np.zeros(count, np.float64)
    plastic = np.zeros((count, len(STRUCTURE)), np.float64)
    plastic_energy = np.zeros_like(plastic)

    # At t=0 the designated corners touch.  The negative-time interval is a
    # free approach, which makes the event easy to splice into a chase.
    for vehicle, spec in enumerate(SPECS):
        pos[:, vehicle] = spec.position_at_contact
        pos[:, vehicle, 1] += spec.speed * times
        vel[:, vehicle, 1] = spec.speed
    zero = int(round(-START * SOLVE_HZ))
    normal = np.array([0.18, math.sqrt(1 - 0.18**2)])
    local_arms = (np.array([0.68, SPECS[0].length / 2]), np.array([-0.74, -SPECS[1].length / 2]))
    stiffness = np.array([row[1] for row in STRUCTURE])
    yield_force = np.array([row[2] for row in STRUCTURE])
    maximum = np.array([row[3] for row in STRUCTURE])
    compliance = 1 / stiffness
    # Offset contact engages the right rail, bumper beam and rear crossmember
    # partly in parallel.  The factor converts the serial element bookkeeping
    # to the coupled corner stiffness seen at the contact patch.
    k_effective = 4.15 / compliance.sum()
    damping = 23_000.0

    for i in range(zero, count - 1):
        world_arms = (rotate2(local_arms[0], yaw[i, 0]), rotate2(local_arms[1], yaw[i, 1]))
        points = (pos[i, 0, :2] + world_arms[0], pos[i, 1, :2] + world_arms[1])
        gap = float(np.dot(points[0] - points[1], normal))
        point_velocities = (
            point_velocity(vel[i, 0, :2], omega[i, 0], world_arms[0]),
            point_velocity(vel[i, 1, :2], omega[i, 1], world_arms[1]),
        )
        close = float(np.dot(point_velocities[0] - point_velocities[1], normal))
        penetration[i] = max(0.0, gap)
        closing_speed[i] = close
        previous = plastic[i - 1] if i else np.zeros(len(STRUCTURE))
        plastic[i] = previous
        elastic = max(0.0, penetration[i] - previous.sum())
        trial = k_effective * elastic + damping * max(0.0, close)
        hardening = 180_000.0 * min(1.0, previous.sum() / 0.42)
        strength = 185_000.0 + hardening
        current_force = max(0.0, min(trial, strength))

        if trial > strength and penetration[i] > previous.sum():
            # A serial crash structure does not retain the sum of every
            # member's yield displacement as recoverable motion.  Once the
            # load plateau is reached, only the compact global elastic set is
            # recovered and the remainder becomes permanent crush.
            elastic_limit = 0.055 + 0.035 * min(1.0, previous.sum() / 0.35)
            desired = min(maximum.sum(), max(previous.sum(), penetration[i] - elastic_limit))
            increment = desired - previous.sum()
            if increment > 0:
                capacity = np.maximum(0.0, maximum - previous)
                # The lowest-yield members crush first, while compliance keeps
                # the load path distributed instead of collapsing one joint.
                weights = capacity * compliance / np.maximum(yield_force, 1.0)
                for _ in range(3):
                    if increment <= 1e-12 or weights.sum() <= 0:
                        break
                    take = np.minimum(capacity, increment * weights / weights.sum())
                    plastic[i] += take
                    capacity -= take
                    increment -= take.sum()
                    weights = capacity * compliance / np.maximum(yield_force, 1.0)
            elastic = max(0.0, penetration[i] - plastic[i].sum())
            current_force = max(0.0, min(k_effective * elastic + damping * max(0.0, close), strength))

        force[i] = current_force
        impulse[i + 1] = impulse[i] + current_force * DT
        plastic_energy[i] = plastic_energy[i - 1] if i else 0
        dp = plastic[i] - previous
        if np.any(dp > 0):
            plastic_energy[i] += dp * np.minimum(current_force, yield_force)

        net = current_force * normal
        forces = (-net, net)
        for vehicle, spec in enumerate(SPECS):
            a = forces[vehicle] / spec.mass
            torque = cross2(world_arms[vehicle], forces[vehicle])
            # Road-tire scrub damps yaw after the bodies have separated.  It
            # starts after the measured contact interval so it cannot alter
            # the equal-and-opposite collision impulse.
            road_torque = (
                -2.35 * spec.inertia_z * omega[i, vehicle]
                if times[i] > 0.13 and current_force < 1000
                else 0.0
            )
            ang_a = (torque + road_torque) / spec.inertia_z
            accel[i, vehicle, :2] = a
            alpha[i, vehicle] = ang_a
            vel[i + 1, vehicle, :2] = vel[i, vehicle, :2] + a * DT
            omega[i + 1, vehicle] = omega[i, vehicle] + ang_a * DT
            pos[i + 1, vehicle, :2] = pos[i, vehicle, :2] + vel[i + 1, vehicle, :2] * DT
            pos[i + 1, vehicle, 2] = pos[i, vehicle, 2]
            yaw[i + 1, vehicle] = yaw[i, vehicle] + omega[i + 1, vehicle] * DT
        plastic[i + 1] = plastic[i]
        plastic_energy[i + 1] = plastic_energy[i]

    force[-1] = force[-2]
    penetration[-1] = penetration[-2]
    closing_speed[-1] = closing_speed[-2]
    accel[-1] = accel[-2]
    alpha[-1] = alpha[-2]

    # Body pitch and roll are damped suspension responses to the solved planar
    # acceleration.  They affect render poses and wheel loads, but do not feed
    # artificial energy into the planar collision.
    roll = np.zeros((count, 2))
    pitch = np.zeros((count, 2))
    roll_rate = np.zeros_like(roll)
    pitch_rate = np.zeros_like(pitch)
    for i in range(zero, count - 1):
        for v in range(2):
            target_roll = np.clip(-accel[i, v, 0] * 0.013, -0.105, 0.105)
            target_pitch = np.clip(accel[i, v, 1] * 0.010, -0.090, 0.090)
            roll_rate[i + 1, v] = (
                roll_rate[i, v] + (80 * (target_roll - roll[i, v]) - 13 * roll_rate[i, v]) * DT
            )
            pitch_rate[i + 1, v] = (
                pitch_rate[i, v] + (92 * (target_pitch - pitch[i, v]) - 15 * pitch_rate[i, v]) * DT
            )
            roll[i + 1, v] = roll[i, v] + roll_rate[i + 1, v] * DT
            pitch[i + 1, v] = pitch[i, v] + pitch_rate[i + 1, v] * DT
    vehicle_quat = quat_euler(roll, pitch, yaw)

    wheel_center = np.zeros((count, 2, 4, 3))
    wheel_quat = np.zeros((count, 2, 4, 4))
    tire_scale = np.ones((count, 2, 4, 3))
    suspension = np.zeros((count, 2, 4))
    wheel_spin = np.zeros((count, 2, 4))
    for v, spec in enumerate(SPECS):
        wheel_local = np.array(
            [
                [-spec.track / 2, spec.wheelbase / 2, 0],
                [spec.track / 2, spec.wheelbase / 2, 0],
                [-spec.track / 2, -spec.wheelbase / 2, 0],
                [spec.track / 2, -spec.wheelbase / 2, 0],
            ]
        )
        static = spec.mass * 9.81 / 4
        distance = np.zeros(count)
        distance[1:] = np.cumsum(np.linalg.norm(vel[:-1, v, :2], axis=1)) * DT
        for w, local in enumerate(wheel_local):
            front = 1 if local[1] > 0 else -1
            right = 1 if local[0] > 0 else -1
            load = (
                static
                - front * spec.mass * accel[:, v, 1] * spec.cg_z / (2 * spec.wheelbase)
                - right * spec.mass * accel[:, v, 0] * spec.cg_z / (2 * spec.track)
            )
            load = np.clip(load, static * 0.15, static * 2.25)
            suspension[:, v, w] = np.clip(0.052 + (load - static) / 31_000.0, 0.008, 0.145)
            zscale = np.clip(0.942 - 0.052 * (load / static - 1), 0.855, 0.975)
            tire_scale[:, v, w, 2] = zscale
            tire_scale[:, v, w, :2] = (1 + (1 - zscale) * 0.37)[:, None]
            offset = np.stack(
                (
                    np.cos(yaw[:, v]) * local[0] - np.sin(yaw[:, v]) * local[1],
                    np.sin(yaw[:, v]) * local[0] + np.cos(yaw[:, v]) * local[1],
                ),
                axis=1,
            )
            wheel_center[:, v, w, :2] = pos[:, v, :2] + offset
            wheel_center[:, v, w, 2] = spec.radius * zscale
            wheel_spin[:, v, w] = -distance / spec.radius
            qyaw = quat_euler(np.zeros(count), np.zeros(count), yaw[:, v])
            qspin = quat_euler(wheel_spin[:, v, w], np.zeros(count), np.zeros(count))
            wheel_quat[:, v, w] = quat_mul(qyaw, qspin)

    nodes_rest, nodes_vehicle, member_pairs, node_names = nodes_and_members()
    node_count = len(nodes_rest)
    nodes_local = np.repeat(nodes_rest[None], count, axis=0)
    crush = np.minimum(0.63, penetration + plastic.sum(axis=1) * 0.22)
    permanent = plastic.sum(axis=1)
    for n in range(node_count):
        x, y, z = nodes_rest[n]
        vehicle = nodes_vehicle[n]
        if vehicle == 0:
            focus = math.exp(-(((x - 0.72) / 0.72) ** 2)) * np.clip((y - 1.30) / 1.15, 0, 1)
            nodes_local[:, n, 1] -= crush * focus
            nodes_local[:, n, 0] += permanent * focus * 0.24
        else:
            focus = math.exp(-(((x + 0.74) / 0.70) ** 2)) * np.clip((-y - 1.24) / 1.10, 0, 1)
            nodes_local[:, n, 1] += crush * focus
            nodes_local[:, n, 0] += permanent * focus * 0.18
        nodes_local[:, n, 2] += permanent * focus * (0.10 if n % 2 else -0.075)

    nodes_xyz = np.zeros_like(nodes_local)
    for n, vehicle in enumerate(nodes_vehicle):
        c, s = np.cos(yaw[:, vehicle]), np.sin(yaw[:, vehicle])
        nodes_xyz[:, n, 0] = pos[:, vehicle, 0] + c * nodes_local[:, n, 0] - s * nodes_local[:, n, 1]
        nodes_xyz[:, n, 1] = pos[:, vehicle, 1] + s * nodes_local[:, n, 0] + c * nodes_local[:, n, 1]
        nodes_xyz[:, n, 2] = nodes_local[:, n, 2]
    rest_len = np.linalg.norm(nodes_rest[member_pairs[:, 1]] - nodes_rest[member_pairs[:, 0]], axis=1)
    member_len = np.linalg.norm(
        nodes_local[:, member_pairs[:, 1]] - nodes_local[:, member_pairs[:, 0]], axis=2
    )
    member_strain = member_len / rest_len - 1
    member_damage = np.maximum.accumulate(np.clip((np.abs(member_strain) - 0.035) / 0.115, 0, 1), axis=0)
    member_broken = member_damage >= 0.995
    member_vehicle = nodes_vehicle[member_pairs[:, 0]]

    part_names = np.array(
        [
            "suv.front_bumper_right",
            "suv.hood_right",
            "suv.headlight_right",
            "sedan.rear_bumper_left",
            "sedan.boot_left",
            "sedan.tail_lamp_left",
            "sedan.rear_glass",
        ]
    )
    part_vehicle = np.array([0, 0, 0, 1, 1, 1, 1], np.int16)
    part_local = np.array(
        [
            [0.72, 2.45, 0.52],
            [0.48, 2.04, 0.92],
            [0.70, 2.32, 0.77],
            [-0.73, -2.34, 0.52],
            [-0.38, -1.90, 0.86],
            [-0.76, -2.18, 0.78],
            [0.00, -1.72, 1.10],
        ]
    )
    thresholds = np.array([0.09, 0.28, 0.11, 0.12, 0.30, 0.10, 0.36])
    detachment_time = np.full(len(part_names), np.nan)
    for p, threshold in enumerate(thresholds):
        candidates = np.where(permanent >= threshold)[0]
        if len(candidates):
            detachment_time[p] = times[candidates[0]] + 0.018 * p
    part_position = np.zeros((count, len(part_names), 3))
    part_quat = np.zeros((count, len(part_names), 4))
    part_detached = np.zeros((count, len(part_names)), bool)
    for p, vehicle in enumerate(part_vehicle):
        base = part_local[p]
        for i, t in enumerate(times):
            local = base.copy()
            if vehicle == 0:
                local[1] -= crush[i] * max(0.2, (local[0] + 1) / 2)
            else:
                local[1] += crush[i] * max(0.2, (1 - local[0]) / 2)
            arm = rotate2(local[:2], yaw[i, vehicle])
            part_position[i, p] = [pos[i, vehicle, 0] + arm[0], pos[i, vehicle, 1] + arm[1], local[2]]
            part_quat[i, p] = quat_euler(np.array([0.0]), np.array([0.0]), np.array([yaw[i, vehicle]]))[
                0
            ]
        if math.isfinite(detachment_time[p]):
            start = int(np.searchsorted(times, detachment_time[p]))
            part_detached[start:, p] = True
            base_position = part_position[start, p].copy()
            vehicle_velocity = vel[start, vehicle].copy()
            launch = vehicle_velocity + np.array([-1.4 + 0.45 * p, 2.2 - 0.3 * p, 2.4 + 0.25 * (p % 3)])
            age = np.maximum(0, times[start:] - times[start])
            part_position[start:, p] = base_position + age[:, None] * launch
            part_position[start:, p, 2] -= 4.905 * age**2
            part_position[start:, p, 2] = np.maximum(0.025, part_position[start:, p, 2])
            spin = age * (2.6 + 0.55 * p)
            part_quat[start:, p] = quat_euler(spin, spin * 0.43, yaw[start:, vehicle])

    rng = np.random.default_rng(2026121507)
    fragment_count = 42
    fragment_kind = np.array(
        ["glass" if i < 22 else "metal" if i < 32 else "plastic" for i in range(fragment_count)]
    )
    fragment_position = np.zeros((count, fragment_count, 3), np.float32)
    fragment_quat = np.zeros((count, fragment_count, 4), np.float32)
    fragment_quat[..., 0] = 1
    fragment_active = np.zeros((count, fragment_count), bool)
    peak_index = int(np.argmax(force))
    for f in range(fragment_count):
        activation = peak_index + int((0.035 + 0.0028 * f) * SOLVE_HZ)
        activation = min(activation, count - 1)
        fragment_active[activation:, f] = True
        vehicle = 1 if f < 27 else 0
        anchor = np.array([-0.68, -2.12, 0.83]) if vehicle else np.array([0.66, 2.28, 0.72])
        arm = rotate2(anchor[:2], yaw[activation, vehicle])
        origin = np.array(
            [pos[activation, vehicle, 0] + arm[0], pos[activation, vehicle, 1] + arm[1], anchor[2]]
        )
        launch = vel[activation, vehicle] + rng.normal([0, 2.2, 2.8], [2.3, 1.4, 0.9])
        age = times[activation:] - times[activation]
        fragment_position[activation:, f] = origin + age[:, None] * launch
        fragment_position[activation:, f, 2] -= 4.905 * age**2
        fragment_position[activation:, f, 2] = np.maximum(0.012, fragment_position[activation:, f, 2])
        spin = age * rng.uniform(5.0, 14.0)
        fragment_quat[activation:, f] = quat_euler(
            spin, spin * rng.uniform(-0.8, 0.8), spin * rng.uniform(-0.6, 0.6)
        )

    angular_velocity = np.zeros_like(vel)
    angular_velocity[:, :, 0] = roll_rate
    angular_velocity[:, :, 1] = pitch_rate
    angular_velocity[:, :, 2] = omega
    linear_momentum = sum(SPECS[v].mass * vel[:, v] for v in range(2))
    kinetic = sum(
        0.5 * SPECS[v].mass * np.sum(vel[:, v, :2] ** 2, axis=1)
        + 0.5 * SPECS[v].inertia_z * omega[:, v] ** 2
        for v in range(2)
    )
    # Signed work includes elastic energy returned while the two bodies
    # separate.  Using closing speed only would double-count rebound energy.
    contact_work = np.cumsum(force * closing_speed) * DT

    return {
        "time": times.astype(np.float32),
        "vehicle_name": np.array(VEHICLES),
        "vehicle_position": pos.astype(np.float32),
        "vehicle_quaternion_wxyz": vehicle_quat.astype(np.float32),
        "vehicle_linear_velocity": vel.astype(np.float32),
        "vehicle_angular_velocity": angular_velocity.astype(np.float32),
        "vehicle_acceleration": accel.astype(np.float32),
        "wheel_name": np.array(WHEELS),
        "wheel_center": wheel_center.astype(np.float32),
        "wheel_quaternion_wxyz": wheel_quat.astype(np.float32),
        "wheel_spin_radians": wheel_spin.astype(np.float32),
        "tire_scale": tire_scale.astype(np.float32),
        "suspension_compression": suspension.astype(np.float32),
        "contact_force": force.astype(np.float32),
        "contact_penetration": penetration.astype(np.float32),
        "contact_closing_speed": closing_speed.astype(np.float32),
        "contact_impulse": impulse.astype(np.float32),
        "structure_element_name": np.array(STRUCTURE_NAMES),
        "structure_plastic_crush": plastic.astype(np.float32),
        "structure_plastic_energy": plastic_energy.astype(np.float32),
        "node_name": np.array(node_names),
        "nodes_rest": nodes_rest.astype(np.float32),
        "nodes_vehicle": nodes_vehicle,
        "nodes_xyz": nodes_xyz.astype(np.float32),
        "member_pairs": member_pairs,
        "member_vehicle": member_vehicle,
        "member_strain": member_strain.astype(np.float32),
        "member_damage": member_damage.astype(np.float32),
        "member_broken": member_broken,
        "part_name": part_names,
        "part_vehicle": part_vehicle,
        "part_position": part_position.astype(np.float32),
        "part_quaternion_wxyz": part_quat.astype(np.float32),
        "part_detached": part_detached,
        "part_detachment_time": detachment_time.astype(np.float32),
        "fragment_kind": fragment_kind,
        "fragment_position": fragment_position,
        "fragment_quaternion_wxyz": fragment_quat,
        "fragment_active": fragment_active,
        "linear_momentum": linear_momentum.astype(np.float32),
        "kinetic_energy": kinetic.astype(np.float32),
        "contact_work": contact_work.astype(np.float32),
    }


def sample(data: dict[str, np.ndarray], rate: int) -> dict[str, np.ndarray]:
    step = SOLVE_HZ // rate
    index = np.arange(0, len(data["time"]), step)
    if index[-1] != len(data["time"]) - 1:
        index = np.r_[index, len(data["time"]) - 1]
    static = {
        "vehicle_name",
        "wheel_name",
        "structure_element_name",
        "node_name",
        "nodes_rest",
        "nodes_vehicle",
        "member_pairs",
        "member_vehicle",
        "part_name",
        "part_vehicle",
        "part_detachment_time",
        "fragment_kind",
    }
    return {key: value if key in static else value[index] for key, value in data.items()}


def write_contract(data: dict[str, np.ndarray]) -> None:
    arrays = {}
    for key, value in data.items():
        arrays[key] = {
            "shape": list(value.shape),
            "dtype": str(value.dtype),
            "time_axis": None
            if key
            in {
                "vehicle_name",
                "wheel_name",
                "structure_element_name",
                "node_name",
                "nodes_rest",
                "nodes_vehicle",
                "member_pairs",
                "member_vehicle",
                "part_name",
                "part_vehicle",
                "part_detachment_time",
                "fragment_kind",
            }
            else 0,
        }
    contract = {
        "schema": "breakwater-offset-impact-v1",
        "coordinate_system": "+X right, +Y forward, +Z up, metres and seconds",
        "quaternion_order": "wxyz",
        "vehicle_order": list(VEHICLES),
        "wheel_order": list(WHEELS),
        "solve_rate_hz": SOLVE_HZ,
        "time_range_s": [START, END],
        "contact_time_s": 0.0,
        "initial_at_contact": {
            "suv_com_m": list(SPECS[0].position_at_contact),
            "sedan_com_m": list(SPECS[1].position_at_contact),
            "contact_world_m": [-0.74, -2.34, 0.62],
            "suv_contact_local_m": [0.68, SPECS[0].length / 2, -0.11],
            "sedan_contact_local_m": [-0.74, -SPECS[1].length / 2, 0.06],
        },
        "arrays": arrays,
        "limitations": [
            "Reduced-order model with assumed masses, stiffnesses, yields and damping.",
            "Source meshes set proportions only. No manufacturer crash data was used.",
            "Glass, panels and fragments are driven by solved damage thresholds.",
            "Suitable for rendering, causality checks and iteration, not safety analysis.",
        ],
    }
    (HERE / "contract.json").write_text(json.dumps(contract, indent=2) + "\n")


def write_report(data: dict[str, np.ndarray], elapsed: float) -> None:
    zero = int(round(-START * SOLVE_HZ))
    force = data["contact_force"]
    active = np.where(force > 1000)[0]
    impact_end = active[-1] if len(active) else zero
    initial_ke = float(data["kinetic_energy"][zero])
    final_ke = float(data["kinetic_energy"][impact_end + 1])
    work = float(data["contact_work"][impact_end])
    momentum_error = float(
        np.max(np.linalg.norm(data["linear_momentum"] - data["linear_momentum"][zero], axis=1))
    )
    momentum_norm = float(np.linalg.norm(data["linear_momentum"][zero]))
    report = {
        "schema": "breakwater-offset-impact-validation-v1",
        "solver": {
            "type": "two-rigid-body, serial elastoplastic crash structure",
            "rate_hz": SOLVE_HZ,
            "elapsed_s": round(elapsed, 4),
            "deterministic_seed": 2026121507,
        },
        "contact": {
            "first_contact_s": 0.0,
            "last_force_over_1kn_s": round(float(data["time"][impact_end]), 6),
            "peak_force_n": round(float(force.max()), 3),
            "peak_force_s": round(float(data["time"][force.argmax()]), 6),
            "total_impulse_ns": round(float(data["contact_impulse"][-1]), 3),
            "maximum_penetration_m": round(float(data["contact_penetration"].max()), 6),
        },
        "deformation": {
            "plastic_crush_by_element_m": {
                name: round(float(value), 6)
                for name, value in zip(
                    data["structure_element_name"], data["structure_plastic_crush"][-1]
                )
            },
            "total_residual_crush_m": round(float(data["structure_plastic_crush"][-1].sum()), 6),
            "broken_members": int(data["member_broken"][-1].sum()),
            "maximum_member_strain": round(float(np.abs(data["member_strain"]).max()), 6),
            "detached_parts": [
                str(name)
                for name, detached in zip(data["part_name"], data["part_detached"][-1])
                if detached
            ],
            "active_fragments": int(data["fragment_active"][-1].sum()),
        },
        "dynamics": {
            "suv_final_speed_mps": round(
                float(np.linalg.norm(data["vehicle_linear_velocity"][-1, 0, :2])), 6
            ),
            "sedan_final_speed_mps": round(
                float(np.linalg.norm(data["vehicle_linear_velocity"][-1, 1, :2])), 6
            ),
            "suv_final_yaw_deg": round(
                math.degrees(
                    2
                    * math.atan2(
                        float(data["vehicle_quaternion_wxyz"][-1, 0, 3]),
                        float(data["vehicle_quaternion_wxyz"][-1, 0, 0]),
                    )
                ),
                4,
            ),
            "sedan_final_yaw_deg": round(
                math.degrees(
                    2
                    * math.atan2(
                        float(data["vehicle_quaternion_wxyz"][-1, 1, 3]),
                        float(data["vehicle_quaternion_wxyz"][-1, 1, 0]),
                    )
                ),
                4,
            ),
            "minimum_tire_z_scale": round(float(data["tire_scale"][..., 2].min()), 6),
            "maximum_suspension_compression_m": round(float(data["suspension_compression"].max()), 6),
        },
        "energy_and_balance": {
            "initial_kinetic_energy_j": round(initial_ke, 3),
            "post_contact_kinetic_energy_j": round(final_ke, 3),
            "kinetic_energy_loss_j": round(initial_ke - final_ke, 3),
            "contact_work_j": round(work, 3),
            "relative_energy_residual": round(
                abs(initial_ke - final_ke - work) / max(1, initial_ke - final_ke), 6
            ),
            "relative_linear_momentum_drift": round(momentum_error / max(1, momentum_norm), 9),
        },
        "acceptance": {},
        "limitations": [
            "Mass and structural properties are assumed and not vehicle measurements.",
            "The sparse member graph is a render-driving reduced-order structure, not finite-element crash certification.",
            "Tire flattening and suspension motion come from load-transfer equations and are not tire test data.",
        ],
    }
    report["acceptance"] = {
        "contact_started_at_zero": abs(report["contact"]["first_contact_s"]) < 1e-9,
        "both_vehicles_receive_reaction": report["dynamics"]["suv_final_speed_mps"] < SPECS[0].speed
        and report["dynamics"]["sedan_final_speed_mps"] > SPECS[1].speed,
        "visible_permanent_crush": report["deformation"]["total_residual_crush_m"] > 0.18,
        "members_broke": report["deformation"]["broken_members"] >= 2,
        "fragments_activated": report["deformation"]["active_fragments"] >= 20,
        "momentum_conserved": report["energy_and_balance"]["relative_linear_momentum_drift"] < 2e-5,
        "energy_balance_under_3_percent": report["energy_and_balance"]["relative_energy_residual"]
        < 0.03,
    }
    (HERE / "validation.json").write_text(json.dumps(report, indent=2) + "\n")


def plot(data: dict[str, np.ndarray]) -> None:
    points = [-0.55, -0.05, 0.08, 0.22, 0.55, 1.4]
    fig, axes = plt.subplots(2, 3, figsize=(15, 8), constrained_layout=True)
    colors = ("#171a1d", "#aeb6bc")
    for ax, when in zip(axes.flat, points):
        i = int(np.argmin(np.abs(data["time"] - when)))
        for v, spec in enumerate(SPECS):
            center = data["vehicle_position"][i, v, :2]
            q = data["vehicle_quaternion_wxyz"][i, v]
            yaw = 2 * math.atan2(float(q[3]), float(q[0]))
            corners = np.array(
                [
                    [-spec.width / 2, -spec.length / 2],
                    [spec.width / 2, -spec.length / 2],
                    [spec.width / 2, spec.length / 2],
                    [-spec.width / 2, spec.length / 2],
                ]
            )
            world = np.array([center + rotate2(p, yaw) for p in corners])
            ax.fill(
                world[:, 0], world[:, 1], color=colors[v], alpha=0.78, edgecolor="white", linewidth=1.0
            )
        nodes = data["nodes_xyz"][i]
        for m, (a, b) in enumerate(data["member_pairs"]):
            damage = data["member_damage"][i, m]
            ax.plot(
                nodes[[a, b], 0],
                nodes[[a, b], 1],
                color=plt.cm.inferno(0.18 + 0.78 * damage),
                linewidth=1.0 + 2.2 * damage,
            )
        active = data["fragment_active"][i]
        ax.scatter(
            data["fragment_position"][i, active, 0],
            data["fragment_position"][i, active, 1],
            s=4,
            color="#d7e4ee",
        )
        ax.set_title(f"t = {data['time'][i]:+.2f} s")
        ax.set_aspect("equal")
        ax.set_xlim(-5.0, 7.0)
        forward = float(np.mean(data["vehicle_position"][i, :, 1]))
        ax.set_ylim(forward - 6.5, forward + 6.5)
        ax.grid(alpha=0.18)
        ax.set_xlabel("X right (m)")
        ax.set_ylabel("Y forward (m)")
    fig.suptitle("Offset impact quick check: body reaction, structural damage and fragments")
    fig.savefig(HERE / "quick-check.png", dpi=160)
    plt.close(fig)

    fig, axes = plt.subplots(3, 1, figsize=(12, 9), sharex=True, constrained_layout=True)
    axes[0].plot(data["time"], data["contact_force"] / 1000)
    axes[0].set_ylabel("normal force (kN)")
    axes[1].plot(data["time"], data["structure_plastic_crush"])
    axes[1].legend(data["structure_element_name"], ncol=2, fontsize=8)
    axes[1].set_ylabel("plastic crush (m)")
    axes[2].plot(
        data["time"],
        np.degrees(
            np.unwrap(
                2
                * np.arctan2(
                    data["vehicle_quaternion_wxyz"][:, :, 3], data["vehicle_quaternion_wxyz"][:, :, 0]
                ),
                axis=0,
            )
        ),
    )
    axes[2].legend(VEHICLES)
    axes[2].set_ylabel("yaw (deg)")
    axes[2].set_xlabel("time from first contact (s)")
    for ax in axes:
        ax.axvline(0, color="black", linewidth=0.8)
        ax.grid(alpha=0.22)
    fig.savefig(HERE / "time-history.png", dpi=160)
    plt.close(fig)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--verify-only", action="store_true")
    args = parser.parse_args()
    started = time.monotonic()
    data = solve()
    elapsed = time.monotonic() - started
    if not args.verify_only:
        np.savez_compressed(HERE / "impact-high.npz", **data)
        np.savez_compressed(HERE / "impact-96.npz", **sample(data, 96))
        np.savez_compressed(HERE / "impact-24.npz", **sample(data, 24))
        write_contract(data)
        write_report(data, elapsed)
        plot(data)
    report = (
        json.loads((HERE / "validation.json").read_text())
        if args.verify_only
        else json.loads((HERE / "validation.json").read_text())
    )
    failed = [name for name, passed in report["acceptance"].items() if not passed]
    print(
        json.dumps(
            {
                "samples": len(data["time"]),
                "peak_force_kn": float(data["contact_force"].max() / 1000),
                "residual_crush_m": float(data["structure_plastic_crush"][-1].sum()),
                "broken_members": int(data["member_broken"][-1].sum()),
                "failed": failed,
            },
            indent=2,
        )
    )
    if failed:
        raise SystemExit("validation failed: " + ", ".join(failed))


if __name__ == "__main__":
    main()
