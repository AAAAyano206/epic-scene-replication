#!/usr/bin/env python3
"""Build a persistent reduced-order vehicle damage track from rigid-body motion.

The rigid-body solver owns vehicle motion and contact impulses.  This module
only solves deformation relative to the black vehicle, then advances released
parts and glass in world space.  It is a render driver, not a safety model.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
import json
import math
from pathlib import Path
from typing import Any, Iterable

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
DEFAULT_MOTION = HERE.parent / "physics/motion.npz"
DEFAULT_EVENTS = HERE.parent / "physics/events.json"
DEFAULT_OUTPUT = HERE / "damage-120hz.npz"
DEFAULT_MANIFEST = HERE / "manifest.json"
DEFAULT_EVENT_OUTPUT = HERE / "events.json"

VEHICLE_INDEX = 0
EXPECTED_FPS = 120
EXPECTED_FRAMES = 2150
SUBSTEPS = 6
LOCAL_SHELL_GAIN = 3.0
GRAVITY = np.array((0.0, 0.0, -9.81), dtype=np.float64)

# Locked with physics/solve.py.  Code 1 is ordinary tyre-road support, which
# belongs to the suspension model and must not be re-applied to the body cage.
CONTACT_KIND_NAMES = {
    0: "none",
    1: "tyre_road",
    2: "barrier_left_front_ramp",
    3: "barrier_left_front_wall",
    4: "ground_side",
    5: "ground_roof",
    6: "yellow_side",
}


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def record_path(path: Path) -> str:
    """Keep manifests reproducible without leaking an absolute scratch path."""
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return path.name


def normalise_rotation(matrix: np.ndarray) -> np.ndarray:
    """Project a nearly orthogonal local-to-world matrix onto SO(3)."""
    left, _, right = np.linalg.svd(matrix)
    result = left @ right
    if np.linalg.det(result) < 0.0:
        left[:, -1] *= -1.0
        result = left @ right
    return result


def axis_angle(vector: np.ndarray) -> np.ndarray:
    angle = float(np.linalg.norm(vector))
    if angle < 1.0e-12:
        return np.eye(3)
    axis = vector / angle
    cross = np.array(
        ((0.0, -axis[2], axis[1]), (axis[2], 0.0, -axis[0]), (-axis[1], axis[0], 0.0)),
        dtype=np.float64,
    )
    return np.eye(3) + math.sin(angle) * cross + (1.0 - math.cos(angle)) * (cross @ cross)


def body_to_world(local: np.ndarray, position: np.ndarray, rotation: np.ndarray) -> np.ndarray:
    return position + local @ rotation.T


def world_to_body(world: np.ndarray, position: np.ndarray, rotation: np.ndarray) -> np.ndarray:
    return (world - position) @ rotation


def interval_labels(events_path: Path, frames: int) -> list[list[str]]:
    labels: list[list[str]] = [[] for _ in range(frames)]
    if not events_path.is_file():
        return labels
    payload = json.loads(events_path.read_text(encoding="utf-8"))
    rows = payload.get("events", payload) if isinstance(payload, dict) else payload
    if isinstance(rows, dict):
        rows = [dict(name=name, **value) for name, value in rows.items()]
    for row in rows:
        if row.get("vehicle") not in (None, "black"):
            continue
        name = str(row.get("name", row.get("type", row.get("kind", "unknown"))))
        start = int(
            row.get(
                "start_frame",
                row.get("first_frame", row.get("start", row.get("frame", row.get("sample", 0)))),
            )
        )
        end = int(row.get("end_frame", row.get("last_frame", row.get("end", start))))
        # The event interface uses inclusive endpoints.
        for index in range(max(0, start), min(frames - 1, end) + 1):
            labels[index].append(name)
    return labels


def decode_kind(raw: np.ndarray | None, frame: int, vehicle: int, fallback: Iterable[str]) -> list[str]:
    names = list(fallback)
    if raw is None:
        return names
    value: Any
    if raw.ndim == 0:
        value = raw.item()
    elif raw.ndim == 1:
        value = raw[frame]
    else:
        value = raw[frame, min(vehicle, raw.shape[1] - 1)]
    if isinstance(value, bytes):
        value = value.decode("utf-8", errors="replace")
    if isinstance(value, np.generic):
        value = value.item()
    if isinstance(value, str):
        names.extend(part for part in value.replace("+", ",").split(",") if part and part != "none")
    elif isinstance(value, (int, np.integer)) and int(value):
        code = int(value)
        names.append(CONTACT_KIND_NAMES.get(code, f"contact_kind_{code}"))
    return list(dict.fromkeys(names))


def find_array(source: Any, *names: str) -> np.ndarray | None:
    for name in names:
        if name in source:
            return np.asarray(source[name])
    return None


def ensure_vector(array: np.ndarray | None, frames: int, vehicles: int = 3) -> np.ndarray:
    if array is None:
        return np.zeros((frames, vehicles, 3), dtype=np.float64)
    value = np.asarray(array, dtype=np.float64)
    if value.shape == (frames, 3):
        value = np.repeat(value[:, None, :], vehicles, axis=1)
    if value.shape == (frames, vehicles):
        value = np.repeat(value[:, :, None], 3, axis=2)
    if value.shape != (frames, vehicles, 3):
        raise ValueError(f"expected [{frames},{vehicles},3], received {value.shape}")
    return value


def contact_impulses(source: Any, fps: int, rotations: np.ndarray) -> np.ndarray:
    frames, vehicles = rotations.shape[:2]
    impulse = find_array(source, "contact_impulse", "contact_impulse_world")
    if impulse is not None:
        # V13's locked interface stores the already-integrated impulse for
        # each 120 Hz sample.  Prefer it over peak force divided by frame rate.
        return ensure_vector(impulse, frames, vehicles)
    force = find_array(source, "contact_force", "contact_force_world")
    normal = ensure_vector(find_array(source, "contact_normal", "contact_normal_world"), frames, vehicles)
    if force is not None:
        force = np.asarray(force, dtype=np.float64)
        if force.shape == (frames, vehicles):
            return force[:, :, None] * normal / fps
        return ensure_vector(force, frames, vehicles) / fps
    return np.zeros((frames, vehicles, 3), dtype=np.float64)


def fallback_local_point(kinds: Iterable[str]) -> np.ndarray:
    text = " ".join(kinds).lower()
    if "yellow" in text or "side" in text and "ground" not in text:
        return np.array((0.96, 1.78, 0.73))
    if "barrier" in text or "墩" in text:
        return np.array((-0.91, 1.93, 0.44))
    if "roof" in text or "车顶" in text:
        return np.array((0.0, 0.0, 1.84))
    if "slide" in text or "滑" in text:
        return np.array((0.0, -0.1, 0.16))
    return np.array((-0.92, 0.2, 0.76))


def make_cage() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    xs = np.linspace(-0.96, 0.96, 5)
    ys = np.linspace(-2.22, 2.22, 9)
    zs = np.linspace(0.28, 1.88, 5)
    rest = np.array([(x, y, z) for z in zs for y in ys for x in xs], dtype=np.float64)
    ids = np.arange(len(rest)).reshape(len(zs), len(ys), len(xs))
    edges: list[tuple[int, int]] = []
    for z in range(len(zs)):
        for y in range(len(ys)):
            for x in range(len(xs)):
                node = int(ids[z, y, x])
                if x + 1 < len(xs):
                    edges.append((node, int(ids[z, y, x + 1])))
                if y + 1 < len(ys):
                    edges.append((node, int(ids[z, y + 1, x])))
                if z + 1 < len(zs):
                    edges.append((node, int(ids[z + 1, y, x])))
    edges_array = np.asarray(edges, dtype=np.int32)
    rest_length = np.linalg.norm(rest[edges_array[:, 1]] - rest[edges_array[:, 0]], axis=1)
    # The longitudinal centre tunnel and lower rear frame remain comparatively
    # stiff.  They are supports, not immovable world anchors.
    frame_weight = np.where(
        (np.abs(rest[:, 0]) < 0.28) & (rest[:, 2] < 0.72), 2.8,
        np.where(rest[:, 2] < 0.42, 1.8, 1.0),
    )
    return rest, edges_array, rest_length, frame_weight


ZONE_NAMES = {
    0: "body_general",
    1: "right_front_corner",
    2: "left_front_corner",
    3: "roof_and_pillars",
    4: "left_sill",
    5: "front_structure",
}


def cage_zones(rest: np.ndarray) -> np.ndarray:
    zones = np.zeros(len(rest), dtype=np.uint8)
    zones[(rest[:, 1] > 1.20) & (rest[:, 0] > 0.25)] = 1
    zones[(rest[:, 1] > 1.20) & (rest[:, 0] < -0.25)] = 2
    zones[rest[:, 2] > 1.48] = 3
    zones[(rest[:, 0] < -0.72) & (rest[:, 2] < 0.76)] = 4
    zones[(rest[:, 1] > 1.72) & (rest[:, 2] < 1.32)] = 5
    return zones


@dataclass(frozen=True)
class GlassPanel:
    name: str
    corners: tuple[tuple[float, float, float], ...]
    fracture_impulse_ns: float
    release_impulse_ns: float
    release_events: tuple[str, ...]


GLASS = (
    GlassPanel("windscreen", ((-0.78, 0.78, 1.22), (0.78, 0.78, 1.22), (-0.69, 0.41, 1.77), (0.69, 0.41, 1.77)), 150.0, 620.0, ("barrier", "ground_roof")),
    GlassPanel("rear_window", ((-0.72, -1.55, 1.24), (0.72, -1.55, 1.24), (-0.67, -1.20, 1.73), (0.67, -1.20, 1.73)), 160.0, 520.0, ("ground_roof",)),
    GlassPanel("left_front_window", ((-0.96, 0.65, 1.14), (-0.96, -0.28, 1.14), (-0.86, 0.49, 1.73), (-0.86, -0.20, 1.73)), 105.0, 450.0, ("barrier", "ground_side", "ground_roof")),
    GlassPanel("right_front_window", ((0.96, 0.65, 1.14), (0.96, -0.28, 1.14), (0.86, 0.49, 1.73), (0.86, -0.20, 1.73)), 115.0, 380.0, ("yellow_side", "ground_side", "ground_roof")),
)


@dataclass(frozen=True)
class Component:
    identifier: str
    source: str
    centre: tuple[float, float, float]
    half_size: tuple[float, float, float]
    threshold_ns: float
    release_events: tuple[str, ...]


COMPONENTS = (
    Component("black-right-headlamp", "right_front_corner", (0.91, 2.07, 0.79), (0.08, 0.16, 0.17), 420.0, ("yellow_side", "ground_side")),
    Component("black-left-headlamp", "left_front_corner", (-0.91, 2.07, 0.79), (0.08, 0.16, 0.17), 380.0, ("barrier", "ground_side")),
    Component("black-front-bumper-left", "front_bumper", (-0.62, 2.22, 0.43), (0.31, 0.10, 0.13), 650.0, ("barrier", "ground_side")),
    Component("black-left-running-board", "left_sill", (-1.01, 0.05, 0.40), (0.07, 1.25, 0.08), 850.0, ("barrier", "ground_side")),
    Component("black-left-roof-rail", "roof_left", (-0.80, -0.10, 1.91), (0.055, 1.45, 0.05), 600.0, ("ground_roof",)),
    Component("black-right-mirror", "right_front_door", (1.06, 0.55, 1.28), (0.10, 0.16, 0.08), 420.0, ("yellow_side", "ground_side", "ground_roof")),
)


def box_vertices(centre: np.ndarray, half: np.ndarray) -> np.ndarray:
    return np.array(
        [centre + half * np.array((sx, sy, sz)) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)],
        dtype=np.float64,
    )


def shard_geometry() -> tuple[np.ndarray, list[dict[str, Any]]]:
    triangles: list[np.ndarray] = []
    metadata: list[dict[str, Any]] = []
    for panel_index, panel in enumerate(GLASS):
        corner = np.asarray(panel.corners, dtype=np.float64)
        # Four-by-three cells, each split with alternating diagonals.  A shard
        # is one triangle and therefore retains a stable source identity.
        for row in range(3):
            for column in range(4):
                u0, u1 = column / 4, (column + 1) / 4
                v0, v1 = row / 3, (row + 1) / 3
                def point(u: float, v: float) -> np.ndarray:
                    return (1 - u) * (1 - v) * corner[0] + u * (1 - v) * corner[1] + (1 - u) * v * corner[2] + u * v * corner[3]
                quad = (point(u0, v0), point(u1, v0), point(u0, v1), point(u1, v1))
                split = ((0, 1, 3), (0, 3, 2)) if (row + column) % 2 == 0 else ((0, 1, 2), (1, 3, 2))
                for indices in split:
                    identifier = f"glass-{panel.name}-{row:02d}-{column:02d}-{len(triangles) % 2}"
                    triangles.append(np.asarray([quad[index] for index in indices]))
                    metadata.append({"id": identifier, "source_component": panel.name, "panel_index": panel_index})
    return np.asarray(triangles), metadata


class DamageSolver:
    def __init__(self, frames: int, fps: int) -> None:
        self.frames = frames
        self.fps = fps
        self.dt = 1.0 / fps / SUBSTEPS
        self.rest, self.edges, self.edge_rest, self.frame_weight = make_cage()
        self.zones = cage_zones(self.rest)
        self.displacement = np.zeros_like(self.rest)
        self.velocity = np.zeros_like(self.rest)
        self.plastic = np.zeros_like(self.rest)
        self.plastic_limit = np.choose(
            self.zones,
            (0.20, 0.34, 0.36, 0.40, 0.27, 0.32),
        )
        self.damage = np.zeros(len(self.rest), dtype=np.float64)
        self.yield_weight = np.zeros(len(self.rest), dtype=np.float64)
        self.mass = 7.2
        self.edge_stiffness = 42_000.0
        self.anchor_stiffness = 67_000.0
        self.yield_extension = 0.008
        self.cage_track = np.empty((frames, len(self.rest), 3), dtype=np.float32)
        self.plastic_track = np.empty_like(self.cage_track)
        self.damage_track = np.empty((frames, len(self.rest)), dtype=np.float32)
        self.crack_track = np.zeros((frames, len(GLASS)), dtype=np.float32)
        self.crack = np.zeros(len(GLASS), dtype=np.float64)
        self.glass_load = np.zeros(len(GLASS), dtype=np.float64)
        self.absorbed_j = 0.0
        self.first_yield = -1

        shard_rest, self.shard_metadata = shard_geometry()
        self.shard_rest = shard_rest
        count = len(shard_rest)
        self.shard_centres = shard_rest.mean(axis=1)
        self.shard_relative = shard_rest - self.shard_centres[:, None, :]
        self.shard_released = np.zeros(count, dtype=bool)
        self.shard_release_frame = np.full(count, -1, dtype=np.int32)
        self.shard_world_position = np.zeros((count, 3), dtype=np.float64)
        self.shard_world_velocity = np.zeros((count, 3), dtype=np.float64)
        self.shard_world_rotation = np.repeat(np.eye(3)[None], count, axis=0)
        self.shard_world_omega = np.zeros((count, 3), dtype=np.float64)
        self.shard_vertices_world = np.empty((frames, count, 3, 3), dtype=np.float32)
        self.shard_active = np.zeros((frames, count), dtype=np.uint8)

        self.component_rest = np.asarray([box_vertices(np.asarray(c.centre), np.asarray(c.half_size)) for c in COMPONENTS])
        count = len(COMPONENTS)
        self.component_centres = np.asarray([c.centre for c in COMPONENTS], dtype=np.float64)
        self.component_relative = self.component_rest - self.component_centres[:, None, :]
        self.component_released = np.zeros(count, dtype=bool)
        self.component_release_frame = np.full(count, -1, dtype=np.int32)
        self.component_world_position = np.zeros((count, 3), dtype=np.float64)
        self.component_world_velocity = np.zeros((count, 3), dtype=np.float64)
        self.component_world_rotation = np.repeat(np.eye(3)[None], count, axis=0)
        self.component_world_omega = np.zeros((count, 3), dtype=np.float64)
        self.component_vertices_world = np.empty((frames, count, 8, 3), dtype=np.float32)
        self.component_active = np.ones((frames, count), dtype=np.uint8)
        self.component_load = np.zeros(count, dtype=np.float64)

    def nearest_cage_offset(self, points: np.ndarray) -> np.ndarray:
        distance = np.linalg.norm(points[:, None, :] - self.rest[None, :, :], axis=2)
        ids = np.argpartition(distance, 4, axis=1)[:, :4]
        d = np.take_along_axis(distance, ids, axis=1)
        weight = 1.0 / np.maximum(d, 0.035) ** 2
        weight /= weight.sum(axis=1, keepdims=True)
        return np.sum(self.displacement[ids] * weight[:, :, None], axis=1)

    def apply_impulse(
        self,
        impulse_local: np.ndarray,
        point_local: np.ndarray,
        kinds: list[str],
        frame: int,
        deformation_scale: float = 1.0,
    ) -> None:
        magnitude = float(np.linalg.norm(impulse_local))
        if magnitude < 1.0e-5:
            return
        radius = 0.52 if "slide" not in " ".join(kinds).lower() else 0.82
        distance = np.linalg.norm((self.rest - point_local) / np.array((radius, radius * 1.35, radius)), axis=1)
        weights = np.exp(-0.5 * distance * distance)
        weights /= max(float(weights.sum()), 1.0e-9)
        # Plastic flow is confined to the loaded neighbourhood.  Elastic
        # waves may traverse the cage, but they must not progressively crush
        # the opposite roof corner after the contact has ended.
        locality = weights / max(float(weights.max()), 1.0e-9)
        if deformation_scale > 0.02:
            self.yield_weight = np.maximum(
                self.yield_weight,
                locality * float(np.clip(deformation_scale, 0.0, 1.0)),
            )
        # Remove rigid-body share.  The deformation solver receives only the
        # local residual, while motion.npz already contains the body response.
        local = np.asarray(impulse_local, dtype=np.float64) * float(
            np.clip(deformation_scale, 0.0, 1.0)
        ) * LOCAL_SHELL_GAIN
        local -= 0.18 * np.dot(local, point_local / max(np.linalg.norm(point_local), 0.1)) * point_local / max(np.linalg.norm(point_local), 0.1)
        self.velocity += weights[:, None] * local[None, :] / self.mass

        text = " ".join(kinds).lower()
        for panel_index, panel in enumerate(GLASS):
            centre = np.asarray(panel.corners).mean(axis=0)
            proximity = math.exp(-0.5 * (float(np.linalg.norm(centre - point_local)) / 1.15) ** 2)
            load = magnitude * proximity * (1.35 if "roof" in text or "side" in text else 1.0)
            self.glass_load[panel_index] += load
            self.crack[panel_index] = max(
                self.crack[panel_index],
                1.0 - math.exp(-self.glass_load[panel_index] / panel.fracture_impulse_ns),
            )

        for index, component in enumerate(COMPONENTS):
            if self.component_released[index]:
                continue
            distance = float(np.linalg.norm(np.asarray(component.centre) - point_local))
            proximity = math.exp(-0.5 * (distance / 0.72) ** 2)
            if component.source in text or component.identifier.split("-")[1] in text:
                proximity = max(proximity, 0.84)
            self.component_load[index] += magnitude * proximity

    def evolve_cage(self) -> None:
        for _ in range(SUBSTEPS):
            current = self.rest + self.displacement
            first, second = self.edges[:, 0], self.edges[:, 1]
            delta = current[second] - current[first]
            length = np.linalg.norm(delta, axis=1)
            direction = delta / np.maximum(length[:, None], 1.0e-8)
            elastic = length - self.edge_rest
            edge_locality = np.maximum(self.yield_weight[first], self.yield_weight[second])
            yielded = (np.abs(elastic) > self.yield_extension) & (edge_locality > 0.035)
            if np.any(yielded):
                plastic_before = self.plastic.copy()
                amount = (
                    (np.abs(elastic[yielded]) - self.yield_extension)
                    * 0.055
                    * edge_locality[yielded]
                )
                signed = np.sign(elastic[yielded])[:, None] * amount[:, None] * direction[yielded]
                np.add.at(self.plastic, second[yielded], signed * 0.5)
                np.add.at(self.plastic, first[yielded], -signed * 0.5)
                plastic_length = np.linalg.norm(self.plastic, axis=1)
                limited = plastic_length > self.plastic_limit
                self.plastic[limited] *= (self.plastic_limit[limited] / plastic_length[limited])[:, None]
                actual_increment = np.linalg.norm(self.plastic - plastic_before, axis=1)
                self.absorbed_j += float((actual_increment * 13_500.0).sum())
                self.damage[first[yielded]] = np.maximum(self.damage[first[yielded]], np.clip(amount / 0.028, 0, 1))
                self.damage[second[yielded]] = np.maximum(self.damage[second[yielded]], np.clip(amount / 0.028, 0, 1))
            force = np.zeros_like(current)
            spring = self.edge_stiffness * elastic[:, None] * direction
            np.add.at(force, first, spring)
            np.add.at(force, second, -spring)
            force -= self.anchor_stiffness * self.frame_weight[:, None] * (self.displacement - self.plastic)
            force -= 720.0 * self.velocity
            self.velocity += force / self.mass * self.dt
            self.displacement += self.velocity * self.dt
            length = np.linalg.norm(self.displacement, axis=1)
            excessive = length > 0.48
            self.displacement[excessive] *= (0.48 / length[excessive])[:, None]
        self.yield_weight *= 0.28

    def release_shards(self, frame: int, kinds: list[str], position: np.ndarray, rotation: np.ndarray, linear: np.ndarray, angular: np.ndarray) -> None:
        text = " ".join(kinds).lower()
        for panel_index, panel in enumerate(GLASS):
            if not any(event in text for event in panel.release_events):
                continue
            panel_ids = [i for i, item in enumerate(self.shard_metadata) if item["panel_index"] == panel_index]
            # A cracked panel retains some laminated triangles.  Roof contact
            # releases more than a side scrape and the decision remains fixed.
            release_fraction = np.clip(
                (self.glass_load[panel_index] - panel.release_impulse_ns) / (2.0 * panel.release_impulse_ns),
                0.0,
                0.78,
            )
            if "roof" in text and panel.name in ("windscreen", "rear_window"):
                release_fraction = max(release_fraction, 0.64)
            count = int(round(release_fraction * len(panel_ids)))
            for shard in panel_ids[:count]:
                if self.shard_released[shard]:
                    continue
                local = self.shard_centres[shard] + self.nearest_cage_offset(self.shard_centres[shard : shard + 1])[0]
                arm_world = rotation @ local
                self.shard_world_position[shard] = position + arm_world
                initial_vertices = (
                    self.shard_world_position[shard]
                    + self.shard_relative[shard] @ rotation.T
                )
                below_ground = float(initial_vertices[:, 2].min())
                if below_ground < 0.0:
                    self.shard_world_position[shard, 2] -= below_ground
                self.shard_world_velocity[shard] = linear + np.cross(angular, arm_world)
                # A small deterministic separation velocity prevents exact
                # coplanar shards without inventing an explosive impulse.
                outward = rotation @ np.array((0.18 * math.sin(shard * 2.17), 0.05 * math.cos(shard), 0.12))
                self.shard_world_velocity[shard] += outward
                self.shard_world_rotation[shard] = rotation.copy()
                self.shard_world_omega[shard] = np.array((1.2 + shard % 3, -0.7 + 0.2 * shard % 5, 1.9 - 0.1 * shard % 7))
                self.shard_released[shard] = True
                self.shard_release_frame[shard] = frame

    def release_components(self, frame: int, kinds: list[str], position: np.ndarray, rotation: np.ndarray, linear: np.ndarray, angular: np.ndarray) -> None:
        text = " ".join(kinds).lower()
        for index, component in enumerate(COMPONENTS):
            if self.component_released[index]:
                continue
            if not any(event in text for event in component.release_events):
                continue
            multiplier = 1.0
            if "barrier" in text and ("left" in component.identifier or "bumper" in component.identifier):
                multiplier = 1.65
            if "roof" in text and "roof" in component.identifier:
                multiplier = 1.75
            if self.component_load[index] * multiplier < component.threshold_ns:
                continue
            local = self.component_centres[index] + self.nearest_cage_offset(self.component_centres[index : index + 1])[0]
            arm_world = rotation @ local
            self.component_world_position[index] = position + arm_world
            initial_vertices = (
                self.component_world_position[index]
                + self.component_relative[index] @ rotation.T
            )
            below_ground = float(initial_vertices[:, 2].min())
            if below_ground < 0.0:
                self.component_world_position[index, 2] -= below_ground
            self.component_world_velocity[index] = linear + np.cross(angular, arm_world)
            self.component_world_rotation[index] = rotation.copy()
            self.component_world_omega[index] = np.array((1.4 + index * 0.2, -0.8 + index * 0.15, 1.1 - index * 0.08))
            self.component_released[index] = True
            self.component_release_frame[index] = frame

    @staticmethod
    def integrate_free(
        position: np.ndarray,
        velocity: np.ndarray,
        rotation: np.ndarray,
        omega: np.ndarray,
        relative: np.ndarray,
        dt: float,
        restitution: float,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        speed = np.linalg.norm(velocity, axis=1)
        velocity += (GRAVITY[None, :] - 0.008 * velocity * speed[:, None]) * dt
        position += velocity * dt
        for index in range(len(position)):
            rotation[index] = normalise_rotation(axis_angle(omega[index] * dt) @ rotation[index])
            vertices = position[index] + relative[index] @ rotation[index].T
            below = float(vertices[:, 2].min())
            if below < 0.0:
                position[index, 2] -= below
                if velocity[index, 2] < 0.0:
                    velocity[index, 2] *= -restitution
                    velocity[index, :2] *= 0.64
                    omega[index] *= 0.68
            if speed[index] < 0.08 and position[index, 2] < 0.08:
                velocity[index] *= 0.82
        return position, velocity, rotation, omega

    def record_world_geometry(self, frame: int, position: np.ndarray, rotation: np.ndarray, linear: np.ndarray, angular: np.ndarray, kinds: list[str]) -> None:
        self.release_shards(frame, kinds, position, rotation, linear, angular)
        self.release_components(frame, kinds, position, rotation, linear, angular)

        attached_offset = self.nearest_cage_offset(self.shard_centres)
        for shard in range(len(self.shard_rest)):
            if self.shard_released[shard]:
                self.shard_vertices_world[frame, shard] = self.shard_world_position[shard] + self.shard_relative[shard] @ self.shard_world_rotation[shard].T
                self.shard_active[frame, shard] = 1
            else:
                local = self.shard_rest[shard] + attached_offset[shard]
                self.shard_vertices_world[frame, shard] = body_to_world(local, position, rotation)
                self.shard_active[frame, shard] = 0

        attached_offset = self.nearest_cage_offset(self.component_centres)
        for index in range(len(COMPONENTS)):
            if self.component_released[index]:
                self.component_vertices_world[frame, index] = self.component_world_position[index] + self.component_relative[index] @ self.component_world_rotation[index].T
                self.component_active[frame, index] = 2
            else:
                local = self.component_rest[index] + attached_offset[index]
                self.component_vertices_world[frame, index] = body_to_world(local, position, rotation)
                self.component_active[frame, index] = 1

        released = self.shard_released
        if np.any(released):
            values = self.integrate_free(
                self.shard_world_position[released], self.shard_world_velocity[released],
                self.shard_world_rotation[released], self.shard_world_omega[released],
                self.shard_relative[released], 1.0 / self.fps, 0.12,
            )
            self.shard_world_position[released], self.shard_world_velocity[released], self.shard_world_rotation[released], self.shard_world_omega[released] = values
        released = self.component_released
        if np.any(released):
            values = self.integrate_free(
                self.component_world_position[released], self.component_world_velocity[released],
                self.component_world_rotation[released], self.component_world_omega[released],
                self.component_relative[released], 1.0 / self.fps, 0.09,
            )
            self.component_world_position[released], self.component_world_velocity[released], self.component_world_rotation[released], self.component_world_omega[released] = values


def build_structure(
    motion_path: Path,
    events_path: Path,
    output_path: Path,
    manifest_path: Path,
    require_task_shape: bool = True,
    event_output_path: Path | None = None,
) -> dict[str, Any]:
    with np.load(motion_path, allow_pickle=False) as source:
        position = np.asarray(source["pos"], dtype=np.float64)
        rotation = np.asarray(source["rot"], dtype=np.float64)
        frames, vehicles = position.shape[:2]
        fps_raw = np.asarray(source["fps"]).reshape(-1)
        fps = int(fps_raw[0])
        if require_task_shape and (frames != EXPECTED_FRAMES or fps != EXPECTED_FPS):
            raise ValueError(f"task requires {EXPECTED_FRAMES} frames at {EXPECTED_FPS} Hz, received {frames} at {fps}")
        if position.shape != (frames, 3, 3) or rotation.shape != (frames, 3, 3, 3):
            raise ValueError("motion arrays do not use the locked [frame,vehicle,...] contract")
        linear = ensure_vector(find_array(source, "lin_vel", "linear_velocity"), frames, vehicles)
        angular = ensure_vector(find_array(source, "ang_vel", "angular_velocity"), frames, vehicles)
        point = ensure_vector(find_array(source, "contact_point", "contact_point_world"), frames, vehicles)
        normal = ensure_vector(find_array(source, "contact_normal", "contact_normal_world"), frames, vehicles)
        impulses = contact_impulses(source, fps, rotation)
        raw_kind = find_array(source, "contact_kind")

        labels = interval_labels(events_path, frames)
        solver = DamageSolver(frames, fps)
        cumulative_impulse = np.zeros(3, dtype=np.float64)
        event_stats: dict[str, dict[str, float | int]] = {}
        for frame in range(frames):
            rot = normalise_rotation(rotation[frame, VEHICLE_INDEX])
            pos = position[frame, VEHICLE_INDEX]
            kinds = decode_kind(raw_kind, frame, VEHICLE_INDEX, labels[frame])
            impulse_world = impulses[frame, VEHICLE_INDEX]
            if not np.all(np.isfinite(impulse_world)):
                raise ValueError(f"non-finite contact impulse at frame {frame}")
            if float(np.linalg.norm(point[frame, VEHICLE_INDEX])) > 1.0e-8:
                contact_local = world_to_body(point[frame, VEHICLE_INDEX], pos, rot)
            else:
                contact_local = fallback_local_point(kinds)
            impulse_local = rot.T @ impulse_world
            normal_world = normal[frame, VEHICLE_INDEX]
            normal_length = float(np.linalg.norm(normal_world))
            if normal_length > 1.0e-8 and float(np.linalg.norm(point[frame, VEHICLE_INDEX])) > 1.0e-8:
                normal_world = normal_world / normal_length
                centre_world = pos + rot @ np.array((0.0, 0.0, 0.79))
                point_velocity = (
                    linear[frame, VEHICLE_INDEX]
                    + np.cross(
                        angular[frame, VEHICLE_INDEX],
                        point[frame, VEHICLE_INDEX] - centre_world,
                    )
                )
                closing_speed = max(0.0, -float(np.dot(point_velocity, normal_world)))
                deformation_scale = float(np.clip(closing_speed / 2.0, 0.0, 1.0))
            else:
                # Synthetic fixtures and older motion tracks do not always
                # provide a normal.  Their nonzero impulse remains usable.
                deformation_scale = 1.0
            # Ordinary tyre support is already consumed by the rigid body and
            # suspension.  Injecting it again would slowly crush the shell on
            # an undamaged straight road.  Ramp, wall, side and roof contacts
            # remain structural loads.
            structural_contact = not (
                "tyre_road" in kinds
                and not any(name in kinds for name in ("yellow_side", "barrier_left_front_ramp"))
            )
            if structural_contact:
                solver.apply_impulse(
                    impulse_local,
                    contact_local,
                    kinds,
                    frame,
                    deformation_scale,
                )
            solver.evolve_cage()
            solver.crack_track[frame] = solver.crack
            solver.cage_track[frame] = solver.displacement
            solver.plastic_track[frame] = solver.plastic
            solver.damage_track[frame] = solver.damage
            solver.record_world_geometry(frame, pos, rot, linear[frame, VEHICLE_INDEX], angular[frame, VEHICLE_INDEX], kinds)
            cumulative_impulse += np.abs(impulse_local)
            if solver.first_yield < 0 and float(np.linalg.norm(solver.plastic, axis=1).max()) > 1.0e-5:
                solver.first_yield = frame
            for name in kinds:
                stat = event_stats.setdefault(name, {"first_frame": frame, "last_frame": frame, "impulse_ns": 0.0})
                stat["last_frame"] = frame
                stat["impulse_ns"] = float(stat["impulse_ns"]) + float(np.linalg.norm(impulse_world))

    output_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output_path,
        fps=np.array(fps, dtype=np.int32),
        frames=np.array(frames, dtype=np.int32),
        cage_rest_local=solver.rest.astype(np.float32),
        cage_edges=solver.edges,
        cage_zone=solver.zones,
        cage_displacement_local=solver.cage_track,
        cage_plastic_local=solver.plastic_track,
        cage_damage=solver.damage_track,
        glass_crack=solver.crack_track,
        glass_shard_vertices_world=solver.shard_vertices_world,
        glass_shard_released=solver.shard_active,
        glass_shard_release_frame=solver.shard_release_frame,
        component_vertices_world=solver.component_vertices_world,
        component_state=solver.component_active,
        component_release_frame=solver.component_release_frame,
    )
    shard_records = []
    for index, item in enumerate(solver.shard_metadata):
        shard_records.append({**item, "index": index, "release_frame": int(solver.shard_release_frame[index])})
    component_records = [
        {"index": index, "id": value.identifier, "source_component": value.source, "release_frame": int(solver.component_release_frame[index]), "threshold_ns": value.threshold_ns, "release_events": list(value.release_events)}
        for index, value in enumerate(COMPONENTS)
    ]
    released_shards = int(np.count_nonzero(solver.shard_release_frame >= 0))
    released_components = int(np.count_nonzero(solver.component_release_frame >= 0))
    maximum = np.linalg.norm(solver.cage_track, axis=2).max(axis=0)
    released_shard_heights = solver.shard_vertices_world[..., 2][solver.shard_active.astype(bool)]
    released_component_heights = solver.component_vertices_world[..., 2][solver.component_active == 2]
    minimum_fragment_height = min(
        float(released_shard_heights.min()) if released_shard_heights.size else math.inf,
        float(released_component_heights.min()) if released_component_heights.size else math.inf,
    )
    structure_events: list[dict[str, Any]] = []
    if solver.first_yield >= 0:
        structure_events.append(
            {
                "type": "first_permanent_yield",
                "sample": solver.first_yield,
                "time_s": solver.first_yield / fps,
                "vehicle": "black",
            }
        )
    for panel_index, panel in enumerate(GLASS):
        panel_frames = solver.shard_release_frame[
            np.asarray([row["panel_index"] == panel_index for row in solver.shard_metadata])
        ]
        panel_frames = panel_frames[panel_frames >= 0]
        if panel_frames.size:
            first = int(panel_frames.min())
            structure_events.append(
                {
                    "type": "window_failure",
                    "sample": first,
                    "time_s": first / fps,
                    "vehicle": "black",
                    "source_component": panel.name,
                    "released_shards": int(panel_frames.size),
                    "last_release_sample": int(panel_frames.max()),
                }
            )
    for index, component in enumerate(COMPONENTS):
        release = int(solver.component_release_frame[index])
        if release >= 0:
            structure_events.append(
                {
                    "type": "component_detach",
                    "sample": release,
                    "time_s": release / fps,
                    "vehicle": "black",
                    "component": component.identifier,
                    "source_component": component.source,
                }
            )
    structure_events.sort(key=lambda row: (row["sample"], row["type"], row.get("source_component", "")))
    event_output_record: dict[str, str] = {}
    if event_output_path is not None:
        event_output_path.parent.mkdir(parents=True, exist_ok=True)
        event_payload = {
            "schema": "runout-structure-events-v1",
            "fps": fps,
            "frames": frames,
            "source_motion_sha256": sha256(motion_path),
            "events": structure_events,
        }
        event_output_path.write_text(
            json.dumps(event_payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        event_output_record = {
            "events": record_path(event_output_path),
            "events_sha256": sha256(event_output_path),
        }
    manifest: dict[str, Any] = {
        "schema": "runout-structure-damage-v1",
        "coordinates": {"body": "+x right, +y forward, +z up; z=0 road", "world": "inherited from motion.npz", "rotation": "local-to-world column matrix"},
        "timing": {"fps": fps, "frames": frames, "duration_s": frames / fps, "integration_substeps_per_frame": SUBSTEPS},
        "inputs": {"motion": record_path(motion_path), "motion_sha256": sha256(motion_path), "events": record_path(events_path)},
        "outputs": {"dense": record_path(output_path), "dense_sha256": sha256(output_path), **event_output_record},
        "model": {
            "kind": "reduced-order elastoplastic body cage with explicit laminated-glass triangles and rigid detachable trim",
            "cage_nodes": len(solver.rest), "cage_edges": len(solver.edges), "glass_shards": len(solver.shard_metadata), "components": len(COMPONENTS),
            "local_shell_gain": LOCAL_SHELL_GAIN,
            "cage_zone_names": {str(key): value for key, value in ZONE_NAMES.items()},
            "note": "render-continuity model; not finite-element crash analysis or a vehicle-safety result",
        },
        "summary": {
            "first_yield_frame": solver.first_yield,
            "maximum_node_displacement_m": float(maximum.max()),
            "maximum_permanent_set_m": float(np.linalg.norm(solver.plastic_track, axis=2).max()),
            "absorbed_energy_proxy_j": solver.absorbed_j,
            "released_glass_shards": released_shards,
            "released_components": released_components,
            "minimum_fragment_vertex_height_m": minimum_fragment_height,
            "maximum_crack": float(solver.crack_track.max()),
        },
        "events": event_stats,
        "glass_shards": shard_records,
        "glass_panels": [
            {"index": index, "id": panel.name, "fracture_impulse_ns": panel.fracture_impulse_ns, "release_impulse_ns": panel.release_impulse_ns, "release_events": list(panel.release_events)}
            for index, panel in enumerate(GLASS)
        ],
        "components": component_records,
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--motion", type=Path, default=DEFAULT_MOTION)
    parser.add_argument("--events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--event-output", type=Path, default=DEFAULT_EVENT_OUTPUT)
    parser.add_argument("--allow-other-shape", action="store_true", help="only for deterministic unit fixtures")
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    result = build_structure(
        arguments.motion,
        arguments.events,
        arguments.output,
        arguments.manifest,
        not arguments.allow_other_shape,
        arguments.event_output,
    )
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
