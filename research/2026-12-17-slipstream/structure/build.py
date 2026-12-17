#!/usr/bin/env python3
"""Build V15 coupled body and physically traceable automotive glass tracks.

The dynamics solver owns the black vehicle rigid body and the coupled body
cage.  This module does not deform the cage a second time.  It skins retained
glass and attached trim to that cage, then advances released tempered-glass
cells and trim as world-space rigid bodies.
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
import sys
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
from support import contact as support_contact
ROOT = HERE.parents[2]
DEFAULT_MOTION = HERE.parent / "physics/motion.npz"
DEFAULT_EVENTS = HERE.parent / "physics/events.json"
V13_MOTION = ROOT / "research/2026-12-16-runout/physics/motion.npz"
V13_EVENTS = ROOT / "research/2026-12-16-runout/physics/events.json"
V13_DAMAGE = ROOT / "research/2026-12-16-runout/structure/damage-120hz.npz"
DEFAULT_OUTPUT = HERE / "glass-120hz.npz"
DEFAULT_MANIFEST = HERE / "manifest.json"
DEFAULT_EVENT_OUTPUT = HERE / "events.json"
DEFAULT_GLASS_SURFACES = HERE.parent / "asset/outputs/black-suv/glass-surfaces.json"
DEFAULT_ASSET_MESH = HERE.parent / "asset/outputs/black-suv/render-mesh.npz"

EXPECTED_FPS = 120
EXPECTED_FRAMES = 2150
VEHICLE_INDEX = 0
GRAVITY = np.array((0.0, 0.0, -9.81), dtype=np.float64)
SIDE_THICKNESS_M = 0.0045
LAMINATED_THICKNESS_M = 0.0065
MAX_CELL_VERTICES_2D = 8
MAX_PIECE_VERTICES = 2 * MAX_CELL_VERTICES_2D
MAX_PIECE_FACES = 4 * MAX_CELL_VERTICES_2D - 4
CRACK_SEGMENTS = 96
MICRO_SHARDS_PER_CELL = 104
MICRO_MAX_DELAY_FRAMES = 17

CONTACT_KIND_NAMES = {
    0: "none",
    1: "tyre_road",
    2: "barrier_left_front",
    3: "barrier_wall",
    4: "ground_side",
    5: "ground_roof",
    6: "yellow_side",
}


@dataclass(frozen=True)
class Panel:
    name: str
    corners: tuple[tuple[float, float, float], ...]
    laminated: bool
    fracture_ns: float
    release_events: tuple[str, ...]


PANELS = (
    Panel("windscreen", ((-0.78, 0.74, 1.18), (0.78, 0.74, 1.18), (-0.72, 0.51, 1.78), (0.72, 0.51, 1.78)), True, 165.0, ()),
    Panel("rear_window", ((-0.70, -2.155, 1.24), (0.70, -2.155, 1.24), (-0.66, -2.145, 1.73), (0.66, -2.145, 1.73)), True, 190.0, ()),
    Panel("left_front_window", ((-0.915, 0.60, 1.22), (-0.915, -0.10, 1.22), (-0.915, 0.52, 1.74), (-0.915, -0.08, 1.74)), False, 115.0, ("barrier", "ground_side", "ground_roof")),
    Panel("left_rear_window", ((-0.915, -0.20, 1.22), (-0.915, -1.18, 1.22), (-0.915, -0.22, 1.74), (-0.915, -1.12, 1.74)), False, 132.0, ("barrier", "ground_side", "ground_roof")),
    Panel("right_front_window", ((0.915, -0.10, 1.22), (0.915, 0.60, 1.22), (0.915, -0.08, 1.74), (0.915, 0.52, 1.74)), False, 125.0, ("yellow_side", "ground_side", "ground_roof")),
    Panel("right_rear_window", ((0.915, -1.18, 1.22), (0.915, -0.20, 1.22), (0.915, -1.12, 1.74), (0.915, -0.22, 1.74)), False, 140.0, ("yellow_side", "ground_side", "ground_roof")),
)

ASSET_PANEL_NAMES = (
    "windshield",
    "rear_window",
    "side_front_left",
    "side_rear_left",
    "side_front_right",
    "side_rear_right",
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
    Component("black-left-running-board", "left_sill", (-1.01, 0.05, 0.40), (0.045, 0.945, 0.047), 850.0, ("barrier", "ground_side")),
    Component("black-left-roof-rail", "roof_left", (-0.80, -0.10, 1.91), (0.055, 1.45, 0.05), 600.0, ("ground_roof",)),
    Component("black-right-mirror", "right_front_door", (1.06, 0.55, 1.28), (0.10, 0.16, 0.08), 420.0, ("yellow_side", "ground_side", "ground_roof")),
)


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def record_path(path: Path) -> str:
    try:
        return str(path.resolve().relative_to(ROOT.resolve()))
    except ValueError:
        return path.name


def validate_asset_surfaces(path: Path) -> tuple[list[int], str]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("surface_id") != 2:
        raise ValueError("asset glass surfaces must use surface_id=2")
    surfaces = payload["surfaces"]
    part_ids: list[int] = []
    for panel, asset_name in zip(PANELS, ASSET_PANEL_NAMES):
        row = surfaces[asset_name]
        corners = row["corners"]
        asset_corners = np.asarray(
            [corners[name] for name in ("bottom_left", "bottom_right", "top_left", "top_right")],
            dtype=np.float64,
        )
        if not np.allclose(asset_corners, np.asarray(panel.corners), atol=1.0e-7):
            raise ValueError(f"structure panel {panel.name} does not match asset {asset_name}")
        if row.get("surface_id") != 2:
            raise ValueError(f"asset panel {asset_name} changed surface id")
        part_ids.append(int(row["part_id"]))
    return part_ids, sha256(path)


def normalise_rotation(matrix: np.ndarray) -> np.ndarray:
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


def panel_point(panel: Panel, u: float | np.ndarray, v: float | np.ndarray) -> np.ndarray:
    corner = np.asarray(panel.corners, dtype=np.float64)
    u_value = np.asarray(u)[..., None]
    v_value = np.asarray(v)[..., None]
    return (
        (1.0 - u_value) * (1.0 - v_value) * corner[0]
        + u_value * (1.0 - v_value) * corner[1]
        + (1.0 - u_value) * v_value * corner[2]
        + u_value * v_value * corner[3]
    )


def panel_normal(panel: Panel, u: float, v: float) -> np.ndarray:
    epsilon = 1.0e-4
    tangent_u = panel_point(panel, min(1.0, u + epsilon), v) - panel_point(panel, max(0.0, u - epsilon), v)
    tangent_v = panel_point(panel, u, min(1.0, v + epsilon)) - panel_point(panel, u, max(0.0, v - epsilon))
    normal = np.cross(tangent_u, tangent_v)
    normal /= max(float(np.linalg.norm(normal)), 1.0e-9)
    return normal


def project_panel_uv(panel: Panel, point: np.ndarray) -> np.ndarray:
    coordinates = np.linspace(0.0, 1.0, 25)
    uu, vv = np.meshgrid(coordinates, coordinates)
    samples = panel_point(panel, uu.ravel(), vv.ravel())
    best = int(np.argmin(np.linalg.norm(samples - point, axis=1)))
    return np.array((uu.ravel()[best], vv.ravel()[best]), dtype=np.float64)


def project_panel_uv_exact(panel: Panel, point: np.ndarray) -> np.ndarray:
    """Project a point to the bilinear pane with a coarse start and Newton steps."""
    uv = project_panel_uv(panel, point)
    corners = np.asarray(panel.corners, dtype=np.float64)
    for _ in range(8):
        u_value, v_value = uv
        current = panel_point(panel, u_value, v_value)
        tangent_u = (1.0 - v_value) * (corners[1] - corners[0]) + v_value * (corners[3] - corners[2])
        tangent_v = (1.0 - u_value) * (corners[2] - corners[0]) + u_value * (corners[3] - corners[1])
        jacobian = np.column_stack((tangent_u, tangent_v))
        step, *_ = np.linalg.lstsq(jacobian, current - point, rcond=None)
        uv = np.clip(uv - step, 0.0, 1.0)
    return uv


def points_on_quad(corners: np.ndarray, uv: np.ndarray) -> np.ndarray:
    """Evaluate one deformed four-corner pane at arbitrary UV coordinates."""
    u_value = uv[..., 0, None]
    v_value = uv[..., 1, None]
    return (
        (1.0 - u_value) * (1.0 - v_value) * corners[0]
        + u_value * (1.0 - v_value) * corners[1]
        + (1.0 - u_value) * v_value * corners[2]
        + u_value * v_value * corners[3]
    )


def clip_half_plane(polygon: list[np.ndarray], normal: np.ndarray, offset: float) -> list[np.ndarray]:
    if not polygon:
        return []
    result: list[np.ndarray] = []
    previous = polygon[-1]
    previous_inside = float(np.dot(normal, previous)) <= offset + 1.0e-10
    for current in polygon:
        current_inside = float(np.dot(normal, current)) <= offset + 1.0e-10
        if current_inside != previous_inside:
            direction = current - previous
            denominator = float(np.dot(normal, direction))
            if abs(denominator) > 1.0e-12:
                fraction = (offset - float(np.dot(normal, previous))) / denominator
                result.append(previous + np.clip(fraction, 0.0, 1.0) * direction)
        if current_inside:
            result.append(current)
        previous = current
        previous_inside = current_inside
    return result


def voronoi_cells(seed: int, columns: int = 6, rows: int = 4) -> tuple[np.ndarray, list[np.ndarray]]:
    generator = np.random.default_rng(seed)
    centres = []
    for row in range(rows):
        for column in range(columns):
            jitter = generator.uniform(-0.36, 0.36, 2)
            centres.append(((column + 0.5 + jitter[0]) / columns, (row + 0.5 + jitter[1]) / rows))
    sites = np.clip(np.asarray(centres, dtype=np.float64), 0.025, 0.975)
    cells: list[np.ndarray] = []
    for index, site in enumerate(sites):
        polygon = [np.array((0.0, 0.0)), np.array((1.0, 0.0)), np.array((1.0, 1.0)), np.array((0.0, 1.0))]
        for other_index, other in enumerate(sites):
            if other_index == index:
                continue
            normal = 2.0 * (other - site)
            offset = float(np.dot(other, other) - np.dot(site, site))
            polygon = clip_half_plane(polygon, normal, offset)
            if not polygon:
                break
        value = np.asarray(polygon, dtype=np.float64)
        if len(value) > MAX_CELL_VERTICES_2D:
            raise ValueError(f"Voronoi cell needs {len(value)} vertices; maximum is {MAX_CELL_VERTICES_2D}")
        cells.append(value)
    return sites, cells


def extruded_cell(panel: Panel, polygon: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    surface = np.asarray([panel_point(panel, uv[0], uv[1]) for uv in polygon])
    normals = np.asarray([panel_normal(panel, uv[0], uv[1]) for uv in polygon])
    outer = surface + normals * (SIDE_THICKNESS_M * 0.5)
    inner = surface - normals * (SIDE_THICKNESS_M * 0.5)
    vertices = np.concatenate((outer, inner), axis=0)
    count = len(polygon)
    faces: list[tuple[int, int, int]] = []
    for index in range(1, count - 1):
        faces.append((0, index, index + 1))
        faces.append((count, count + index + 1, count + index))
    for index in range(count):
        following = (index + 1) % count
        faces.append((index, following, count + following))
        faces.append((index, count + following, count + index))
    return vertices, np.asarray(faces, dtype=np.int16)


def box_vertices(centre: np.ndarray, half: np.ndarray) -> np.ndarray:
    return np.asarray(
        [centre + half * np.array((sx, sy, sz)) for sx in (-1, 1) for sy in (-1, 1) for sz in (-1, 1)],
        dtype=np.float64,
    )


def box_faces() -> np.ndarray:
    return np.asarray(
        ((0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1),
         (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4), (1, 5, 7), (1, 7, 3)),
        dtype=np.int16,
    )


def skin_binding(points: np.ndarray, cage_rest: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    distance = np.linalg.norm(points[:, None, :] - cage_rest[None, :, :], axis=2)
    indices = np.argpartition(distance, 4, axis=1)[:, :4]
    selected = np.take_along_axis(distance, indices, axis=1)
    weights = 1.0 / np.maximum(selected, 0.035) ** 2
    weights /= weights.sum(axis=1, keepdims=True)
    return indices.astype(np.int16), weights.astype(np.float64)


def skin_points(rest: np.ndarray, cage_delta: np.ndarray, indices: np.ndarray, weights: np.ndarray) -> np.ndarray:
    return rest + np.sum(cage_delta[indices] * weights[:, :, None], axis=1)


def interval_labels(path: Path, frames: int) -> list[list[str]]:
    result: list[list[str]] = [[] for _ in range(frames)]
    if not path.is_file():
        return result
    payload = json.loads(path.read_text(encoding="utf-8"))
    rows = payload.get("events", []) if isinstance(payload, dict) else payload
    for row in rows:
        if row.get("vehicle") not in (None, "black"):
            continue
        name = str(row.get("type", row.get("name", row.get("kind", "unknown"))))
        start = int(row.get("start_frame", row.get("frame", row.get("sample", 0))))
        end = int(row.get("end_frame", row.get("last_frame", start)))
        for frame in range(max(0, start), min(frames - 1, end) + 1):
            result[frame].append(name)
    return result


def contact_names(raw: np.ndarray | None, frame: int, labels: Iterable[str]) -> list[str]:
    names = list(labels)
    if raw is not None:
        value: Any = raw[frame, VEHICLE_INDEX] if raw.ndim > 1 else raw[frame]
        if isinstance(value, np.generic):
            value = value.item()
        if isinstance(value, bytes):
            value = value.decode("utf-8", errors="replace")
        if isinstance(value, str) and value not in ("", "none"):
            names.extend(part for part in value.replace("+", ",").split(",") if part)
        elif isinstance(value, (int, np.integer)) and int(value):
            names.append(CONTACT_KIND_NAMES.get(int(value), f"contact_kind_{int(value)}"))
    return list(dict.fromkeys(names))


def make_crack_segments(panel: Panel, origin_uv: np.ndarray, seed: int) -> np.ndarray:
    """Build a non-periodic radial/branch/ring crack graph for laminated glass."""
    generator = np.random.default_rng(seed)
    segments: list[np.ndarray] = []
    rays = 11
    for ray in range(rays):
        angle = 2.0 * math.pi * ray / rays + generator.uniform(-0.19, 0.19)
        direction = np.array((math.cos(angle), math.sin(angle)))
        point = origin_uv.copy()
        for step in range(int(generator.integers(4, 7))):
            length = 0.047 + 0.018 * step + generator.uniform(-0.011, 0.016)
            direction_angle = math.atan2(direction[1], direction[0]) + generator.normal(0.0, 0.095)
            direction = np.array((math.cos(direction_angle), math.sin(direction_angle)))
            following = np.clip(point + direction * length + generator.normal(0.0, 0.008, 2), 0.012, 0.988)
            segments.append(np.asarray((panel_point(panel, *point), panel_point(panel, *following))))
            point = following
            if step > 0 and generator.random() < 0.42 and len(segments) < CRACK_SEGMENTS:
                branch_angle = direction_angle + generator.choice((-1.0, 1.0)) * generator.uniform(0.48, 1.08)
                branch_uv = np.clip(
                    point + generator.uniform(0.025, 0.072) * np.array((math.cos(branch_angle), math.sin(branch_angle))),
                    0.012,
                    0.988,
                )
                segments.append(np.asarray((panel_point(panel, *point), panel_point(panel, *branch_uv))))

    # Broken circumferential arcs reproduce the short hoop cracks seen around
    # an impact point without drawing a regular spider web.
    for radius in (0.085, 0.16, 0.245, 0.34):
        phase = generator.uniform(0.0, 2.0 * math.pi)
        count = int(generator.integers(9, 15))
        angles = np.sort(generator.uniform(0.0, 2.0 * math.pi, count)) + phase
        for first, second in zip(angles, np.roll(angles, -1)):
            delta = (second - first) % (2.0 * math.pi)
            if generator.random() < 0.23 or delta > 0.82:
                continue
            a = origin_uv + radius * np.array((math.cos(first), math.sin(first)))
            b = origin_uv + radius * np.array((math.cos(first + delta), math.sin(first + delta)))
            if np.all((a > 0.012) & (a < 0.988) & (b > 0.012) & (b < 0.988)):
                segments.append(np.asarray((panel_point(panel, *a), panel_point(panel, *b))))
            if len(segments) >= CRACK_SEGMENTS:
                break
        if len(segments) >= CRACK_SEGMENTS:
            break

    while len(segments) < CRACK_SEGMENTS:
        parent = segments[int(generator.integers(0, len(segments)))]
        weight = generator.uniform(0.25, 0.75)
        generator.uniform(0.25, 0.75)  # Preserve the previous RNG stream after this repaired draw.
        start = parent[0] * weight + parent[1] * (1.0 - weight)
        uv = project_panel_uv(panel, start)
        angle = generator.uniform(0.0, 2.0 * math.pi)
        end_uv = np.clip(uv + generator.uniform(0.025, 0.075) * np.array((math.cos(angle), math.sin(angle))), 0.012, 0.988)
        segments.append(np.asarray((start, panel_point(panel, *end_uv))))
    return np.asarray(segments[:CRACK_SEGMENTS], dtype=np.float64)


def micro_fragment_parameters(
    side_rest: list[np.ndarray],
    side_faces: list[np.ndarray],
    side_release_frame: np.ndarray,
    side_world: np.ndarray,
    seed: int = 19073,
) -> dict[str, np.ndarray]:
    """Create compact sub-fragment parameters without another dense frame array.

    Each carrier cell becomes many independently timed surface flakes only after
    failure. Barycentric coordinates keep every flake attached to the exact
    carrier identity until its delayed secondary breakup.
    """
    generator = np.random.default_rng(seed)
    count = len(side_rest) * MICRO_SHARDS_PER_CELL
    parent = np.repeat(np.arange(len(side_rest), dtype=np.int32), MICRO_SHARDS_PER_CELL)
    face = np.zeros(count, dtype=np.int16)
    bary = np.zeros((count, 3, 3), dtype=np.float16)
    delay = generator.integers(0, MICRO_MAX_DELAY_FRAMES + 1, count, dtype=np.uint8)
    velocity = np.zeros((count, 3), dtype=np.float32)
    axis = np.zeros((count, 3), dtype=np.float32)
    spin = generator.uniform(-14.0, 14.0, count).astype(np.float32)
    scale = generator.lognormal(mean=-0.16, sigma=0.48, size=count).astype(np.float32)
    scale = np.clip(scale, 0.32, 1.75)
    glint = (generator.random(count) < 0.72).astype(np.uint8)

    cursor = 0
    for piece, (vertices, faces) in enumerate(zip(side_rest, side_faces)):
        surface_count = len(vertices) // 2 - 2
        top_faces = faces[:surface_count]
        triangles = vertices[top_faces]
        areas = np.linalg.norm(np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0]), axis=1)
        probabilities = areas / areas.sum()
        release = int(side_release_frame[piece])
        if release >= 0:
            release_triangles = side_world[release, piece, top_faces]
        else:
            release_triangles = triangles
        for _ in range(MICRO_SHARDS_PER_CELL):
            index = cursor
            selected = int(generator.choice(len(top_faces), p=probabilities))
            face[index] = selected
            # A compact irregular triangle around a uniformly sampled centre.
            centre = generator.dirichlet((1.0, 1.0, 1.0))
            amount = float(np.clip(0.105 * scale[index], 0.042, 0.19))
            corners = np.eye(3) * amount + centre[None, :] * (1.0 - amount)
            corners += generator.normal(0.0, 0.014, (3, 3))
            corners = np.clip(corners, 0.001, None)
            corners /= corners.sum(axis=1, keepdims=True)
            bary[index] = corners.astype(np.float16)

            triangle = release_triangles[selected]
            edge_u = triangle[1] - triangle[0]
            edge_u /= max(float(np.linalg.norm(edge_u)), 1.0e-9)
            normal = np.cross(triangle[1] - triangle[0], triangle[2] - triangle[0])
            normal /= max(float(np.linalg.norm(normal)), 1.0e-9)
            edge_v = np.cross(normal, edge_u)
            # Release energy is mostly tangent to the pane with smaller normal
            # separation. The deterministic spread damps in glass.py.
            velocity[index] = (
                edge_u * generator.normal(0.0, 0.34)
                + edge_v * generator.normal(0.02, 0.41)
                + normal * generator.normal(0.12, 0.19)
            )
            spin_axis = generator.normal(0.0, 1.0, 3)
            spin_axis /= max(float(np.linalg.norm(spin_axis)), 1.0e-9)
            axis[index] = spin_axis
            cursor += 1
    return {
        "micro_parent": parent,
        "micro_face": face,
        "micro_barycentric": bary,
        "micro_breakup_delay": delay,
        "micro_velocity_world": velocity,
        "micro_spin_axis_world": axis,
        "micro_spin_rate": spin,
        "micro_scale": scale,
        "micro_glint": glint,
    }


def panel_slab(panel: Panel, thickness: float) -> tuple[np.ndarray, np.ndarray]:
    corners = np.asarray(panel.corners, dtype=np.float64)
    normal = panel_normal(panel, 0.5, 0.5)
    vertices = np.concatenate(
        (corners + normal * thickness * 0.5, corners - normal * thickness * 0.5),
        axis=0,
    )
    return vertices, box_faces()


def integrate_rigid(
    position: np.ndarray,
    velocity: np.ndarray,
    rotation: np.ndarray,
    omega: np.ndarray,
    relative: list[np.ndarray],
    dt: float,
    restitution: float,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    for index in range(len(position)):
        speed = float(np.linalg.norm(velocity[index]))
        velocity[index] += (GRAVITY - 0.009 * velocity[index] * speed) * dt
        position[index] += velocity[index] * dt
        rotation[index] = normalise_rotation(axis_angle(omega[index] * dt) @ rotation[index])
        vertices = position[index] + relative[index] @ rotation[index].T
        x,y,z = position[index]
        if 225.4 < y < 238.2 and -8. < x < -2.8 and z < 2.5:
            below,dx,dy=support_contact(vertices)
            if below < 0.0:
                normal=np.array((-dx,-dy,1.0))
                normal/=np.linalg.norm(normal)
                position[index,2]-=below
                vn=float(velocity[index] @ normal)
                if vn < 0.0:
                    tangent=velocity[index]-vn*normal
                    decay=max(.37,1.-.46*abs(vn)/(np.linalg.norm(tangent)+.001))
                    velocity[index]=decay*tangent-restitution*vn*normal
                    omega[index]*=.79
        else:
            below = float(vertices[:, 2].min())
            if below < 0.0:
                position[index, 2] -= below
                if velocity[index, 2] < 0.0:
                    velocity[index, 2] *= -restitution
                    velocity[index, :2] *= 0.58
                    omega[index] *= 0.62
        if position[index, 2] < 0.05 and np.linalg.norm(velocity[index]) < 0.16:
            velocity[index] *= 0.55
            omega[index] *= 0.60
    return position, velocity, rotation, omega


def load_cage(source: Any, frames: int, baseline_damage: Path) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, str]:
    required = ("cage_rest_local", "coupled_cage_local", "cage_plastic_local", "cage_damage", "cage_edge_broken")
    if all(name in source for name in required):
        rest = np.asarray(source["cage_rest_local"], dtype=np.float64)
        local = np.asarray(source["coupled_cage_local"], dtype=np.float64)
        plastic = np.asarray(source["cage_plastic_local"], dtype=np.float64)
        damage = np.asarray(source["cage_damage"], dtype=np.float64)
        broken = np.asarray(source["cage_edge_broken"], dtype=np.uint8)
        edges = np.asarray(source["cage_edges"], dtype=np.int32)
        if "cage_displacement_local" in source:
            displacement = np.asarray(source["cage_displacement_local"], dtype=np.float64)
            if not np.allclose(local - rest[None, :, :], displacement, atol=2.0e-5):
                raise ValueError("coupled cage and compatibility displacement disagree")
        return rest, local, plastic, damage, broken, "dynamics_coupled"
    with np.load(baseline_damage, allow_pickle=False) as baseline:
        rest = np.asarray(baseline["cage_rest_local"], dtype=np.float64)
        local = rest[None, :, :] + np.asarray(baseline["cage_displacement_local"], dtype=np.float64)
        plastic = np.asarray(baseline["cage_plastic_local"], dtype=np.float64)
        damage = np.asarray(baseline["cage_damage"], dtype=np.float64)
        edges = np.asarray(baseline["cage_edges"], dtype=np.int32)
    if local.shape[0] != frames:
        raise ValueError("baseline cage length does not match motion")
    first, second = edges[:, 0], edges[:, 1]
    rest_length = np.linalg.norm(rest[second] - rest[first], axis=1)
    current_length = np.linalg.norm(local[:, second] - local[:, first], axis=2)
    broken = np.maximum.accumulate((np.abs(current_length - rest_length) > 0.22).astype(np.uint8), axis=0)
    return rest, local, plastic, damage, broken, "v13_baseline"


def build(
    motion_path: Path,
    physics_events_path: Path,
    baseline_damage: Path,
    output_path: Path,
    manifest_path: Path,
    event_output_path: Path,
    glass_surfaces_path: Path,
    asset_mesh_path: Path,
) -> dict[str, Any]:
    replacement_part_ids, glass_surfaces_sha = validate_asset_surfaces(glass_surfaces_path)
    with np.load(asset_mesh_path, allow_pickle=False) as asset_mesh:
        surface = np.asarray(asset_mesh["surface_id"])
        part = np.asarray(asset_mesh["part_id"])
        glass_mask = surface == 2
        replaced_mask = glass_mask & np.isin(part, replacement_part_ids)
        retained_tag2_parts = sorted(int(value) for value in np.unique(part[glass_mask & ~replaced_mask]))
    with np.load(motion_path, allow_pickle=False) as source:
        position = np.asarray(source["pos"], dtype=np.float64)
        rotation = np.asarray(source["rot"], dtype=np.float64)
        linear = np.asarray(source["lin_vel"], dtype=np.float64)
        angular = np.asarray(source["ang_vel"], dtype=np.float64)
        contact_impulse = np.asarray(source["contact_impulse"], dtype=np.float64)
        contact_point = np.asarray(source["contact_point"], dtype=np.float64)
        raw_kind = np.asarray(source["contact_kind"]) if "contact_kind" in source else None
        frames = position.shape[0]
        fps = int(np.asarray(source["fps"]).reshape(-1)[0])
        if (frames, fps) != (EXPECTED_FRAMES, EXPECTED_FPS):
            raise ValueError(f"V14 requires {EXPECTED_FRAMES} frames at {EXPECTED_FPS} Hz")
        cage_rest, cage_local, cage_plastic, cage_damage, cage_broken, cage_source = load_cage(source, frames, baseline_damage)
        cage_edges = np.asarray(source["cage_edges"], dtype=np.int32) if "cage_edges" in source else None
    if cage_edges is None:
        with np.load(baseline_damage, allow_pickle=False) as baseline:
            cage_edges = np.asarray(baseline["cage_edges"], dtype=np.int32)
    if cage_rest.shape != (225, 3) or cage_local.shape != (frames, 225, 3) or cage_edges.shape != (560, 2):
        raise ValueError("coupled cage does not match the locked 225-node/560-edge topology")

    labels = interval_labels(physics_events_path, frames)
    cage_delta = cage_local - cage_rest[None, :, :]

    # Accumulate glass loading once.  Ordinary tyre support is excluded.
    glass_load = np.zeros((frames, len(PANELS)), dtype=np.float64)
    origin_uv = np.full((len(PANELS), 2), 0.5, dtype=np.float64)
    origin_locked = np.zeros(len(PANELS), dtype=bool)
    for frame in range(frames):
        names = contact_names(raw_kind, frame, labels[frame])
        previous = glass_load[frame - 1] if frame else np.zeros(len(PANELS))
        glass_load[frame] = previous
        if "tyre_road" in names or not names:
            continue
        impulse = contact_impulse[frame, VEHICLE_INDEX]
        magnitude = float(np.linalg.norm(impulse))
        if magnitude < 1.0e-5:
            continue
        rot = normalise_rotation(rotation[frame, VEHICLE_INDEX])
        pos = position[frame, VEHICLE_INDEX]
        point_world = contact_point[frame, VEHICLE_INDEX]
        point_local = world_to_body(point_world, pos, rot) if np.linalg.norm(point_world) > 1.0e-8 else np.array((0.0, 0.0, 0.9))
        text = " ".join(names).lower()
        for panel_index, panel in enumerate(PANELS):
            centre = panel_point(panel, 0.5, 0.5)
            proximity = math.exp(-0.5 * (float(np.linalg.norm(point_local - centre)) / 1.18) ** 2)
            side_multiplier = 1.35 if "side" in text else 1.0
            glass_load[frame, panel_index] += magnitude * proximity * side_multiplier
            if not origin_locked[panel_index] and glass_load[frame, panel_index] >= 0.35 * panel.fracture_ns:
                origin_uv[panel_index] = project_panel_uv(panel, point_local)
                origin_locked[panel_index] = True
    crack_state = 1.0 - np.exp(-glass_load / np.asarray([panel.fracture_ns for panel in PANELS])[None, :])
    crack_state = np.maximum.accumulate(crack_state, axis=0).astype(np.float32)

    # Laminated front and rear glass remains a thick continuous slab.
    laminated_rest = []
    laminated_faces = None
    crack_rest = []
    for panel_index in (0, 1):
        vertices, laminated_faces = panel_slab(PANELS[panel_index], LAMINATED_THICKNESS_M)
        laminated_rest.append(vertices)
        crack_rest.append(make_crack_segments(PANELS[panel_index], origin_uv[panel_index], 1401 + panel_index))
    laminated_rest_array = np.asarray(laminated_rest)
    crack_rest_array = np.asarray(crack_rest)
    crack_uv_array = np.asarray(
        [
            [
                [project_panel_uv_exact(PANELS[panel_index], endpoint) for endpoint in segment]
                for segment in crack_rest_array[glass_index]
            ]
            for glass_index, panel_index in enumerate((0, 1))
        ],
        dtype=np.float64,
    )
    laminated_binding = [skin_binding(value, cage_rest) for value in laminated_rest_array]
    laminated_world = np.empty((frames, 2, 8, 3), dtype=np.float32)
    crack_world = np.empty((frames, 2, CRACK_SEGMENTS, 2, 3), dtype=np.float32)
    crack_alpha = np.zeros((frames, 2, CRACK_SEGMENTS), dtype=np.float32)
    thresholds = np.linspace(0.04, 0.88, CRACK_SEGMENTS)
    for frame in range(frames):
        pos = position[frame, VEHICLE_INDEX]
        rot = normalise_rotation(rotation[frame, VEHICLE_INDEX])
        for glass_index, panel_index in enumerate((0, 1)):
            indices, weights = laminated_binding[glass_index]
            local = skin_points(laminated_rest_array[glass_index], cage_delta[frame], indices, weights)
            laminated_world[frame, glass_index] = body_to_world(local, pos, rot)
            centreline_corners = 0.5 * (local[:4] + local[4:])
            local_cracks = points_on_quad(centreline_corners, crack_uv_array[glass_index])
            crack_world[frame, glass_index] = body_to_world(local_cracks.reshape(-1, 3), pos, rot).reshape(CRACK_SEGMENTS, 2, 3)
            state = float(crack_state[frame, panel_index])
            crack_alpha[frame, glass_index] = np.clip((state - thresholds) * 8.0, 0.0, 1.0)

    # Build irregular, thick side-window cells with stable identities.
    side_intact_rest = []
    side_intact_faces = None
    for panel_index in range(2, len(PANELS)):
        vertices, side_intact_faces = panel_slab(PANELS[panel_index], SIDE_THICKNESS_M)
        side_intact_rest.append(vertices)
    side_intact_rest_array = np.asarray(side_intact_rest)
    side_intact_centres = side_intact_rest_array.mean(axis=1)
    side_intact_binding = skin_binding(side_intact_centres, cage_rest)
    side_intact_world = np.empty((frames, len(side_intact_rest_array), 8, 3), dtype=np.float32)
    for frame in range(frames):
        pos = position[frame, VEHICLE_INDEX]
        rot = normalise_rotation(rotation[frame, VEHICLE_INDEX])
        centre_deformed = skin_points(side_intact_centres, cage_delta[frame], *side_intact_binding)
        centre_offset = centre_deformed - side_intact_centres
        for index, rest_vertices in enumerate(side_intact_rest_array):
            local = rest_vertices + centre_offset[index]
            side_intact_world[frame, index] = body_to_world(local, pos, rot)

    side_rest: list[np.ndarray] = []
    side_faces: list[np.ndarray] = []
    side_panel: list[int] = []
    side_uv: list[np.ndarray] = []
    for panel_index, seed in zip(range(2, len(PANELS)), (2217, 2279, 3319, 3371)):
        _, cells = voronoi_cells(seed, columns=10, rows=8)
        for cell in cells:
            vertices, faces = extruded_cell(PANELS[panel_index], cell)
            side_rest.append(vertices)
            side_faces.append(faces)
            side_panel.append(panel_index)
            side_uv.append(cell.mean(axis=0))
    piece_count = len(side_rest)
    vertex_count = np.asarray([len(value) for value in side_rest], dtype=np.int16)
    face_count = np.asarray([len(value) for value in side_faces], dtype=np.int16)
    vertices_rest_padded = np.zeros((piece_count, MAX_PIECE_VERTICES, 3), dtype=np.float64)
    faces_padded = np.full((piece_count, MAX_PIECE_FACES, 3), -1, dtype=np.int16)
    for index, value in enumerate(side_rest):
        vertices_rest_padded[index, : len(value)] = value
        vertices_rest_padded[index, len(value) :] = value.mean(axis=0)
        faces_padded[index, : len(side_faces[index])] = side_faces[index]
    side_centres_rest = np.asarray(
        [vertices_rest_padded[index, : vertex_count[index]].mean(axis=0) for index in range(piece_count)]
    )
    side_binding = skin_binding(side_centres_rest, cage_rest)
    side_world = np.empty((frames, piece_count, MAX_PIECE_VERTICES, 3), dtype=np.float32)
    side_state = np.ones((frames, piece_count), dtype=np.uint8)
    side_crack = np.zeros((frames, piece_count), dtype=np.float32)
    side_release_frame = np.full(piece_count, -1, dtype=np.int32)
    released = np.zeros(piece_count, dtype=bool)
    free_position = np.zeros((piece_count, 3), dtype=np.float64)
    free_velocity = np.zeros((piece_count, 3), dtype=np.float64)
    free_rotation = np.repeat(np.eye(3)[None], piece_count, axis=0)
    free_omega = np.zeros((piece_count, 3), dtype=np.float64)
    free_relative = [np.zeros_like(value) for value in side_rest]
    rng = np.random.default_rng(8861)
    piece_strength = rng.uniform(260.0, 820.0, piece_count)
    side_uv_array = np.asarray(side_uv)
    distance_from_origin = np.asarray(
        [np.linalg.norm(side_uv_array[index] - origin_uv[side_panel[index]]) for index in range(piece_count)]
    )
    piece_crack_threshold = np.clip(
        0.035 + 0.32 * distance_from_origin / math.sqrt(2.0) + rng.uniform(0.0, 0.055, piece_count),
        0.035,
        0.38,
    )
    piece_rank = np.zeros(piece_count, dtype=np.int32)
    for panel_index in range(2, len(PANELS)):
        ids = np.flatnonzero(np.asarray(side_panel) == panel_index)
        order = ids[np.argsort(piece_strength[ids])]
        piece_rank[order] = np.arange(len(order))

    # Exterior trim uses the same coupled cage and release physics.
    component_rest = np.asarray([box_vertices(np.asarray(value.centre), np.asarray(value.half_size)) for value in COMPONENTS])
    component_binding = skin_binding(component_rest.reshape(-1, 3), cage_rest)
    component_world = np.empty((frames, len(COMPONENTS), 8, 3), dtype=np.float32)
    component_state = np.ones((frames, len(COMPONENTS)), dtype=np.uint8)
    component_release_frame = np.full(len(COMPONENTS), -1, dtype=np.int32)
    component_released = np.zeros(len(COMPONENTS), dtype=bool)
    component_load = np.zeros(len(COMPONENTS), dtype=np.float64)
    component_position = np.zeros((len(COMPONENTS), 3), dtype=np.float64)
    component_velocity = np.zeros((len(COMPONENTS), 3), dtype=np.float64)
    component_rotation = np.repeat(np.eye(3)[None], len(COMPONENTS), axis=0)
    component_omega = np.zeros((len(COMPONENTS), 3), dtype=np.float64)
    component_relative = [np.zeros((8, 3), dtype=np.float64) for _ in COMPONENTS]

    for frame in range(frames):
        pos = position[frame, VEHICLE_INDEX]
        rot = normalise_rotation(rotation[frame, VEHICLE_INDEX])
        linear_velocity = linear[frame, VEHICLE_INDEX]
        angular_velocity = angular[frame, VEHICLE_INDEX]
        names = contact_names(raw_kind, frame, labels[frame])
        text = " ".join(names).lower()
        centre_deformed = skin_points(side_centres_rest, cage_delta[frame], *side_binding)
        local_vertices = vertices_rest_padded + (centre_deformed - side_centres_rest)[:, None, :]
        attached_world = body_to_world(local_vertices, pos, rot)

        for piece in range(piece_count):
            panel_index = side_panel[piece]
            state = float(crack_state[frame, panel_index])
            piece_crack = float(np.clip((state - piece_crack_threshold[piece]) * 4.2, 0.0, 1.0))
            side_crack[frame, piece] = piece_crack
            if not released[piece] and any(event in text for event in PANELS[panel_index].release_events):
                origin_distance = float(np.linalg.norm(side_uv[piece] - origin_uv[panel_index]))
                spatial = 0.45 + 0.55 * math.exp(-0.5 * (origin_distance / 0.42) ** 2)
                score = glass_load[frame, panel_index] * spatial
                panel_ids = np.flatnonzero(np.asarray(side_panel) == panel_index)
                release_limit = int(math.ceil(0.84 * len(panel_ids)))
                if piece_crack >= 0.45 and score >= piece_strength[piece] and piece_rank[piece] < release_limit:
                    valid = attached_world[piece, : vertex_count[piece]].astype(np.float64)
                    centre = valid.mean(axis=0)
                    released[piece] = True
                    side_release_frame[piece] = frame
                    free_position[piece] = centre
                    free_velocity[piece] = linear_velocity + np.cross(angular_velocity, centre - (pos + rot @ np.array((0.0, 0.0, 0.79))))
                    free_velocity[piece] += rot @ np.array((0.05 * math.sin(piece), 0.03 * math.cos(piece * 1.7), 0.08))
                    free_rotation[piece] = rot
                    free_relative[piece] = (valid - centre) @ rot
                    below_ground = float(valid[:, 2].min())
                    if below_ground < 0.0:
                        free_position[piece, 2] -= below_ground
                    free_omega[piece] = angular_velocity + np.array((1.1 + piece % 4, -0.7 + 0.11 * piece % 5, 1.6 - 0.09 * piece % 7))
            if released[piece]:
                valid = free_position[piece] + free_relative[piece] @ free_rotation[piece].T
                side_world[frame, piece, : vertex_count[piece]] = valid
                side_world[frame, piece, vertex_count[piece] :] = free_position[piece]
                side_state[frame, piece] = 2
            else:
                side_world[frame, piece] = attached_world[piece]

        impulse = contact_impulse[frame, VEHICLE_INDEX]
        magnitude = float(np.linalg.norm(impulse))
        point_world = contact_point[frame, VEHICLE_INDEX]
        point_local = world_to_body(point_world, pos, rot) if np.linalg.norm(point_world) > 1.0e-8 else np.zeros(3)
        if magnitude > 1.0e-5 and "tyre_road" not in names:
            for index, component in enumerate(COMPONENTS):
                if component_released[index]:
                    continue
                distance = float(np.linalg.norm(np.asarray(component.centre) - point_local))
                component_load[index] += magnitude * math.exp(-0.5 * (distance / 0.72) ** 2)
        attached_component_local = skin_points(component_rest.reshape(-1, 3), cage_delta[frame], *component_binding).reshape(len(COMPONENTS), 8, 3)
        attached_component_world = body_to_world(attached_component_local, pos, rot)
        for index, component in enumerate(COMPONENTS):
            if not component_released[index] and any(event in text for event in component.release_events) and component_load[index] >= component.threshold_ns:
                valid = attached_component_world[index].astype(np.float64)
                centre = valid.mean(axis=0)
                component_released[index] = True
                component_release_frame[index] = frame
                component_position[index] = centre
                component_velocity[index] = linear_velocity + np.cross(angular_velocity, centre - (pos + rot @ np.array((0.0, 0.0, 0.79))))
                component_rotation[index] = rot
                component_relative[index] = (valid - centre) @ rot
                below_ground = float(valid[:, 2].min())
                if below_ground < 0.0:
                    component_position[index, 2] -= below_ground
                component_omega[index] = angular_velocity + np.array((1.2 + 0.2 * index, -0.6 + 0.13 * index, 1.0 - 0.07 * index))
            if component_released[index]:
                component_world[frame, index] = component_position[index] + component_relative[index] @ component_rotation[index].T
                component_state[frame, index] = 2
            else:
                component_world[frame, index] = attached_component_world[index]

        released_ids = np.flatnonzero(released)
        if len(released_ids):
            updated = integrate_rigid(
                free_position[released_ids],
                free_velocity[released_ids],
                free_rotation[released_ids],
                free_omega[released_ids],
                [free_relative[index] for index in released_ids],
                1.0 / fps,
                0.10,
            )
            free_position[released_ids], free_velocity[released_ids], free_rotation[released_ids], free_omega[released_ids] = updated
        component_ids = np.flatnonzero(component_released)
        if len(component_ids):
            updated = integrate_rigid(
                component_position[component_ids],
                component_velocity[component_ids],
                component_rotation[component_ids],
                component_omega[component_ids],
                [component_relative[index] for index in component_ids],
                1.0 / fps,
                0.08,
            )
            component_position[component_ids], component_velocity[component_ids], component_rotation[component_ids], component_omega[component_ids] = updated

    micro = micro_fragment_parameters(side_rest, side_faces, side_release_frame, side_world)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output_path,
        fps=np.int32(fps),
        frames=np.int32(frames),
        cage_rest_local=cage_rest.astype(np.float32),
        cage_edges=cage_edges.astype(np.int32),
        cage_local=cage_local.astype(np.float32),
        cage_displacement_local=cage_delta.astype(np.float32),
        cage_plastic_local=cage_plastic.astype(np.float32),
        cage_damage=cage_damage.astype(np.float32),
        cage_edge_broken=cage_broken.astype(np.uint8),
        laminated_vertices_world=laminated_world,
        laminated_faces=np.asarray(laminated_faces, dtype=np.int16),
        laminated_retained=np.ones((frames, 2), dtype=np.uint8),
        laminated_crack_segments_world=crack_world,
        laminated_crack_uv=crack_uv_array.astype(np.float32),
        laminated_crack_alpha=crack_alpha,
        laminated_delamination=np.power(crack_state[:, :2], 1.45).astype(np.float32),
        side_piece_vertices_world=side_world,
        side_intact_vertices_world=side_intact_world,
        side_intact_faces=np.asarray(side_intact_faces, dtype=np.int16),
        side_piece_rest_local=vertices_rest_padded.astype(np.float32),
        side_piece_uv_centroid=np.asarray(side_uv, dtype=np.float32),
        side_piece_crack_threshold=piece_crack_threshold.astype(np.float32),
        side_piece_vertex_count=vertex_count,
        side_piece_faces=faces_padded,
        side_piece_face_count=face_count,
        side_piece_panel=np.asarray(side_panel, dtype=np.uint8),
        side_piece_state=side_state,
        side_piece_crack=side_crack,
        side_piece_release_frame=side_release_frame,
        side_aperture_hole=(side_state == 2).astype(np.uint8),
        **micro,
        component_vertices_world=component_world,
        component_faces=box_faces(),
        component_state=component_state,
        component_release_frame=component_release_frame,
    )

    events: list[dict[str, Any]] = []
    for panel_index, panel in enumerate(PANELS):
        if panel.laminated:
            cracked = np.flatnonzero(crack_state[:, panel_index] >= 0.35)
            if len(cracked):
                sample = int(cracked[0])
                events.append({"type": "laminated_crack", "sample": sample, "time_s": sample / fps, "source_component": panel.name})
        else:
            ids = np.flatnonzero(np.asarray(side_panel) == panel_index)
            cracked_frames = np.flatnonzero(np.max(side_crack[:, ids], axis=1) >= 0.12)
            if len(cracked_frames):
                sample = int(cracked_frames[0])
                events.append({"type": "side_window_crack", "sample": sample, "time_s": sample / fps, "source_component": panel.name})
            values = side_release_frame[ids]
            values = values[values >= 0]
            if len(values):
                sample = int(values.min())
                events.append({"type": "side_window_failure", "sample": sample, "time_s": sample / fps, "source_component": panel.name, "released_pieces": int(len(values)), "last_release_sample": int(values.max())})
    for index, component in enumerate(COMPONENTS):
        sample = int(component_release_frame[index])
        if sample >= 0:
            events.append({"type": "component_detach", "sample": sample, "time_s": sample / fps, "component": component.identifier, "source_component": component.source})
    events.sort(key=lambda row: (row["sample"], row["type"], row.get("source_component", "")))
    event_payload = {"schema": "breakwater-structure-events-v1", "fps": fps, "frames": frames, "source_motion_sha256": sha256(motion_path), "events": events}
    event_output_path.write_text(json.dumps(event_payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    manifest = {
        "schema": "keel-staggered-automotive-glass-v2",
        "coordinates": {"body": "+x right, +y forward, +z up", "world": "inherited from motion.npz", "world_arrays": "must not be multiplied by vehicle transform again"},
        "timing": {"fps": fps, "frames": frames, "duration_s": frames / fps},
        "inputs": {"motion": record_path(motion_path), "motion_sha256": sha256(motion_path), "physics_events": record_path(physics_events_path), "cage_source": cage_source, "glass_surfaces": record_path(glass_surfaces_path), "glass_surfaces_sha256": glass_surfaces_sha, "asset_mesh": record_path(asset_mesh_path), "asset_mesh_sha256": sha256(asset_mesh_path)},
        "outputs": {"dense": record_path(output_path), "dense_sha256": sha256(output_path), "events": record_path(event_output_path), "events_sha256": sha256(event_output_path)},
        "glass": {
            "laminated_panels": [PANELS[index].name for index in (0, 1)],
            "laminated_retention": "continuous thick slab; cracks and delamination only, no free triangular shards",
            "side_panels": [PANELS[index].name for index in range(2, len(PANELS))],
            "side_piece_count": piece_count,
            "render_micro_fragment_count": int(len(micro["micro_parent"])),
            "render_micro_fragments_per_carrier": MICRO_SHARDS_PER_CELL,
            "secondary_breakup_max_delay_frames": MICRO_MAX_DELAY_FRAMES,
            "regulatory_density_reference": {
                "name": "UN ECE R43 Annex 5 fragmentation count",
                "url": "https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=CELEX:42010X0831%2804%29",
                "status": "density target only; no regulatory test or certification",
            },
            "side_thickness_m": SIDE_THICKNESS_M,
            "laminated_thickness_m": LAMINATED_THICKNESS_M,
            "aperture_rule": "side_aperture_hole equals the released state of the same stable Voronoi piece",
            "asset_replacement": {"surface_id": 2, "remove_part_ids": replacement_part_ids, "keep_part_ids": retained_tag2_parts, "removed_vertices": int(np.count_nonzero(replaced_mask)), "retained_vertices": int(np.count_nonzero(glass_mask & ~replaced_mask))},
        },
        "summary": {
            "maximum_cage_displacement_m": float(np.linalg.norm(cage_delta, axis=2).max()),
            "maximum_cage_permanent_set_m": float(np.linalg.norm(cage_plastic, axis=2).max()),
            "broken_cage_edges_final": int(np.count_nonzero(cage_broken[-1])),
            "released_side_pieces": int(np.count_nonzero(side_release_frame >= 0)),
            "retained_side_pieces": int(np.count_nonzero(side_release_frame < 0)),
            "released_render_micro_fragments": int(
                np.count_nonzero(side_release_frame[micro["micro_parent"]] >= 0)
            ),
            "detached_components": int(np.count_nonzero(component_release_frame >= 0)),
            "maximum_laminated_crack_state": [float(crack_state[:, index].max()) for index in (0, 1)],
        },
        "side_pieces": [
            {"index": index, "id": f"{PANELS[side_panel[index]].name}-voronoi-{index:03d}", "source_component": PANELS[side_panel[index]].name, "release_frame": int(side_release_frame[index]), "vertex_count": int(vertex_count[index]), "face_count": int(face_count[index])}
            for index in range(piece_count)
        ],
        "components": [
            {"index": index, "id": component.identifier, "source_component": component.source, "release_frame": int(component_release_frame[index])}
            for index, component in enumerate(COMPONENTS)
        ],
        "limitations": "render-continuity reduced model; average visual density is not a homologation fragmentation test; no micro-fragment mutual collision, PVB viscoelasticity, or vehicle-specific residual-stress calibration",
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return manifest


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--motion", type=Path, default=DEFAULT_MOTION)
    parser.add_argument("--physics-events", type=Path, default=DEFAULT_EVENTS)
    parser.add_argument("--baseline-damage", type=Path, default=V13_DAMAGE)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--event-output", type=Path, default=DEFAULT_EVENT_OUTPUT)
    parser.add_argument("--glass-surfaces", type=Path, default=DEFAULT_GLASS_SURFACES)
    parser.add_argument("--asset-mesh", type=Path, default=DEFAULT_ASSET_MESH)
    parser.add_argument("--v13-baseline", action="store_true", help="use V13 motion/events before V14 physics arrives")
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    motion = V13_MOTION if arguments.v13_baseline else arguments.motion
    events = V13_EVENTS if arguments.v13_baseline else arguments.physics_events
    result = build(
        motion,
        events,
        arguments.baseline_damage,
        arguments.output,
        arguments.manifest,
        arguments.event_output,
        arguments.glass_surfaces,
        arguments.asset_mesh,
    )
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))
