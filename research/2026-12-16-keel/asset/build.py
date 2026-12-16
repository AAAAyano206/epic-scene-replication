#!/usr/bin/env python3
"""Build V14 film-facing vehicles while preserving the V13 NPZ contract."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROFILES = HERE / "profiles.json"
V13_PATH = ROOT / "research/2026-12-16-runout/asset/build.py"
SPEC = importlib.util.spec_from_file_location("v13_asset_build", V13_PATH)
if SPEC is None or SPEC.loader is None:
    raise RuntimeError(f"cannot import V13 asset contract from {V13_PATH}")
v13 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(v13)
V13_SURFACE_ROLE = v13.surface_role


def surface_role(material: str, obj) -> str:
    """V13 semantics with wheel context and explicit optical lamp roles."""
    lower = material.lower()
    if any(token in lower for token in ("light_rear", "rear_light", "tail_light", "brake_light")):
        return "light_rear"
    if any(token in lower for token in ("light_front", "front_light", "projector", "drl", "led")):
        return "light_front"
    if "tire" in lower or "tyre" in lower or "rubber" in lower:
        return "tire"
    if "caliper" in lower:
        return "brake"
    if "disc" in lower or "rotor" in lower:
        return "rim" if v13.wheel_label(obj) else "metal"
    if v13.wheel_label(obj):
        return "rim"
    return V13_SURFACE_ROLE(material, obj)


v13.surface_role = surface_role


GLASS = {
    "windshield": {
        "corners": [[-0.78, 0.74, 1.18], [0.78, 0.74, 1.18], [0.72, 0.51, 1.78], [-0.72, 0.51, 1.78]],
        "structure_channel": "front",
    },
    "rear_window": {
        "corners": [[-0.70, -2.155, 1.24], [0.70, -2.155, 1.24], [0.66, -2.145, 1.73], [-0.66, -2.145, 1.73]],
        "structure_channel": "rear",
    },
    "side_front_left": {
        "corners": [[-0.915, 0.60, 1.22], [-0.915, -0.10, 1.22], [-0.915, -0.08, 1.74], [-0.915, 0.52, 1.74]],
        "structure_channel": "left_front",
    },
    "side_front_right": {
        "corners": [[0.915, -0.10, 1.22], [0.915, 0.60, 1.22], [0.915, 0.52, 1.74], [0.915, -0.08, 1.74]],
        "structure_channel": "right_front",
    },
    "side_rear_left": {
        "corners": [[-0.915, -0.20, 1.22], [-0.915, -1.18, 1.22], [-0.915, -1.12, 1.74], [-0.915, -0.22, 1.74]],
        "structure_channel": "left_rear",
    },
    "side_rear_right": {
        "corners": [[0.915, -1.18, 1.22], [0.915, -0.20, 1.22], [0.915, -0.22, 1.74], [0.915, -1.12, 1.74]],
        "structure_channel": "right_rear",
    },
}


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def make_mesh(name: str, vertices: list, faces: list, mat, wheel: str | None = None):
    mesh = bpy.data.meshes.new(name + "_mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    mesh.materials.append(mat)
    if wheel:
        obj["v13_wheel_label"] = wheel
    return obj


def prism(name: str, corners: list, thickness: float, mat, wheel: str | None = None):
    p = np.asarray(corners, np.float64)
    normal = np.cross(p[1] - p[0], p[2] - p[0])
    normal /= max(float(np.linalg.norm(normal)), 1e-12)
    offset = normal * thickness * 0.5
    vertices = np.vstack((p + offset, p - offset)).tolist()
    faces = [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    obj = make_mesh(name, vertices, faces, mat, wheel)
    if name.startswith("body_"):
        obj["v14_bevel_panel"] = True
        obj["v14_panel_thickness"] = thickness
    return obj


def round_body_panels() -> None:
    """Give hand-built paint panels a small manufactured edge radius.

    The glass and structure apertures stay untouched: only the thin paint
    prisms created above carry the marker property.  This prevents the hard,
    CG-like highlight discontinuity without moving the six fixed glass planes.
    """
    for obj in v13.mesh_objects():
        if not obj.get("v14_bevel_panel"):
            continue
        width = min(0.006, max(0.002, float(obj["v14_panel_thickness"]) * 0.18))
        bevel = obj.modifiers.new("manufactured-edge-radius", "BEVEL")
        bevel.width = width
        bevel.segments = 2
        bevel.limit_method = "ANGLE"
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=bevel.name)
        for polygon in obj.data.polygons:
            polygon.use_smooth = True


def beam(name: str, start, end, width: float, mat, wheel: str | None = None):
    start, end = Vector(start), Vector(end)
    delta = end - start
    bpy.ops.mesh.primitive_cube_add(location=(start + end) * 0.5)
    obj = bpy.context.object
    obj.name = name
    obj.scale = (width * 0.5, width * 0.5, delta.length * 0.5)
    obj.rotation_mode = "QUATERNION"
    obj.rotation_quaternion = delta.to_track_quat("Z", "Y")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bevel = obj.modifiers.new("edge-radius", "BEVEL")
    bevel.width, bevel.segments = width * 0.22, 2
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=bevel.name)
    obj.data.materials.append(mat)
    if wheel:
        obj["v13_wheel_label"] = wheel
    return obj


def cylinder_x(name: str, center, radius: float, depth: float, mat, wheel: str | None = None, vertices: int = 32):
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices, radius=radius, depth=depth, location=center, rotation=(0, np.pi / 2, 0),
    )
    obj = bpy.context.object
    obj.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.data.materials.append(mat)
    if wheel:
        obj["v13_wheel_label"] = wheel
    return obj


def curved_roof(name: str, mat):
    xs = (-0.86, -0.58, 0.0, 0.58, 0.86)
    ys = (-2.02, -1.45, -0.75, 0.0, 0.55)
    vertices = []
    for bottom in (False, True):
        for y in ys:
            for x in xs:
                crown = 0.035 * (1.0 - (x / 0.86) ** 2)
                taper = 0.012 * ((y + 0.35) / 1.8) ** 2
                z = 1.875 + crown - taper - (0.045 if bottom else 0.0)
                vertices.append((x, y, z))
    nx, ny, layer = len(xs), len(ys), len(xs) * len(ys)
    faces = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            faces.append((a, a + 1, a + 1 + nx, a + nx))
            b = layer + a
            faces.append((b + nx, b + nx + 1, b + 1, b))
    for edge in ((0, 1), (ny - 1, -1)):
        j = edge[0]
        for i in range(nx - 1):
            a = j * nx + i
            faces.append((a, layer + a, layer + a + 1, a + 1))
    for i in (0, nx - 1):
        for j in range(ny - 1):
            a = j * nx + i
            faces.append((a, a + nx, layer + a + nx, layer + a))
    obj = make_mesh(name, vertices, faces, mat)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def curved_hood(name: str, mat):
    xs = (-1.0, -0.55, 0.0, 0.55, 1.0)
    sections = ((0.72, 0.79, 0.955), (1.18, 0.84, 0.945), (1.84, 0.82, 0.915), (2.24, 0.71, 0.855))
    vertices = []
    for bottom in (False, True):
        for y, half_width, base_z in sections:
            for unit_x in xs:
                z = base_z + 0.024 * (1.0 - unit_x * unit_x) - (0.035 if bottom else 0.0)
                vertices.append((unit_x * half_width, y, z))
    nx, ny, layer = len(xs), len(sections), len(xs) * len(sections)
    faces = []
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = j * nx + i
            faces.extend(((a, a + 1, a + 1 + nx, a + nx), (layer + a + nx, layer + a + nx + 1, layer + a + 1, layer + a)))
    for i in range(nx - 1):
        faces.extend(((i, layer + i, layer + i + 1, i + 1),
                      ((ny - 1) * nx + i, (ny - 1) * nx + i + 1, layer + (ny - 1) * nx + i + 1, layer + (ny - 1) * nx + i)))
    for i in (0, nx - 1):
        for j in range(ny - 1):
            a = j * nx + i
            faces.append((a, a + nx, layer + a + nx, layer + a))
    obj = make_mesh(name, vertices, faces, mat)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    return obj


def half_arch(name: str, side: float, y_center: float, mat):
    segments, inner, outer, x0, depth = 36, 0.405, 0.455, 0.965 * side, 0.035
    vertices = []
    for x in (x0 - depth * 0.5 * side, x0 + depth * 0.5 * side):
        for radius in (inner, outer):
            for index in range(segments + 1):
                angle = np.pi * index / segments
                vertices.append((x, y_center + radius * np.cos(angle), 0.369 + radius * np.sin(angle)))
    ring = segments + 1
    faces = []
    for layer in (0, 2):
        for i in range(segments):
            a = layer * ring + i
            faces.append((a, a + 1, a + 1 + ring, a + ring))
    for radial in (0, 1):
        for i in range(segments):
            a = radial * ring + i
            b = 2 * ring + radial * ring + i
            faces.append((a, b, b + 1, a + 1))
    return make_mesh(name, vertices, faces, mat)


def boxes_mesh(name: str, boxes: list, mat, wheel: str | None = None):
    vertices, faces = [], []
    signs = [(-1, -1, -1), (1, -1, -1), (1, 1, -1), (-1, 1, -1), (-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]
    quads = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)]
    for center, axes, half in boxes:
        offset = len(vertices)
        center, axes, half = np.asarray(center), np.asarray(axes), np.asarray(half)
        for sign in signs:
            vertices.append((center + (np.asarray(sign) * half) @ axes).tolist())
        faces.extend(tuple(offset + value for value in quad) for quad in quads)
    return make_mesh(name, vertices, faces, mat, wheel)


def wheel_detail(label: str, center, side: float, tire, rim, rotor):
    center = np.asarray(center, np.float64)
    tread_boxes = []
    for index in range(56):
        angle = 2.0 * np.pi * index / 56.0
        radial = np.array((0.0, np.cos(angle), np.sin(angle)))
        tangent = np.array((0.0, -np.sin(angle), np.cos(angle)))
        lateral = np.array((1.0, 0.0, 0.0))
        stagger = 0.018 if index % 2 else -0.018
        tread_boxes.append((center + radial * 0.358 + lateral * stagger, np.vstack((lateral, tangent, radial)), (0.115, 0.022, 0.006)))
    boxes_mesh(f"wheel_{label}_tread", tread_boxes, tire, label)

    spoke_boxes = []
    outer_x = center[0] + side * 0.135
    for index in range(10):
        angle = 2.0 * np.pi * index / 10.0
        radial = np.array((0.0, np.cos(angle), np.sin(angle)))
        tangent = np.array((0.0, -np.sin(angle), np.cos(angle)))
        lateral = np.array((1.0, 0.0, 0.0))
        spoke_center = np.array((outer_x, center[1], center[2])) + radial * 0.145
        spoke_boxes.append((spoke_center, np.vstack((lateral, tangent, radial)), (0.012, 0.018, 0.125)))
    boxes_mesh(f"wheel_{label}_ten_spokes", spoke_boxes, rim, label)
    cylinder_x(f"wheel_{label}_hub", (outer_x, center[1], center[2]), 0.072, 0.045, rim, label, 32)
    cylinder_x(f"wheel_{label}_rotor", (outer_x - side * 0.025, center[1], center[2]), 0.190, 0.014, rotor, label, 48)
    v13.add_torus(
        f"wheel_{label}_rim_lip", (outer_x, center[1], center[2]), 0.265, 0.014, rim,
        rotation=(0, np.pi / 2, 0), major_segments=64, minor_segments=8,
    )["v13_wheel_label"] = label


def remove_black_upper_shell() -> None:
    for obj in list(bpy.data.objects):
        lower = obj.name.lower()
        if lower.startswith("glass_") or lower in {"roof_rails", "spoiler", "mirror_l", "mirror_r"}:
            bpy.data.objects.remove(obj, do_unlink=True)
    body = bpy.data.objects.get("body")
    if body is None:
        raise ValueError("black SUV source body is missing")
    bpy.ops.object.select_all(action="DESELECT")
    body.select_set(True)
    bpy.context.view_layer.objects.active = body
    for vertex in body.data.vertices:
        vertex.select = vertex.co.z > 1.14
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.delete(type="VERT")
    bpy.ops.object.mode_set(mode="OBJECT")
    body.select_set(False)
    body.data.update()


def build_black(profile: dict) -> None:
    paint = v13.material("v14_black_paint", "paint", tuple(profile["paint"]))
    glass = v13.material("v14_optical_glass", "glass", (0.008, 0.020, 0.028, 0.34))
    gap = v13.material("v14_panel_gap", "trim", (0.0005, 0.0005, 0.0005, 1.0))
    trim = v13.material("v14_anodized_trim", "metal", (0.12, 0.14, 0.16, 1.0))
    tire = v13.material("v14_tire_rubber", "tire", (0.004, 0.0045, 0.005, 1.0))
    rim = v13.material("v14_multispoke_rim", "rim", (0.065, 0.075, 0.085, 1.0))
    rotor = v13.material("v14_rotor_metal", "rim", (0.055, 0.065, 0.075, 1.0))
    front_light = v13.material("v14_front_light", "light_front", (0.82, 0.92, 1.0, 1.0))
    rear_light = v13.material("v14_rear_light", "light_rear", (0.68, 0.003, 0.001, 1.0))
    underbody = v13.material("v14_underbody", "underbody", (0.012, 0.014, 0.016, 1.0))
    metal = v13.material("v14_exhaust_metal", "metal", (0.20, 0.22, 0.24, 1.0))
    stripe = v13.material("v14_twin_white_stripe", "stripe", (0.90, 0.92, 0.94, 1.0))

    remove_black_upper_shell()
    curved_roof("body_roof_single_shell", paint)
    for name, record in GLASS.items():
        prism(f"glass_{name}", record["corners"], 0.012, glass)
    # Close all six structural glass openings with physical frames. The roof
    # rails continue to the D pillars so the cabin reads as a wagon, not a bed.
    beam("body_windshield_header", (-0.82, 0.52, 1.79), (0.82, 0.52, 1.79), 0.055, paint)
    beam("body_windshield_cowl", (-0.84, 0.74, 1.17), (0.84, 0.74, 1.17), 0.060, paint)
    beam("body_windshield_edge_l", (-0.78, 0.74, 1.18), (-0.72, 0.51, 1.78), 0.065, paint)
    beam("body_windshield_edge_r", (0.78, 0.74, 1.18), (0.72, 0.51, 1.78), 0.065, paint)
    beam("body_rear_window_header", (-0.78, -2.145, 1.78), (0.78, -2.145, 1.78), 0.065, paint)
    beam("body_rear_window_sill", (-0.78, -2.16, 1.21), (0.78, -2.16, 1.21), 0.060, paint)
    beam("body_rear_window_edge_l", (-0.70, -2.155, 1.24), (-0.66, -2.145, 1.73), 0.060, paint)
    beam("body_rear_window_edge_r", (0.70, -2.155, 1.24), (0.66, -2.145, 1.73), 0.060, paint)
    for side in (-1.0, 1.0):
        label = "l" if side < 0 else "r"
        beam(f"body_roof_longitudinal_{label}", (0.89 * side, 0.55, 1.82), (0.89 * side, -2.02, 1.82), 0.060, paint)
        beam(f"body_a_roof_joint_{label}", (0.995 * side, 0.66, 1.79), (0.86 * side, 0.51, 1.86), 0.090, paint)
        beam(f"body_d_pillar_{label}", (0.94 * side, -1.90, 1.18), (0.89 * side, -1.98, 1.82), 0.075, paint)
        if side < 0:
            tail_side = [(-0.915, -1.22, 1.23), (-0.915, -1.88, 1.23), (-0.915, -1.82, 1.74), (-0.915, -1.25, 1.74)]
        else:
            tail_side = [(0.915, -1.88, 1.23), (0.915, -1.22, 1.23), (0.915, -1.25, 1.74), (0.915, -1.82, 1.74)]
        prism(f"glass_tail_side_{label}", tail_side, 0.012, glass)
        beam(f"body_tail_side_sill_{label}", (0.95 * side, -1.20, 1.19), (0.95 * side, -1.91, 1.19), 0.050, paint)
    beam("body_rear_roof_lip", (0.0, -2.01, 1.87), (0.0, -2.14, 1.80), 0.095, paint)

    # Door skins are thin trapezoids, not stacked cubes. Panel gaps remain
    # separate dark geometry so they survive close moving highlights.
    for side in (-1.0, 1.0):
        x = 0.995 * side
        if side < 0:
            front = [(x, 0.70, 0.47), (x, -0.14, 0.47), (x, -0.12, 1.18), (x, 0.66, 1.18)]
            rear = [(x, -0.17, 0.47), (x, -1.20, 0.47), (x, -1.18, 1.18), (x, -0.20, 1.18)]
        else:
            front = [(x, -0.14, 0.47), (x, 0.70, 0.47), (x, 0.66, 1.18), (x, -0.12, 1.18)]
            rear = [(x, -1.20, 0.47), (x, -0.17, 0.47), (x, -0.20, 1.18), (x, -1.18, 1.18)]
        prism(f"body_front_door_{'l' if side < 0 else 'r'}", front, 0.025, paint)
        prism(f"body_rear_door_{'l' if side < 0 else 'r'}", rear, 0.025, paint)
        for y, pillar in ((0.66, "a"), (-0.15, "b"), (-1.18, "c")):
            beam(f"body_{pillar}_pillar_{'l' if side < 0 else 'r'}", (x, y, 1.18), (x, y - 0.03, 1.79), 0.055, paint)
        beam(f"trim_beltline_{'l' if side < 0 else 'r'}", (0.956 * side, 0.72, 1.19), (0.956 * side, -1.23, 1.19), 0.032, trim)
        beam(f"gap_b_pillar_{'l' if side < 0 else 'r'}", (0.955 * side, -0.155, 0.48), (0.955 * side, -0.155, 1.17), 0.013, gap)
        beam(f"body_side_step_{'l' if side < 0 else 'r'}", (0.985 * side, 0.86, 0.34), (0.985 * side, -1.34, 0.34), 0.075, trim)
        for y, door in ((0.42, "front"), (-0.72, "rear")):
            v13.add_cube(f"trim_{door}_handle_{'l' if side < 0 else 'r'}", (0.975 * side, y, 1.08), (0.035, 0.18, 0.045), trim, 0.014)
        # Mirrors have a painted shell and a distinct optical surface.
        v13.add_cube(f"body_mirror_shell_{'l' if side < 0 else 'r'}", (0.98 * side, 0.50, 1.45), (0.08, 0.26, 0.14), paint, 0.035)
        prism(
            f"glass_mirror_{'l' if side < 0 else 'r'}",
            [(1.021 * side, 0.59, 1.40), (1.021 * side, 0.41, 1.40), (1.021 * side, 0.42, 1.49), (1.021 * side, 0.58, 1.49)],
            0.008, glass,
        )
        half_arch(f"body_fender_front_{'l' if side < 0 else 'r'}", side, profile["target_axles"]["front"], paint)
        half_arch(f"body_fender_rear_{'l' if side < 0 else 'r'}", side, profile["target_axles"]["rear"], paint)

        # Continuous quarter panels close the gaps left by removing the old
        # crossover cabin while leaving the tyre opening physically clear.
        outer = 0.992 * side
        panels = [
            ("front_rear", [(outer, 0.73, 0.45), (outer, 1.04, 0.45), (outer, 1.04, 1.12), (outer, 0.73, 1.16)]),
            ("front_top", [(outer, 1.03, 0.80), (outer, 1.90, 0.80), (outer, 1.91, 1.08), (outer, 1.03, 1.13)]),
            ("front_nose", [(outer, 1.89, 0.44), (outer, 2.24, 0.47), (outer, 2.24, 0.84), (outer, 1.91, 1.08)]),
            ("rear_front", [(outer, -0.92, 0.78), (outer, -0.98, 1.13), (outer, -1.18, 1.16), (outer, -1.18, 0.78)]),
            ("rear_top", [(outer, -1.88, 0.80), (outer, -0.96, 0.80), (outer, -1.18, 1.16), (outer, -1.88, 1.08)]),
            ("rear_tail", [(outer, -2.16, 0.46), (outer, -1.88, 0.44), (outer, -1.88, 1.08), (outer, -2.16, 0.88)]),
        ]
        if side > 0:
            panels = [(name, list(reversed(corners))) for name, corners in panels]
        for panel_name, corners in panels:
            prism(f"body_quarter_{panel_name}_{'l' if side < 0 else 'r'}", corners, 0.022, paint)

    # Curved bonnet and strong single roof retain the reference silhouette.
    curved_hood("body_curved_hood", paint)
    prism("body_tailgate_lower", [(-0.83, -2.17, 0.48), (0.83, -2.17, 0.48), (0.80, -2.16, 1.23), (-0.80, -2.16, 1.23)], 0.025, paint)
    prism("body_tailgate_left_surround", [(-0.83, -2.16, 1.20), (-0.70, -2.16, 1.22), (-0.66, -2.15, 1.76), (-0.79, -2.15, 1.80)], 0.025, paint)
    prism("body_tailgate_right_surround", [(0.70, -2.16, 1.22), (0.83, -2.16, 1.20), (0.79, -2.15, 1.80), (0.66, -2.15, 1.76)], 0.025, paint)
    # A connected fascia carries the grille and round lamps; the lights are
    # no longer unsupported discs floating ahead of the bonnet.
    v13.add_cube("body_front_fascia_header", (0, 2.275, 1.00), (1.62, 0.08, 0.14), paint, 0.035)
    v13.add_cube("body_front_fascia_l", (-0.88, 2.275, 0.74), (0.20, 0.08, 0.58), paint, 0.035)
    v13.add_cube("body_front_fascia_r", (0.88, 2.275, 0.74), (0.20, 0.08, 0.58), paint, 0.035)
    v13.add_cube("body_front_bumper", (0, 2.275, 0.43), (1.82, 0.12, 0.18), paint, 0.055)
    v13.add_cube("body_rear_bumper", (0, -2.145, 0.40), (1.83, 0.10, 0.16), paint, 0.045)
    for side in (-1.0, 1.0):
        v13.add_cube(f"metal_tailgate_hinge_{side:+.0f}", (0.67 * side, -2.185, 0.82), (0.065, 0.020, 0.15), trim, 0.018)
    v13.add_cube("trim_tailgate_handle", (0, -2.188, 1.15), (0.24, 0.020, 0.055), trim, 0.018)
    for x in (-0.145, 0.145):
        prism(f"stripe_hood_{x:+.3f}", [(x - 0.06, 2.14, 0.885), (x + 0.06, 2.14, 0.885), (x + 0.06, 0.78, 0.975), (x - 0.06, 0.78, 0.975)], 0.007, stripe)
        prism(f"stripe_roof_{x:+.3f}", [(x - 0.06, 0.52, 1.914), (x + 0.06, 0.52, 1.914), (x + 0.06, -2.00, 1.900), (x - 0.06, -2.00, 1.900)], 0.006, stripe)

    # Multi-layer front lamps and open metal grille. No large emissive blocks.
    v13.add_cube("trim_front_grille_frame", (0, 2.302, 0.72), (1.34, 0.045, 0.48), gap, 0.025)
    for x in np.linspace(-0.56, 0.56, 9):
        beam(f"metal_grille_vertical_{x:+.2f}", (x, 2.329, 0.52), (x, 2.329, 0.91), 0.018, trim)
    for z in (0.57, 0.69, 0.81):
        beam(f"metal_grille_horizontal_{z:.2f}", (-0.58, 2.330, z), (0.58, 2.330, z), 0.016, trim)
    v13.add_cube("trim_front_badge_blank", (0, 2.334, 0.72), (0.20, 0.012, 0.09), trim, 0.022)
    for side in (-1.0, 1.0):
        x = 0.61 * side
        v13.add_cylinder(f"light_front_lens_{'l' if side < 0 else 'r'}", (x, 2.326, 0.87), 0.178, 0.025, front_light, 64)
        v13.add_torus(
            f"metal_headlight_bezel_{'l' if side < 0 else 'r'}", (x, 2.325, 0.87), 0.185, 0.014, trim,
            rotation=(np.pi / 2, 0, 0), major_segments=64, minor_segments=8,
        )
        v13.add_torus(
            f"light_front_drl_{'l' if side < 0 else 'r'}", (x, 2.331, 0.87), 0.145, 0.008, front_light,
            rotation=(np.pi / 2, 0, 0), major_segments=64, minor_segments=8,
        )
        inner, outer = 0.77 * side, 0.91 * side
        x0, x1 = sorted((inner, outer))
        prism(f"light_rear_cluster_{'l' if side < 0 else 'r'}",
              [(x0, -2.175, 0.60), (x1, -2.175, 0.60), (x1, -2.175, 0.88), (x0, -2.175, 0.88)],
              0.014, rear_light)
        for z in (0.68, 0.79):
            beam(f"light_rear_divider_{side:+.0f}_{z:.2f}", (0.79 * side, -2.184, z), (0.89 * side, -2.184, z), 0.009, trim)

    # Two real wiper arms sit on the windshield plane.
    beam("metal_wiper_left", (-0.46, 0.758, 1.22), (-0.08, 0.615, 1.55), 0.018, trim)
    beam("metal_wiper_right", (0.46, 0.758, 1.22), (0.10, 0.615, 1.55), 0.018, trim)

    # Wheel-facing geometry shares the exact V13 rotation centres.
    for label in ("fl", "fr", "rl", "rr"):
        side = -1.0 if label.endswith("l") else 1.0
        axle = "front" if label.startswith("f") else "rear"
        center = (side * profile["target_wheel_x"], profile["target_axles"][axle], profile["target_wheel_radius"])
        wheel_detail(label, center, side, tire, rim, rotor)
        beam(f"underbody_{label}_lower_arm", (side * 0.36, center[1], 0.36), (side * 0.78, center[1], 0.34), 0.045, underbody)
        beam(f"underbody_{label}_damper", (side * 0.72, center[1], 0.42), (side * 0.60, center[1], 0.84), 0.052, metal)

    v13.add_cube("underbody_skid_plate", (0, 0.05, 0.285), (1.25, 2.68, 0.07), underbody, 0.035)
    for axle, y in profile["target_axles"].items():
        beam(f"underbody_{axle}_axle", (-0.78, y, 0.36), (0.78, y, 0.36), 0.065, underbody)
        v13.add_cube(f"underbody_{axle}_differential", (0, y, 0.36), (0.34, 0.30, 0.24), underbody, 0.07)
    for side in (-1.0, 1.0):
        v13.add_cylinder(f"metal_exhaust_pipe_{side:+.0f}", (0.42 * side, -0.72, 0.30), 0.038, 2.70, metal, 24)
        v13.add_cylinder(f"metal_exhaust_tip_{side:+.0f}", (0.42 * side, -2.115, 0.31), 0.062, 0.16, metal, 32)

    # Rear spare tyre has tread, sidewall, cover depth and exhaust clearance.
    # Exact 0.70 m outer diameter; the larger painted cover makes its scale
    # legible against the now full-height tailgate.
    v13.add_torus("tire_rear_spare", (0, -2.08, 0.98), 0.280, 0.070, tire, rotation=(np.pi / 2, 0, 0), major_segments=72, minor_segments=16)
    spare_boxes = []
    for index in range(40):
        angle = 2 * np.pi * index / 40
        center = np.array((0.0, -2.08, 0.98)) + np.array((0.345 * np.cos(angle), 0.0, 0.345 * np.sin(angle)))
        axes = np.vstack(((0, 1, 0), (-np.sin(angle), 0, np.cos(angle)), (np.cos(angle), 0, np.sin(angle))))
        spare_boxes.append((center, axes, (0.035, 0.025, 0.010)))
    boxes_mesh("tire_rear_spare_tread", spare_boxes, tire)
    v13.add_cylinder("body_rear_spare_cover", (0, -2.165, 0.98), 0.325, 0.045, paint, 64)
    v13.add_torus("metal_rear_spare_ring", (0, -2.184, 0.98), 0.305, 0.014, trim, rotation=(np.pi / 2, 0, 0), major_segments=64, minor_segments=8)
    v13.add_cylinder("trim_rear_badge_blank", (0, -2.195, 0.98), 0.065, 0.010, trim, 32)
    v13.add_cube("trim_rear_plate_blank", (0, -2.188, 0.48), (0.46, 0.018, 0.18), trim, 0.025)
    round_body_panels()


def pretag_yellow_wheels(profile: dict) -> dict[str, int]:
    counts: Counter[str] = Counter()
    for obj in v13.mesh_objects():
        points = v13.world_positions(obj)
        low, high = points.min(axis=0), points.max(axis=0)
        center, extent = (low + high) * 0.5, high - low
        materials = " ".join(mat.name.lower() for mat in obj.data.materials if mat)
        spatial = abs(center[0]) > 2.4 and (center[1] > 3.0 or center[1] < -4.0) and extent[0] < 2.2 and extent[1] < 4.0
        mechanical = any(token in materials for token in ("tyre", "tire", "caliper", "chrome", "gloss_black"))
        if not (spatial and mechanical):
            continue
        label = ("f" if center[1] > 0 else "r") + ("r" if center[0] > 0 else "l")
        obj["v13_wheel_label"] = label
        counts[label] += 1
    if set(counts) != {"fl", "fr", "rl", "rr"}:
        raise ValueError(f"failed to recover all Huracan wheel groups: {dict(counts)}")
    return dict(counts)


def configure_yellow(profile: dict) -> None:
    colour = tuple(profile["paint"])
    for mat in bpy.data.materials:
        lower = mat.name.lower()
        if "paint" in lower or "huracanevo" in lower or "huracan_evo" in lower:
            v13.set_material(mat, colour, 0.74, 0.13)
        elif "red_glass" in lower or "darkred" in lower:
            v13.set_material(mat, (0.62, 0.002, 0.001, 1.0), 0.05, 0.11)
            mat.name = "light_rear_" + mat.name.replace("Glass", "Lens")
        elif "rli1" in lower:
            mat.name = "light_rear_" + mat.name
        elif "orange_glass" in lower:
            mat.name = "light_front_amber_lens"
        elif "performantespyderlight" in lower or "leds" in lower:
            mat.name = "light_front_" + mat.name
    tail = v13.material("light_rear_v14_yellow_lens", "light_rear", (0.72, 0.002, 0.001, 1.0))
    trim = v13.material("v14_yellow_tail_trim", "trim", (0.008, 0.010, 0.012, 1.0))
    prism("light_rear_yellow_left", [(-0.72, -2.107, 0.62), (-0.35, -2.107, 0.625), (-0.37, -2.107, 0.675), (-0.70, -2.107, 0.67)], 0.008, tail)
    prism("light_rear_yellow_right", [(0.35, -2.107, 0.625), (0.72, -2.107, 0.62), (0.70, -2.107, 0.67), (0.37, -2.107, 0.675)], 0.008, tail)
    prism("light_rear_yellow_center", [(-0.24, -2.109, 0.665), (0.24, -2.109, 0.665), (0.22, -2.109, 0.687), (-0.22, -2.109, 0.687)], 0.006, tail)


def texture_bindings(output: Path) -> dict:
    texture_dir = output / "textures"
    texture_dir.mkdir(parents=True, exist_ok=True)
    image_files, bindings = {}, []
    for index, image in enumerate(bpy.data.images):
        if image.size[0] <= 0 or image.size[1] <= 0:
            continue
        safe = re.sub(r"[^a-zA-Z0-9._-]+", "-", image.name).strip("-") or f"image-{index:03d}"
        destination = texture_dir / f"{index:03d}-{safe}.png"
        try:
            image.save_render(str(destination.resolve()))
        except RuntimeError:
            continue
        image_files[image.name] = {
            "path": str(destination.relative_to(output)), "width": int(image.size[0]), "height": int(image.size[1]),
            "bytes": destination.stat().st_size, "sha256": sha256(destination),
        }
    for material_index, mat in enumerate(bpy.data.materials):
        if not mat.use_nodes or not mat.node_tree:
            continue
        for node in mat.node_tree.nodes:
            if node.type != "TEX_IMAGE" or node.image is None or node.image.name not in image_files:
                continue
            targets = sorted({link.to_socket.name for link in node.outputs for link in link.links})
            bindings.append({
                "source_material_id": material_index, "material": mat.name, "image": node.image.name,
                "file": image_files[node.image.name]["path"], "targets": targets,
            })
    record = {"images": image_files, "bindings": bindings}
    texture_manifest = output / "texture-manifest.json"
    texture_manifest.write_text(json.dumps(record, indent=2) + "\n")
    return {"count": len(image_files), "bindings": len(bindings), "manifest": texture_manifest.name}


def write_glass_contract(output: Path, mesh: dict, npz_path: Path) -> Path:
    part_ids = {part["name"]: part["id"] for part in mesh["parts"]}
    arrays = np.load(npz_path)
    records = {}
    for name, record in GLASS.items():
        corners = np.asarray(record["corners"], np.float64)
        normal = np.cross(corners[1] - corners[0], corners[3] - corners[0])
        normal /= max(float(np.linalg.norm(normal)), 1e-12)
        part_id = part_ids[f"glass_{name}"]
        material_ids = np.unique(arrays["source_material_id"][arrays["part_id"] == part_id]).astype(int).tolist()
        records[name] = {
            "corners": {
                "bottom_left": corners[0].tolist(), "bottom_right": corners[1].tolist(),
                "top_left": corners[3].tolist(), "top_right": corners[2].tolist(),
            },
            "normal_local": normal.tolist(), "part_id": part_id, "surface_id": 2,
            "source_material_ids": material_ids, "structure_channel": record["structure_channel"],
        }
    result = {
        "coordinate_convention": "+X right,+Y front,+Z up; metres; ground z=0",
        "corner_order": ["bottom_left", "bottom_right", "top_left", "top_right"],
        "surface_id": 2, "surfaces": records,
    }
    path = output / "glass-surfaces.json"
    path.write_text(json.dumps(result, indent=2) + "\n")
    return path


def build_material_record(output: Path, profile: dict, source_materials: list) -> tuple[Path, Path, dict]:
    palette = dict(v13.PALETTE)
    palette["paint"] = (profile["paint"], 0.74, 0.13)
    palette_path = output / "pbr-palette.png"
    v13.write_palette_png(palette_path, palette)
    materials = {
        "surfaces": [{
            "id": index, "name": name,
            "atlas_uv": [(index * 8 + 4) / (8 * len(v13.SURFACES)), 0.5],
            "base_color": palette[name][0], "metallic": palette[name][1], "roughness": palette[name][2],
        } for index, name in enumerate(v13.SURFACES)],
        "source_materials": source_materials,
        "merge_policy": "V13-compatible one-VAO palette; source material ids, UV0 and extracted texture bindings remain available",
        "stable_ids": {"glass": 2, "tire": 3, "rim": 4, "brake": 5, "light_front": 6, "light_rear": 7},
    }
    material_path = output / "materials.json"
    material_path.write_text(json.dumps(materials, indent=2) + "\n")
    return material_path, palette_path, palette


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("profile", choices=("black-suv", "yellow-supercar"))
    parser.add_argument("--output-root", type=Path, default=HERE / "outputs")
    args = parser.parse_args()
    profile = json.loads(PROFILES.read_text())[args.profile]
    source = ROOT / profile["source"]
    if not source.is_file():
        raise FileNotFoundError(source)
    if profile.get("expected_sha256") and sha256(source) != profile["expected_sha256"]:
        raise ValueError(f"source hash does not match pinned {args.profile} asset")

    output = args.output_root / args.profile
    output.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source.resolve()))
    source_object_count = len(v13.mesh_objects())
    recovered_wheels = None
    if args.profile == "yellow-supercar":
        recovered_wheels = pretag_yellow_wheels(profile)
    v13.bake_geometry(profile)
    if args.profile == "black-suv":
        build_black(profile)
    else:
        configure_yellow(profile)
    bpy.context.view_layer.update()

    source_materials = v13.source_materials()
    texture_record = texture_bindings(output)
    mesh_path = output / "render-mesh.npz"
    mesh = v13.export_render_mesh(mesh_path, profile)
    # Prior exporter sees "rim_fr" inside "trim_front". Never mount fascia and handles on the hub.
    for part in mesh["parts"]:
        if part["name"].startswith("trim_front_"):
            part["wheel"] = None
    material_path, palette_path, _ = build_material_record(output, profile, source_materials)
    glass_path = write_glass_contract(output, mesh, mesh_path) if args.profile == "black-suv" else None
    wheel_centers = {
        label: [
            (-1 if label.endswith("l") else 1) * profile["target_wheel_x"],
            profile["target_axles"]["front" if label.startswith("f") else "rear"],
            profile["target_wheel_radius"],
        ] for label in ("fl", "fr", "rl", "rr")
    }
    manifest = {
        "name": args.profile, "version": 14,
        "source": profile["source"], "source_name": profile["source_name"],
        "source_url": profile["source_url"], "source_repository": profile.get("source_repository"),
        "source_sha256": sha256(source), "license": profile["license"],
        "attribution": profile.get("attribution"), "source_mesh_objects": source_object_count,
        "coordinate_convention": "+X right,+Y front,+Z up; metres; ground z=0",
        "v13_contract_compatible": True,
        "target": {
            "bounds": profile["target_bounds"], "axles": profile["target_axles"],
            "wheel_x": profile["target_wheel_x"], "wheel_radius": profile["target_wheel_radius"],
            "wheel_centers": wheel_centers,
        },
        "mesh": mesh, "recovered_source_wheel_parts": recovered_wheels,
        "semantic_tables": {"surface": list(v13.SURFACES), "damage_zone": list(v13.DAMAGE_ZONES)},
        "glass_contract": glass_path.name if glass_path else None,
        "textures": texture_record,
        "structure_interface": {
            "cage_bounds": [[-0.96, -2.22, 0.28], [0.96, 2.22, 1.88]] if args.profile == "black-suv" else None,
            "undertray_z": 0.28 if args.profile == "black-suv" else None,
            "binding": "damage_zone_id and part_id preserve the V13 lookup contract",
        },
        "limitations": profile["limitations"], "outputs": {},
    }
    outputs = [mesh_path, material_path, palette_path, output / "texture-manifest.json"]
    if glass_path:
        outputs.append(glass_path)
    for path in outputs:
        manifest["outputs"][path.name] = {"bytes": path.stat().st_size, "sha256": sha256(path)}
    manifest_path = output / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({
        "profile": args.profile, "vertices": mesh["vertices"], "triangles": mesh["triangles"],
        "bounds": mesh["bounds"], "parts": len(mesh["parts"]), "textures": texture_record,
    }, indent=2))


if __name__ == "__main__":
    main()
