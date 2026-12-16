#!/usr/bin/env python3
"""Re-solve shot 87 at 2,400 Hz and export a native 96 Hz damage track.

Vehicle motion comes from the audited planar solver used by the previous
round.  A reduced-order elastoplastic sheet-and-mount model turns the solved
contact force into persistent local damage.  This is a render driver, not a
certified crash reconstruction.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
import hashlib
import json
import math
from pathlib import Path
import sys
from typing import Any

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE_DIR = ROOT / "research/2026-12-16-contact/physics"
SOURCE_JSON = SOURCE_DIR / "shot-087-contact.json"
OUTPUT_JSON = HERE / "shot-087-96hz.json"
OUTPUT_NPZ = HERE / "deformation-96hz.npz"
SUMMARY_JSON = HERE / "summary.json"
sys.path.insert(0, str(SOURCE_DIR))
from solve import Instant, Result, build_case, rotation, solve, steering_command  # noqa: E402


INTEGRATION_HZ = 2400
OUTPUT_HZ = 96
OUTPUT_FRAMES = 632
SOURCE_HZ = 24
SOURCE_FRAMES = 158
MAIN_FRAME_OFFSET = 4602
SUBSTEPS = INTEGRATION_HZ // OUTPUT_HZ


def rounded(value: float) -> float:
    return round(float(value), 9)


def vector2(value: np.ndarray) -> dict[str, float]:
    return {"x": rounded(value[0]), "y": rounded(value[1])}


def vector3(value: np.ndarray) -> dict[str, float]:
    return {"x": rounded(value[0]), "y": rounded(value[1]), "z": rounded(value[2])}


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def axis_angle_matrix(value: np.ndarray) -> np.ndarray:
    angle = float(np.linalg.norm(value))
    if angle < 1.0e-12:
        return np.eye(3)
    axis = value / angle
    cross = np.array(
        ((0.0, -axis[2], axis[1]), (axis[2], 0.0, -axis[0]), (-axis[1], axis[0], 0.0)),
        dtype=np.float64,
    )
    return np.eye(3) + math.sin(angle) * cross + (1.0 - math.cos(angle)) * (cross @ cross)


def body_matrix(yaw_rad: float) -> np.ndarray:
    matrix = np.eye(3)
    matrix[:2, :2] = rotation(yaw_rad)
    return matrix


@dataclass(frozen=True)
class PanelConfig:
    vehicle: str
    component: str
    x_m: float
    inward: tuple[float, float, float]
    y_range_m: tuple[float, float]
    z_range_m: tuple[float, float]
    impact_z_m: float
    trim_size_m: tuple[float, float, float]
    mass_per_node_kg: float
    ground_stiffness_npm: float
    membrane_stiffness_npm: float
    damping_nsmpm: float
    yield_force_n: float
    hardening_npm: float
    trim_mass_kg: float
    trim_direct_share: float
    mount_stiffness_npm: float
    mount_damping_nsmpm: float
    mount_thresholds_n: tuple[float, float, float, float]


CONFIGS = (
    PanelConfig(
        vehicle="black_square_suv",
        component="right_front_corner_lamp",
        x_m=1.026,
        inward=(-1.0, 0.0, 0.0),
        y_range_m=(1.62, 2.30),
        z_range_m=(0.48, 1.20),
        impact_z_m=0.73,
        trim_size_m=(0.055, 0.29, 0.18),
        mass_per_node_kg=1.85,
        ground_stiffness_npm=165_000.0,
        membrane_stiffness_npm=72_000.0,
        damping_nsmpm=510.0,
        yield_force_n=720.0,
        hardening_npm=24_000.0,
        trim_mass_kg=1.70,
        trim_direct_share=0.25,
        mount_stiffness_npm=34_000.0,
        mount_damping_nsmpm=145.0,
        mount_thresholds_n=(720.0, 930.0, 1140.0, 1380.0),
    ),
    PanelConfig(
        vehicle="yellow_low_sports_car",
        component="left_rear_wheel_arch_trim",
        x_m=-0.946,
        inward=(1.0, 0.0, 0.0),
        y_range_m=(-2.03, -1.12),
        z_range_m=(0.27, 0.88),
        impact_z_m=0.48,
        trim_size_m=(0.045, 0.34, 0.14),
        mass_per_node_kg=1.35,
        ground_stiffness_npm=132_000.0,
        membrane_stiffness_npm=61_000.0,
        damping_nsmpm=430.0,
        yield_force_n=590.0,
        hardening_npm=19_000.0,
        trim_mass_kg=1.12,
        trim_direct_share=0.30,
        mount_stiffness_npm=28_000.0,
        mount_damping_nsmpm=118.0,
        mount_thresholds_n=(610.0, 790.0, 990.0, 1210.0),
    ),
)


class PanelDamage:
    """Scalar-normal sheet lattice with supports and a four-mount trim part."""

    rows = 9
    columns = 7

    def __init__(self, config: PanelConfig) -> None:
        self.config = config
        ys = np.linspace(*config.y_range_m, self.rows)
        zs = np.linspace(*config.z_range_m, self.columns)
        yy, zz = np.meshgrid(ys, zs, indexing="ij")
        self.rest = np.stack((np.full_like(yy, config.x_m), yy, zz), axis=-1).reshape(-1, 3)
        self.inward = np.asarray(config.inward, dtype=np.float64)
        self.displacement = np.zeros(len(self.rest), dtype=np.float64)
        self.velocity = np.zeros(len(self.rest), dtype=np.float64)
        self.plastic = np.zeros(len(self.rest), dtype=np.float64)
        self.fixed = np.zeros(len(self.rest), dtype=bool)
        grid = np.arange(len(self.rest)).reshape(self.rows, self.columns)
        self.fixed[grid[0, :]] = True
        self.fixed[grid[-1, :]] = True
        self.fixed[grid[:, 0]] = True
        self.fixed[grid[:, -1]] = True
        edges: list[tuple[int, int]] = []
        for row in range(self.rows):
            for column in range(self.columns):
                node = int(grid[row, column])
                if row + 1 < self.rows:
                    edges.append((node, int(grid[row + 1, column])))
                if column + 1 < self.columns:
                    edges.append((node, int(grid[row, column + 1])))
                if row + 1 < self.rows and column + 1 < self.columns:
                    edges.append((node, int(grid[row + 1, column + 1])))
                if row + 1 < self.rows and column:
                    edges.append((node, int(grid[row + 1, column - 1])))
        self.edges = np.asarray(edges, dtype=np.int32)

        contact_y = 0.5 * sum(config.y_range_m)
        distances = (self.rest[:, 1] - contact_y) ** 2 + (self.rest[:, 2] - config.impact_z_m) ** 2
        mount_ids: list[int] = []
        for node in np.argsort(distances):
            if self.fixed[node]:
                continue
            if all(
                abs(self.rest[node, 1] - self.rest[old, 1]) > 0.03
                or abs(self.rest[node, 2] - self.rest[old, 2]) > 0.03
                for old in mount_ids
            ):
                mount_ids.append(int(node))
            if len(mount_ids) == 4:
                break
        self.mount_node_ids = np.asarray(mount_ids, dtype=np.int32)
        self.trim_centre_rest = self.rest[self.mount_node_ids].mean(axis=0)
        self.mount_arms_rest = self.rest[self.mount_node_ids] - self.trim_centre_rest
        sx, sy, sz = config.trim_size_m
        self.trim_vertex_rest = np.array(
            (
                (-sx / 2, -sy / 2, -sz / 2), (-sx / 2, sy / 2, -sz / 2),
                (-sx / 2, -sy / 2, sz / 2), (-sx / 2, sy / 2, sz / 2),
                (sx / 2, -sy / 2, 0.0), (sx / 2, sy / 2, 0.0),
            ),
            dtype=np.float64,
        )
        self.trim_position = self.trim_centre_rest.copy()
        self.trim_velocity = np.zeros(3, dtype=np.float64)
        self.trim_rotation = np.zeros(3, dtype=np.float64)
        self.trim_angular_velocity = np.zeros(3, dtype=np.float64)
        self.detached = False
        self.trim_world_position = np.zeros(3, dtype=np.float64)
        self.trim_world_velocity = np.zeros(3, dtype=np.float64)
        self.trim_world_matrix = np.eye(3)
        self.trim_world_angular_velocity = np.zeros(3, dtype=np.float64)
        extent = np.maximum(np.asarray(config.trim_size_m), 0.04)
        self.trim_inertia = config.trim_mass_kg * np.array(
            (extent[1] ** 2 + extent[2] ** 2, extent[0] ** 2 + extent[2] ** 2, extent[0] ** 2 + extent[1] ** 2)
        ) / 12.0
        self.mount_intact = np.ones(4, dtype=bool)
        self.mount_peak_force = np.zeros(4, dtype=np.float64)
        self.mount_failure_time = np.full(4, np.nan, dtype=np.float64)
        self.first_yield_time = math.nan
        self.detach_time = math.nan
        self.absorbed_energy_j = 0.0

    def panel_positions(self) -> np.ndarray:
        return self.rest + self.displacement[:, None] * self.inward

    def trim_world_positions(self, vehicle_state: Any) -> np.ndarray:
        if self.detached:
            return self.trim_world_position + self.trim_vertex_rest @ self.trim_world_matrix.T
        matrix = body_matrix(vehicle_state.yaw_rad) @ axis_angle_matrix(self.trim_rotation)
        centre = np.r_[vehicle_state.position_m + rotation(vehicle_state.yaw_rad) @ self.trim_position[:2], self.trim_position[2]]
        return centre + self.trim_vertex_rest @ matrix.T

    def trim_world_transform(self, vehicle_state: Any) -> tuple[np.ndarray, np.ndarray]:
        if self.detached:
            return self.trim_world_position, self.trim_world_matrix
        matrix = body_matrix(vehicle_state.yaw_rad) @ axis_angle_matrix(self.trim_rotation)
        centre = np.r_[vehicle_state.position_m + rotation(vehicle_state.yaw_rad) @ self.trim_position[:2], self.trim_position[2]]
        return centre, matrix

    def _detach(self, time_s: float, vehicle_state: Any) -> None:
        body = body_matrix(vehicle_state.yaw_rad)
        arm_world = rotation(vehicle_state.yaw_rad) @ self.trim_position[:2]
        self.trim_world_position = np.r_[vehicle_state.position_m + arm_world, self.trim_position[2]]
        relative_local = self.trim_velocity.copy()
        # Once the mounts fail, collision with the remaining body prevents the
        # part from travelling farther inward.  No outward kick is invented.
        inward_speed = float(np.dot(relative_local, self.inward))
        if inward_speed > 0.0:
            relative_local -= inward_speed * self.inward
        rotational_velocity = vehicle_state.yaw_rate_radps * np.array((-arm_world[1], arm_world[0]))
        self.trim_world_velocity = np.r_[vehicle_state.velocity_mps + rotational_velocity + rotation(vehicle_state.yaw_rad) @ relative_local[:2], relative_local[2]]
        self.trim_world_matrix = body @ axis_angle_matrix(self.trim_rotation)
        self.trim_world_angular_velocity = body @ self.trim_angular_velocity + np.array((0.0, 0.0, vehicle_state.yaw_rate_radps))
        self.detached = True
        self.detach_time = time_s

    def _panel_forces(self, force_n: float, contact_y_m: float) -> np.ndarray:
        config = self.config
        force = np.zeros(len(self.rest), dtype=np.float64)
        trial = config.ground_stiffness_npm * (self.displacement - self.plastic)
        # Indentation is one-sided.  Rebound unloads the panel but cannot
        # reverse the accumulated permanent set.
        yielded = trial > config.yield_force_n
        if np.any(yielded):
            increment = (
                (trial[yielded] - config.yield_force_n)
                / (config.ground_stiffness_npm + config.hardening_npm)
            )
            self.plastic[yielded] += increment
            self.absorbed_energy_j += float(config.yield_force_n * np.abs(increment).sum())
        backing = config.ground_stiffness_npm * (self.displacement - self.plastic) + config.hardening_npm * self.plastic
        force -= backing + config.damping_nsmpm * self.velocity
        for first, second in self.edges:
            spring = config.membrane_stiffness_npm * (self.displacement[second] - self.displacement[first])
            force[first] += spring
            force[second] -= spring
        if force_n > 0.0:
            dy = (self.rest[:, 1] - contact_y_m) / 0.145
            dz = (self.rest[:, 2] - config.impact_z_m) / 0.125
            weights = np.exp(-0.5 * (dy * dy + dz * dz))
            weights[self.fixed] = 0.0
            weights /= max(float(weights.sum()), 1.0e-12)
            panel_share = 1.0 if self.detached else 1.0 - config.trim_direct_share
            force += force_n * panel_share * weights
        return force

    def step(self, time_s: float, dt: float, force_local_xy: np.ndarray, contact_local_xy: np.ndarray, vehicle_state: Any) -> None:
        config = self.config
        force_local = np.array((force_local_xy[0], force_local_xy[1], 0.0), dtype=np.float64)
        normal_force = max(float(np.dot(force_local, self.inward)), 0.0)
        panel_force = self._panel_forces(normal_force, float(contact_local_xy[1]))
        trim_force = np.zeros(3, dtype=np.float64)
        trim_torque = np.zeros(3, dtype=np.float64)
        if not self.detached:
            trim_matrix = axis_angle_matrix(self.trim_rotation)
            trim_force = normal_force * config.trim_direct_share * self.inward
            for index, node in enumerate(self.mount_node_ids):
                if not self.mount_intact[index]:
                    continue
                panel_point = self.rest[node] + self.inward * self.displacement[node]
                arm = trim_matrix @ self.mount_arms_rest[index]
                trim_point = self.trim_position + arm
                point_velocity = self.trim_velocity + np.cross(self.trim_angular_velocity, arm)
                panel_velocity = self.inward * self.velocity[node]
                mount_force = config.mount_stiffness_npm * (panel_point - trim_point) + config.mount_damping_nsmpm * (panel_velocity - point_velocity)
                magnitude = float(np.linalg.norm(mount_force))
                self.mount_peak_force[index] = max(self.mount_peak_force[index], magnitude)
                if magnitude > config.mount_thresholds_n[index]:
                    self.mount_intact[index] = False
                    self.mount_failure_time[index] = time_s
                    continue
                trim_force += mount_force
                trim_torque += np.cross(arm, mount_force)
                panel_force[node] -= float(np.dot(mount_force, self.inward))

        self.velocity += panel_force / config.mass_per_node_kg * dt
        self.displacement += self.velocity * dt
        self.displacement = np.maximum(self.displacement, -0.002)
        self.velocity[self.fixed] = 0.0
        self.displacement[self.fixed] = 0.0
        self.plastic[self.fixed] = 0.0
        if math.isnan(self.first_yield_time) and float(self.plastic.max()) > 1.0e-5:
            self.first_yield_time = time_s
        if not self.detached:
            self.trim_velocity += trim_force / config.trim_mass_kg * dt
            self.trim_position += self.trim_velocity * dt
            self.trim_angular_velocity += trim_torque / self.trim_inertia * dt
            self.trim_rotation += self.trim_angular_velocity * dt
            if not np.any(self.mount_intact):
                self._detach(time_s, vehicle_state)
        else:
            # After release there is no contact-force injection.  Only gravity,
            # quadratic air drag and collision constraints remain.
            world_force = np.array((0.0, 0.0, -config.trim_mass_kg * 9.81))
            world_force -= 0.58 * self.trim_world_velocity * np.linalg.norm(self.trim_world_velocity)
            self.trim_world_velocity += world_force / config.trim_mass_kg * dt
            self.trim_world_position += self.trim_world_velocity * dt
            self.trim_world_angular_velocity *= math.exp(-0.025 * dt / float(self.trim_inertia.mean()))
            spin = float(np.linalg.norm(self.trim_world_angular_velocity))
            if spin > 1.0e-12:
                self.trim_world_matrix = axis_angle_matrix(self.trim_world_angular_velocity * dt) @ self.trim_world_matrix

            # Keep the released component on the same side of the host body
            # until it clears the side plane.  This is a collision constraint,
            # not a force that makes it follow vehicle yaw.
            relative_world = self.trim_world_position[:2] - vehicle_state.position_m
            relative_local = rotation(vehicle_state.yaw_rad).T @ relative_world
            velocity_local = rotation(vehicle_state.yaw_rad).T @ (self.trim_world_velocity[:2] - vehicle_state.velocity_mps)
            vertices_world = self.trim_world_position + self.trim_vertex_rest @ self.trim_world_matrix.T
            vertices_local_xy = (vertices_world[:, :2] - vehicle_state.position_m) @ rotation(vehicle_state.yaw_rad)
            overlaps_side_height = float(vertices_world[:, 2].max()) > config.z_range_m[0] and float(vertices_world[:, 2].min()) < config.z_range_m[1]
            if overlaps_side_height and config.inward[0] < 0.0 and float(vertices_local_xy[:, 0].min()) < config.x_m:
                relative_local[0] += config.x_m - float(vertices_local_xy[:, 0].min())
                velocity_local[0] = max(velocity_local[0], 0.0)
            elif overlaps_side_height and config.inward[0] > 0.0 and float(vertices_local_xy[:, 0].max()) > config.x_m:
                relative_local[0] += config.x_m - float(vertices_local_xy[:, 0].max())
                velocity_local[0] = min(velocity_local[0], 0.0)
            self.trim_world_position[:2] = vehicle_state.position_m + rotation(vehicle_state.yaw_rad) @ relative_local
            self.trim_world_velocity[:2] = vehicle_state.velocity_mps + rotation(vehicle_state.yaw_rad) @ velocity_local

            vertices = self.trim_world_position + self.trim_vertex_rest @ self.trim_world_matrix.T
            ground_error = -float(vertices[:, 2].min())
            if ground_error > 0.0:
                self.trim_world_position[2] += ground_error
                if self.trim_world_velocity[2] < 0.0:
                    self.trim_world_velocity[2] *= -0.12
                    self.trim_world_velocity[:2] *= 0.72
                    self.trim_world_angular_velocity *= 0.72

    def summary(self) -> dict[str, Any]:
        return {
            "vehicle": self.config.vehicle,
            "component": self.config.component,
            "node_count": len(self.rest),
            "edge_count": len(self.edges),
            "fixed_support_nodes": np.flatnonzero(self.fixed).tolist(),
            "mount_node_ids": self.mount_node_ids.tolist(),
            "size_m": list(self.config.trim_size_m),
            "mount_failure_threshold_n": list(self.config.mount_thresholds_n),
            "mount_peak_force_n": [rounded(value) for value in self.mount_peak_force],
            "mount_failure_time_s": [None if math.isnan(value) else rounded(value) for value in self.mount_failure_time],
            "first_yield_time_s": None if math.isnan(self.first_yield_time) else rounded(self.first_yield_time),
            "detach_time_s": None if math.isnan(self.detach_time) else rounded(self.detach_time),
            "maximum_permanent_indentation_m": rounded(float(self.plastic.max())),
            "absorbed_energy_proxy_j": rounded(self.absorbed_energy_j),
        }


def vehicle_payload(vehicle: Any, state: Any, instant: Instant, tyre: np.ndarray) -> dict[str, Any]:
    local_velocity = rotation(state.yaw_rad).T @ state.velocity_mps
    return {
        "position_m": vector2(state.position_m),
        "velocity_mps": vector2(state.velocity_mps),
        "lateral_speed_mps": rounded(local_velocity[0]),
        "longitudinal_speed_mps": rounded(local_velocity[1]),
        "yaw_rad": rounded(state.yaw_rad),
        "yaw_rate_radps": rounded(state.yaw_rate_radps),
        "steering_rad": rounded(steering_command(vehicle, state, instant.time_s)),
        "wheel_lateral_force_n": {
            "front_left": rounded(tyre[0]), "front_right": rounded(tyre[1]),
            "rear_left": rounded(tyre[2]), "rear_right": rounded(tyre[3]),
        },
    }


def component_payload(panel: PanelDamage, vehicle_state: Any) -> dict[str, Any]:
    world_centre, world_matrix = panel.trim_world_transform(vehicle_state)
    local_xy = rotation(vehicle_state.yaw_rad).T @ (world_centre[:2] - vehicle_state.position_m)
    local_centre = np.r_[local_xy, world_centre[2]]
    return {
        "component": panel.config.component,
        "size_m": {"thickness": panel.config.trim_size_m[0], "length": panel.config.trim_size_m[1], "height": panel.config.trim_size_m[2]},
        "coordinate_space": "world",
        "detached": panel.detached,
        "intact_mounts": int(np.count_nonzero(panel.mount_intact)),
        "mount_intact": panel.mount_intact.tolist(),
        "local_centre_m": vector3(local_centre),
        "world_centre_m": vector3(world_centre),
        "world_rotation_matrix": [[rounded(value) for value in row] for row in world_matrix],
        "permanent_indentation_max_m": rounded(float(panel.plastic.max())),
        "absorbed_energy_proxy_j": rounded(panel.absorbed_energy_j),
    }


def grid_triangles(rows: int, columns: int) -> np.ndarray:
    triangles = []
    for row in range(rows - 1):
        for column in range(columns - 1):
            first = row * columns + column
            triangles.extend(((first, first + columns, first + 1), (first + 1, first + columns, first + columns + 1)))
    return np.asarray(triangles, dtype=np.int32)


def main() -> None:
    source = json.loads(SOURCE_JSON.read_text(encoding="utf-8"))
    integration_frames = (OUTPUT_FRAMES - 1) * SUBSTEPS + 1
    result: Result = solve(dt=1.0 / INTEGRATION_HZ, frames=integration_frames, fps=INTEGRATION_HZ)
    black_vehicle, yellow_vehicle, *_rest, contact_model = build_case()
    panels = {config.vehicle: PanelDamage(config) for config in CONFIGS}
    tracks: dict[str, dict[str, list[np.ndarray]]] = {
        name: {key: [] for key in ("panel", "plastic", "trim", "trim_rotation", "mount_intact")}
        for name in panels
    }
    frames: list[dict[str, Any]] = []
    prior_impulse = 0.0
    black_share = (1.0 / contact_model.black_member_stiffness_npm) / (
        1.0 / contact_model.black_member_stiffness_npm + 1.0 / contact_model.yellow_member_stiffness_npm
    )

    for step, instant in enumerate(result.samples):
        force_n = instant.normal_force_n
        black_force_world = -force_n * instant.contact_normal_world
        yellow_force_world = force_n * instant.contact_normal_world
        panels[black_vehicle.name].step(instant.time_s, 1.0 / INTEGRATION_HZ, rotation(instant.black.yaw_rad).T @ black_force_world, instant.black_contact_local_m, instant.black)
        panels[yellow_vehicle.name].step(instant.time_s, 1.0 / INTEGRATION_HZ, rotation(instant.yellow.yaw_rad).T @ yellow_force_world, instant.yellow_contact_local_m, instant.yellow)
        if step % SUBSTEPS:
            continue
        index = step // SUBSTEPS
        for name, panel in panels.items():
            tracks[name]["panel"].append(panel.panel_positions().astype(np.float32))
            tracks[name]["plastic"].append(panel.plastic.astype(np.float32).copy())
            vehicle_state = instant.black if name == black_vehicle.name else instant.yellow
            world_centre, world_matrix = panel.trim_world_transform(vehicle_state)
            tracks[name]["trim"].append(panel.trim_world_positions(vehicle_state).astype(np.float32))
            tracks[name]["trim_rotation"].append(world_matrix.astype(np.float32))
            tracks[name]["mount_intact"].append(panel.mount_intact.astype(np.uint8).copy())
        geometry = None
        if instant.contact_active:
            geometry = {
                "world_point_m": vector2(instant.contact_world_m),
                "normal_black_to_yellow": vector2(instant.contact_normal_world),
                "black_body_local_point_m": vector2(instant.black_contact_local_m),
                "yellow_body_local_point_m": vector2(instant.yellow_contact_local_m),
            }
        frame = {
            "frame": index,
            "frame_96hz": index,
            "source_frame_24hz": index // 4 if index % 4 == 0 else None,
            "main_timeline_frame": rounded(MAIN_FRAME_OFFSET + index / 4.0),
            "main_timeline_frame_96hz": MAIN_FRAME_OFFSET * 4 + index,
            "time_s": rounded(instant.time_s),
            "vehicles": {
                black_vehicle.name: vehicle_payload(black_vehicle, instant.black, instant, instant.black_tyre_n),
                yellow_vehicle.name: vehicle_payload(yellow_vehicle, instant.yellow, instant, instant.yellow_tyre_n),
            },
            "contact": {
                "active": instant.contact_active,
                "geometry": geometry,
                "centre_distance_m": rounded(instant.centre_distance_m),
                "penetration_m": rounded(instant.penetration_m),
                "elastic_crush_m": rounded(instant.elastic_crush_m),
                "permanent_crush_m": {
                    "total": rounded(instant.plastic_crush_m),
                    "black_suv": rounded(instant.plastic_crush_m * black_share),
                    "yellow_sports_car": rounded(instant.plastic_crush_m * (1.0 - black_share)),
                },
                "normal_force_n": rounded(force_n),
                "normal_impulse_this_frame_ns": rounded(max(instant.normal_impulse_ns - prior_impulse, 0.0)),
                "normal_impulse_accum_ns": rounded(instant.normal_impulse_ns),
                "plastic_work_proxy_j": rounded(instant.dissipated_j),
            },
            "damage_components": {
                black_vehicle.name: component_payload(panels[black_vehicle.name], instant.black),
                yellow_vehicle.name: component_payload(panels[yellow_vehicle.name], instant.yellow),
            },
        }
        frames.append(frame)
        prior_impulse = instant.normal_impulse_ns

    assert len(frames) == OUTPUT_FRAMES
    max_position_error = 0.0
    max_yaw_error = 0.0
    for index, low in enumerate(source["frames"]):
        high = frames[index * 4]
        for name in (black_vehicle.name, yellow_vehicle.name):
            for axis in ("x", "y"):
                max_position_error = max(max_position_error, abs(high["vehicles"][name]["position_m"][axis] - low["vehicles"][name]["position_m"][axis]))
            max_yaw_error = max(max_yaw_error, abs(high["vehicles"][name]["yaw_rad"] - low["vehicles"][name]["yaw_rad"]))

    first_contact_96 = next(frame["frame"] for frame in frames if frame["contact"]["active"])
    active_intervals: list[list[int]] = []
    for index, frame in enumerate(frames):
        if frame["contact"]["active"] and (not active_intervals or active_intervals[-1][1] != index - 1):
            active_intervals.append([index, index])
        elif frame["contact"]["active"]:
            active_intervals[-1][1] = index
    component_limits: dict[str, dict[str, float]] = {}
    for name in (black_vehicle.name, yellow_vehicle.name):
        trim = np.asarray(tracks[name]["trim"])
        centres = trim.mean(axis=1)
        body_xy = np.array(
            [
                (frame["vehicles"][name]["position_m"]["x"], frame["vehicles"][name]["position_m"]["y"])
                for frame in frames
            ]
        )
        relative_distance = np.linalg.norm(centres[:, :2] - body_xy, axis=1)
        detach_index = next((index for index, mount in enumerate(tracks[name]["mount_intact"]) if not np.any(mount)), 0)
        component_limits[name] = {
            "minimum_vertex_height_m": rounded(float(trim[:, :, 2].min())),
            "maximum_vertex_height_m": rounded(float(trim[:, :, 2].max())),
            "maximum_centre_distance_from_host_m": rounded(float(relative_distance.max())),
            "maximum_world_travel_after_detach_m": rounded(float(np.linalg.norm(centres[detach_index:] - centres[detach_index], axis=1).max())),
        }
    summary = {
        "frame_count": len(frames), "fps": OUTPUT_HZ,
        "media_duration_s": rounded(OUTPUT_FRAMES / OUTPUT_HZ),
        "last_sample_time_s": rounded((OUTPUT_FRAMES - 1) / OUTPUT_HZ),
        "integration_step_s": rounded(1.0 / INTEGRATION_HZ),
        "integration_samples": integration_frames,
        "source_24hz_sha256": sha256(SOURCE_JSON),
        "source_24hz_frames_aligned": SOURCE_FRAMES,
        "max_24hz_position_error_m": rounded(max_position_error),
        "max_24hz_yaw_error_rad": rounded(max_yaw_error),
        "first_active_sample_96hz": first_contact_96,
        "first_active_sample_24hz": source["summary"]["active_sample_frames"][0],
        "active_sample_intervals_96hz": active_intervals,
        "peak_contact_force_n": rounded(max(frame["contact"]["normal_force_n"] for frame in frames)),
        "components": {name: panel.summary() for name, panel in panels.items()},
        "component_motion_limits": component_limits,
    }
    payload = {
        "schema": "shot-087-native-96hz-damage-v1",
        "units": {"distance": "m", "time": "s", "angle": "rad", "force": "N", "impulse": "N*s"},
        "coordinates": {
            "world": "+X image-right, +Y initial vehicle-forward, +Z up",
            "body": "+x vehicle-right, +y vehicle-forward, +z up",
            "yaw": "positive counter-clockwise in world XY; from +Y it turns the nose toward -X",
        },
        "timing": {
            "integration_hz": INTEGRATION_HZ, "fps": OUTPUT_HZ, "frame_count": OUTPUT_FRAMES,
            "media_duration_s": rounded(OUTPUT_FRAMES / OUTPUT_HZ),
            "last_sample_time_s": rounded((OUTPUT_FRAMES - 1) / OUTPUT_HZ),
            "main_timeline_frame_offset_24hz": MAIN_FRAME_OFFSET,
        },
        "source_24hz": {
            "path": str(SOURCE_JSON.relative_to(ROOT)), "sha256": sha256(SOURCE_JSON),
            "alignment": "output frames 0,4,...,628 equal source frames 0,1,...,157",
        },
        "model": {
            "integration": "symplectic Euler at 2400 Hz",
            "damage": "scalar-normal elastoplastic sheet lattice with backed perimeter supports and four thresholded spring-damper trim mounts",
            "contact_height_assumption": "planar source has no Z contact coordinate; component-specific fixed heights are declared below",
            "component_config": [asdict(config) for config in CONFIGS],
            "dense_arrays": str(OUTPUT_NPZ.relative_to(ROOT)),
        },
        "summary": summary,
        "frames": frames,
    }
    OUTPUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    np.savez_compressed(
        OUTPUT_NPZ,
        black_panel=np.asarray(tracks[black_vehicle.name]["panel"]),
        black_plastic=np.asarray(tracks[black_vehicle.name]["plastic"]),
        black_trim=np.asarray(tracks[black_vehicle.name]["trim"]),
        black_trim_rotation_world=np.asarray(tracks[black_vehicle.name]["trim_rotation"]),
        black_mount_intact=np.asarray(tracks[black_vehicle.name]["mount_intact"]),
        yellow_panel=np.asarray(tracks[yellow_vehicle.name]["panel"]),
        yellow_plastic=np.asarray(tracks[yellow_vehicle.name]["plastic"]),
        yellow_trim=np.asarray(tracks[yellow_vehicle.name]["trim"]),
        yellow_trim_rotation_world=np.asarray(tracks[yellow_vehicle.name]["trim_rotation"]),
        yellow_mount_intact=np.asarray(tracks[yellow_vehicle.name]["mount_intact"]),
        black_panel_triangles=grid_triangles(PanelDamage.rows, PanelDamage.columns),
        yellow_panel_triangles=grid_triangles(PanelDamage.rows, PanelDamage.columns),
    )
    summary["output_json_sha256"] = sha256(OUTPUT_JSON)
    summary["output_npz_sha256"] = sha256(OUTPUT_NPZ)
    SUMMARY_JSON.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    validate(payload)
    print(json.dumps(summary, ensure_ascii=False, indent=2))


def validate(payload: dict[str, Any]) -> None:
    frames = payload["frames"]
    summary = payload["summary"]
    assert len(frames) == OUTPUT_FRAMES
    assert summary["max_24hz_position_error_m"] <= 2.0e-9
    assert summary["max_24hz_yaw_error_rad"] <= 2.0e-9
    assert summary["first_active_sample_96hz"] // 4 == summary["first_active_sample_24hz"]
    for component in summary["components"].values():
        assert component["maximum_permanent_indentation_m"] > 0.0
        assert component["absorbed_energy_proxy_j"] > 0.0
        assert component["first_yield_time_s"] is not None
        assert component["detach_time_s"] is not None
        assert all(value is not None for value in component["mount_failure_time_s"])
    for limits in summary["component_motion_limits"].values():
        assert limits["minimum_vertex_height_m"] >= -1.0e-6
        assert limits["maximum_vertex_height_m"] < 2.0
        # The host keeps travelling for more than five seconds after the trim
        # reaches the road, so host-relative distance can be large.  The part's
        # own post-release world travel is the relevant fly-away guard.
        assert limits["maximum_centre_distance_from_host_m"] < 180.0
        assert limits["maximum_world_travel_after_detach_m"] < 20.0
    with np.load(OUTPUT_NPZ) as dense:
        assert dense["black_panel"].shape == (OUTPUT_FRAMES, PanelDamage.rows * PanelDamage.columns, 3)
        assert dense["yellow_panel"].shape == (OUTPUT_FRAMES, PanelDamage.rows * PanelDamage.columns, 3)
        assert dense["black_trim"].shape == (OUTPUT_FRAMES, 6, 3)
        assert dense["yellow_trim"].shape == (OUTPUT_FRAMES, 6, 3)
        assert np.all(np.diff(dense["black_plastic"], axis=0) >= -1.0e-9)
        assert np.all(np.diff(dense["yellow_plastic"], axis=0) >= -1.0e-9)


if __name__ == "__main__":
    main()
