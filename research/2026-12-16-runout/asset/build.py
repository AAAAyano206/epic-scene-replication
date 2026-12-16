#!/usr/bin/env python3
"""Convert licensed local vehicle GLBs into one-draw ModernGL geometry.

Run with Blender's Python (`.runtime/gl/bin/python`). The render stream is
de-indexed so every triangle carries complete position, normal and UV data.
Semantic ids let one shader select a compact PBR palette and articulate wheels.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import zlib
from collections import Counter
from pathlib import Path

import bpy
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PROFILES = HERE / "profiles.json"
SURFACES = (
    "paint", "stripe", "glass", "tire", "rim", "brake", "light_front",
    "light_rear", "underbody", "interior", "trim", "metal",
)
DAMAGE_ZONES = (
    "rigid", "front_crush", "rear_crush", "side_left", "side_right", "roof",
    "glass", "wheel_fl", "wheel_fr", "wheel_rl", "wheel_rr",
    "right_front_corner", "left_front_corner", "front_bumper", "left_sill",
    "roof_left", "windscreen",
)
PALETTE = {
    "paint": ([0.02, 0.02, 0.02, 1.0], 0.78, 0.14),
    "stripe": ([0.91, 0.93, 0.94, 1.0], 0.32, 0.24),
    "glass": ([0.015, 0.028, 0.035, 0.36], 0.05, 0.055),
    "tire": ([0.006, 0.007, 0.007, 1.0], 0.0, 0.64),
    "rim": ([0.035, 0.04, 0.048, 1.0], 0.9, 0.18),
    "brake": ([0.18, 0.025, 0.012, 1.0], 0.72, 0.28),
    "light_front": ([0.88, 0.94, 1.0, 1.0], 0.0, 0.08),
    "light_rear": ([0.62, 0.008, 0.004, 1.0], 0.05, 0.12),
    "underbody": ([0.014, 0.015, 0.017, 1.0], 0.62, 0.44),
    "interior": ([0.018, 0.012, 0.01, 1.0], 0.0, 0.48),
    "trim": ([0.012, 0.014, 0.017, 1.0], 0.5, 0.24),
    "metal": ([0.22, 0.24, 0.26, 1.0], 0.96, 0.2),
}


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def write_palette_png(path: Path, palette: dict) -> None:
    """Write a dependency-free RGBA PNG with one 8x8 swatch per surface."""
    width, height = 8 * len(SURFACES), 8
    rgba = np.zeros((height, width, 4), np.uint8)
    for index, name in enumerate(SURFACES):
        colour = np.clip(np.asarray(palette[name][0]) * 255.0 + 0.5, 0, 255).astype(np.uint8)
        rgba[:, index * 8:(index + 1) * 8] = colour
    raw = b"".join(b"\0" + row.tobytes() for row in rgba)

    def chunk(kind: bytes, data: bytes) -> bytes:
        checksum = zlib.crc32(kind + data) & 0xFFFFFFFF
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", checksum)

    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b"")
    )


def mesh_objects() -> list[bpy.types.Object]:
    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH" and len(obj.data.vertices)]


def world_positions(obj: bpy.types.Object) -> np.ndarray:
    values = np.empty(len(obj.data.vertices) * 3, np.float32)
    obj.data.vertices.foreach_get("co", values)
    local = values.reshape(-1, 3).astype(np.float64)
    matrix = np.asarray(obj.matrix_world, np.float64).reshape(4, 4)
    return local @ matrix[:3, :3].T + matrix[:3, 3]


def ancestor_names(obj: bpy.types.Object) -> list[str]:
    names = [obj.name]
    parent = obj.parent
    while parent is not None:
        names.append(parent.name)
        parent = parent.parent
    return names


def wheel_label(obj: bpy.types.Object) -> str | None:
    stored = obj.get("v13_wheel_label")
    if stored:
        return str(stored)
    joined = " ".join(ancestor_names(obj)).lower().replace("-", "_")
    aliases = {
        "fl": ("wheel_fl", "caliper_fl", "rim_fl"),
        "fr": ("wheel_fr", "caliper_fr", "rim_fr"),
        "rl": ("wheel_rl", "caliper_rl", "rim_rl"),
        "rr": ("wheel_rr", "caliper_rr", "rim_rr"),
    }
    for label, tokens in aliases.items():
        if any(token in joined for token in tokens):
            return label
    return None


def source_materials() -> list[dict[str, object]]:
    return [{
        "name": mat.name,
        "base_color": [round(float(value), 6) for value in mat.diffuse_color],
        "metallic": round(float(mat.metallic), 6),
        "roughness": round(float(mat.roughness), 6),
        "use_nodes": bool(mat.use_nodes),
    } for mat in bpy.data.materials]


def surface_role(material: str, obj: bpy.types.Object) -> str:
    text = (material + " " + " ".join(ancestor_names(obj))).lower()
    if "stripe" in text:
        return "stripe"
    if "glass" in text or "windshield" in text or "window" in text:
        return "glass"
    if "tire" in text or "tyre" in text or "rubber" in text:
        return "tire"
    if "trim" not in text and any(token in text for token in ("rim", "wheel", "nuts", "centre", "hub")):
        return "rim"
    if any(token in text for token in ("brake", "caliper", "disc")):
        return "brake"
    if any(token in text for token in ("taillight", "tail_light", "light_rear", "rear_light", "rear_lamp", "brake_light", "lamp_red", "lens_red")):
        return "light_rear"
    if any(token in text for token in ("headlight", "light_front", "light_drl", "projector", "led")):
        return "light_front"
    if "underbody" in text or "underside" in text or "bays" in text:
        return "underbody"
    if any(token in text for token in ("interior", "leather", "carpet", "steering", "screen", "suede")):
        return "interior"
    if any(token in text for token in ("paint", "body", "bonnet", "boot", "door", "hood", "roof", "wing_skin")):
        return "paint"
    if any(token in text for token in ("chrome", "metal", "exhaust", "mirror_glass")):
        return "metal"
    return "trim"


def canonical_points(points: np.ndarray, profile: dict) -> np.ndarray:
    return points * np.asarray(profile["axis_sign"], np.float64)


def piecewise(values: np.ndarray, src: list[float], dst: list[float]) -> np.ndarray:
    return np.interp(values, np.asarray(src, np.float64), np.asarray(dst, np.float64))


def body_map(points: np.ndarray, profile: dict) -> np.ndarray:
    points = canonical_points(points, profile)
    source_low = np.asarray(profile["source_bounds"][0], np.float64)
    source_high = np.asarray(profile["source_bounds"][1], np.float64)
    signs = np.asarray(profile["axis_sign"], np.float64)
    corners = np.vstack((source_low * signs, source_high * signs))
    low, high = corners.min(axis=0), corners.max(axis=0)
    target_low = np.asarray(profile["target_bounds"][0], np.float64)
    target_high = np.asarray(profile["target_bounds"][1], np.float64)
    sx, tx = float(profile["source_wheel_x"]), float(profile["target_wheel_x"])
    source_axles, target_axles = profile["source_axles"], profile["target_axles"]
    points[:, 0] = piecewise(points[:, 0], [low[0], -sx, sx, high[0]], [target_low[0], -tx, tx, target_high[0]])
    points[:, 1] = piecewise(
        points[:, 1], [low[1], source_axles["rear"], source_axles["front"], high[1]],
        [target_low[1], target_axles["rear"], target_axles["front"], target_high[1]],
    )
    points[:, 2] = piecewise(
        points[:, 2], [low[2], profile["source_wheel_z"], high[2]],
        [target_low[2], profile["target_wheel_radius"], target_high[2]],
    )
    return points


def wheel_map(points: np.ndarray, profile: dict, label: str) -> np.ndarray:
    points = canonical_points(points, profile)
    side = -1.0 if label.endswith("l") else 1.0
    axle = "front" if label.startswith("f") else "rear"
    source_center = np.array([side * profile["source_wheel_x"], profile["source_axles"][axle], profile["source_wheel_z"]])
    target_center = np.array([side * profile["target_wheel_x"], profile["target_axles"][axle], profile["target_wheel_radius"]])
    radius_scale = profile["target_wheel_radius"] / profile["source_wheel_radius"]
    offset = points - source_center
    offset[:, 0] *= profile["target_wheel_x"] / profile["source_wheel_x"]
    offset[:, 1:] *= radius_scale
    mapped = offset + target_center
    mapped[:, 2] = np.maximum(mapped[:, 2], 0.0)
    return mapped


def bake_geometry(profile: dict) -> None:
    for obj in mesh_objects():
        label = wheel_label(obj)
        mapped = wheel_map(world_positions(obj), profile, label) if label else body_map(world_positions(obj), profile)
        # glTF may instance one wheel mesh at multiple node transforms.  Copy
        # before baking or the last wheel would overwrite all four instances.
        obj.data = obj.data.copy()
        if label:
            obj["v13_wheel_label"] = label
        obj.parent = None
        obj.matrix_world.identity()
        for vertex, value in zip(obj.data.vertices, mapped, strict=True):
            vertex.co = value
        obj.data.update()


def set_material(mat, colour, metallic, roughness) -> None:
    mat.diffuse_color, mat.metallic, mat.roughness, mat.use_nodes = colour, metallic, roughness, True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    if bsdf is not None:
        bsdf.inputs["Base Color"].default_value = colour
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.44
            bsdf.inputs["Coat Roughness"].default_value = 0.08


def material(name: str, surface: str, colour=None):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    base, metallic, roughness = PALETTE[surface]
    set_material(mat, tuple(colour or base), metallic, roughness)
    mat["surface_role"] = surface
    return mat


def add_cube(name, center, scale, mat, bevel=0.0):
    bpy.ops.mesh.primitive_cube_add(location=center)
    obj = bpy.context.object
    obj.name, obj.scale = name, (scale[0] * 0.5, scale[1] * 0.5, scale[2] * 0.5)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    if bevel:
        mod = obj.modifiers.new("edge-radius", "BEVEL")
        mod.width, mod.segments = bevel, 3
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=mod.name)
    obj.data.materials.append(mat)
    return obj


def add_cylinder(name, center, radius, depth, mat, vertices=32):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth, location=center, rotation=(np.pi / 2, 0, 0))
    obj = bpy.context.object
    obj.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.data.materials.append(mat)
    return obj


def add_torus(name, center, major_radius, minor_radius, mat, rotation=(0, 0, 0), major_segments=48, minor_segments=10):
    bpy.ops.mesh.primitive_torus_add(
        major_radius=major_radius, minor_radius=minor_radius,
        major_segments=major_segments, minor_segments=minor_segments,
        location=center, rotation=rotation,
    )
    obj = bpy.context.object
    obj.name = name
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    obj.data.materials.append(mat)
    return obj


def add_g_shell(profile: dict) -> None:
    """Add a detailed square off-road shell without copying a marque badge."""
    paint = material("v13_black_paint", "paint", tuple(profile["paint"]))
    glass = material("v13_black_glass", "glass", (0.003, 0.009, 0.012, 0.82))
    trim = material("v13_metal_trim", "metal", (0.18, 0.20, 0.22, 1.0))
    gap = material("v13_panel_gap", "trim", (0.001, 0.001, 0.001, 1.0))
    tire = material("v13_spare_tire", "tire")
    rim = material("v13_wheel_rim", "rim", (0.11, 0.12, 0.13, 1.0))
    light = material("v13_round_headlight", "light_front")
    rear_light = material("v13_rear_light", "light_rear", (0.66, 0.004, 0.002, 1.0))
    stripe = material("v13_twin_white_stripe", "stripe")

    # Remove the crossover roof rails: under non-linear body scaling they read
    # as long aerials. The rebuilt roof gets short gutters and a rear spoiler.
    for obj in list(bpy.data.objects):
        if obj.name.lower() == "roof_rails":
            bpy.data.objects.remove(obj, do_unlink=True)
    add_cube("g_roof_shell", (0, -0.05, 1.835), (1.73, 2.56, 0.13), paint, 0.055)
    add_cube("g_flat_hood", (0, 1.56, 0.88), (1.72, 1.43, 0.12), paint, 0.035)
    add_cube("g_windshield", (0, 0.78, 1.48), (1.61, 0.045, 0.62), glass, 0.025)
    add_cube("g_windshield_top_frame", (0, 0.79, 1.79), (1.72, 0.065, 0.07), paint, 0.02)
    add_cube("g_windshield_bottom_frame", (0, 0.79, 1.17), (1.72, 0.065, 0.07), paint, 0.02)
    add_cube("g_rear_window", (0, -1.30, 1.45), (1.58, 0.045, 0.68), glass, 0.025)
    add_cube("g_rear_spoiler", (0, -1.42, 1.84), (1.70, 0.22, 0.055), paint, 0.025)

    # Four distinct doors and windows. Frames, seams and handles intentionally
    # remain separate parts so close shots do not collapse into a black slab.
    for side in (-1, 1):
        x = 0.915 * side
        add_cube(f"g_front_door_{side:+d}", (x, 0.28, 0.91), (0.035, 0.94, 0.80), paint, 0.018)
        add_cube(f"g_rear_door_{side:+d}", (x, -0.68, 0.91), (0.035, 0.91, 0.80), paint, 0.018)
        add_cube(f"g_front_window_{side:+d}", (x, 0.30, 1.50), (0.038, 0.88, 0.50), glass, 0.018)
        add_cube(f"g_rear_window_side_{side:+d}", (x, -0.66, 1.50), (0.038, 0.82, 0.50), glass, 0.018)
        for y, role in ((0.78, "a"), (-0.18, "b"), (-1.13, "c")):
            add_cube(f"g_{role}_pillar_{side:+d}", (0.932 * side, y, 1.48), (0.06, 0.10, 0.70), paint, 0.018)
        add_cube(f"g_window_upper_frame_{side:+d}", (0.932 * side, -0.18, 1.78), (0.055, 1.98, 0.055), paint, 0.018)
        add_cube(f"g_window_lower_frame_{side:+d}", (0.937 * side, -0.18, 1.205), (0.05, 1.98, 0.055), trim, 0.014)
        add_cube(f"g_beltline_{side:+d}", (0.952 * side, -0.18, 1.17), (0.035, 2.15, 0.035), trim, 0.012)
        add_cube(f"g_door_seam_b_{side:+d}", (0.957 * side, -0.18, 0.83), (0.018, 0.018, 0.88), gap, 0.004)
        add_cube(f"g_sill_{side:+d}", (0.955 * side, -0.16, 0.48), (0.045, 2.28, 0.10), trim, 0.025)
        for y, door in ((0.42, "front"), (-0.62, "rear")):
            add_cube(f"g_{door}_handle_{side:+d}", (0.982 * side, y, 1.09), (0.035, 0.17, 0.045), trim, 0.015)
        add_cube(f"g_roof_gutter_{side:+d}", (0.875 * side, -0.05, 1.88), (0.035, 2.48, 0.045), trim, 0.014)
        for axle, y in profile["target_axles"].items():
            label = ("f" if axle == "front" else "r") + ("r" if side > 0 else "l")
            flare = add_torus(
                f"g_fender_{label}", (0.935 * side, float(y), profile["target_wheel_radius"]),
                0.414, 0.034, paint, rotation=(0, np.pi / 2, 0),
            )
            for vertex in flare.data.vertices:
                vertex.co.z = max(vertex.co.z, 0.055)
            sidewall = add_torus(
                f"wheel_{label}_sidewall", (0.975 * side, float(y), profile["target_wheel_radius"]),
                0.323, 0.028, tire, rotation=(0, np.pi / 2, 0), major_segments=64, minor_segments=12,
            )
            sidewall["v13_wheel_label"] = label
            lip = add_torus(
                f"wheel_{label}_rim_lip", (0.980 * side, float(y), profile["target_wheel_radius"]),
                0.245, 0.016, rim, rotation=(0, np.pi / 2, 0), major_segments=48, minor_segments=8,
            )
            lip["v13_wheel_label"] = label

    add_cube("g_front_grille", (0, 2.285, 0.73), (1.30, 0.055, 0.52), trim, 0.035)
    for x in np.linspace(-0.52, 0.52, 7):
        add_cube(f"g_grille_bar_{x:+.2f}", (float(x), 2.322, 0.73), (0.025, 0.02, 0.44), trim, 0.007)
    add_cube("g_front_badge_blank", (0, 2.330, 0.75), (0.23, 0.018, 0.10), gap, 0.025)
    for side in (-1, 1):
        add_cylinder(f"g_round_headlight_{side:+d}", (0.57 * side, 2.326, 0.87), 0.185, 0.025, light, 48)
        add_torus(f"g_headlight_bezel_{side:+d}", (0.57 * side, 2.323, 0.87), 0.185, 0.016, trim, rotation=(np.pi / 2, 0, 0), major_segments=48, minor_segments=8)
        add_cube(f"g_rear_lamp_{side:+d}", (0.63 * side, -2.177, 0.77), (0.48, 0.025, 0.23), rear_light, 0.045)
        add_cube(f"g_rear_lamp_divider_{side:+d}", (0.63 * side, -2.194, 0.77), (0.025, 0.008, 0.18), gap, 0.004)

    add_torus("g_rear_spare_tire", (0, -2.095, 0.95), 0.285, 0.092, tire, rotation=(np.pi / 2, 0, 0), major_segments=64, minor_segments=16)
    add_cylinder("g_rear_spare_cover", (0, -2.165, 0.95), 0.275, 0.035, paint, 64)
    add_torus("g_rear_spare_cover_ring", (0, -2.178, 0.95), 0.245, 0.018, trim, rotation=(np.pi / 2, 0, 0), major_segments=64, minor_segments=8)
    add_cylinder("g_rear_badge_blank", (0, -2.188, 0.95), 0.075, 0.016, trim, 32)
    for angle in np.linspace(0, 2 * np.pi, 6)[:-1]:
        add_cylinder(
            f"g_spare_bolt_{angle:.2f}", (0.05 * np.cos(angle), -2.190, 0.95 + 0.05 * np.sin(angle)),
            0.012, 0.012, trim, 12,
        )
    for x in (-0.145, 0.145):
        add_cube(f"g_hood_stripe_{x:+.3f}", (x, 1.56, 0.948), (0.13, 1.38, 0.009), stripe, 0.006)
        add_cube(f"g_roof_stripe_{x:+.3f}", (x, -0.05, 1.915), (0.13, 2.66, 0.009), stripe, 0.004)


def add_yellow_tail_lights() -> None:
    rear_light = material("v13_yellow_car_tail_light", "light_rear", (0.72, 0.003, 0.001, 1.0))
    trim = material("v13_yellow_car_tail_trim", "trim", (0.012, 0.014, 0.016, 1.0))
    for side in (-1, 1):
        add_cube(f"yellow_tail_light_{side:+d}", (0.58 * side, -2.105, 0.67), (0.48, 0.025, 0.16), rear_light, 0.035)
        add_cube(f"yellow_tail_light_vent_{side:+d}", (0.58 * side, -2.108, 0.52), (0.42, 0.018, 0.08), trim, 0.025)
    add_cube("yellow_center_brake_light", (0, -2.108, 0.84), (0.56, 0.018, 0.035), rear_light, 0.012)


def configure_paint(profile: dict) -> None:
    colour = tuple(profile["paint"])
    for mat in bpy.data.materials:
        name = mat.name.lower()
        if "paint" in name or name in {"body_color", "_0098_dodgerblue", "blue"}:
            set_material(mat, colour, 0.76, 0.14)


def damage_zone(point: np.ndarray, obj, profile: dict) -> str:
    label = wheel_label(obj)
    if label:
        return f"wheel_{label}"
    x, y, z = (float(v) for v in point)
    text = " ".join(ancestor_names(obj)).lower()
    if profile["procedural_g_shell"]:
        # Priority follows the structure solver's named deformation regions.
        if 2.10 <= y <= 2.34 and 0.25 <= z <= 0.62:
            return "front_bumper"
        if 1.45 <= y <= 2.34 and 0.28 <= z <= 1.25 and abs(x) >= 0.55:
            return "right_front_corner" if x > 0 else "left_front_corner"
        if -1.30 <= y <= 1.60 and 0.25 <= z <= 0.55 and x <= -0.88:
            return "left_sill"
        if -1.60 <= y <= 1.40 and 1.65 <= z <= 1.92 and x <= 0.10:
            return "roof_left"
        if 0.35 <= y <= 0.85 and 1.18 <= z <= 1.82:
            return "windscreen"
    if "glass" in text or "window" in text or "windshield" in text:
        return "glass"
    front, rear = profile["target_axles"]["front"], profile["target_axles"]["rear"]
    if y > front:
        return "front_crush"
    if y < rear:
        return "rear_crush"
    if z > profile["target_bounds"][1][2] * 0.73:
        return "roof"
    if x > profile["target_wheel_x"] * 0.72:
        return "side_right"
    if x < -profile["target_wheel_x"] * 0.72:
        return "side_left"
    return "rigid"


def export_render_mesh(path: Path, profile: dict) -> dict:
    positions, normals, uvs = [], [], []
    surface_ids, source_material_ids, part_ids, damage_ids = [], [], [], []
    parts = []
    source_mat_names = [mat.name for mat in bpy.data.materials]
    source_mat_index = {name: index for index, name in enumerate(source_mat_names)}
    vertex_cursor = 0
    for part_id, obj in enumerate(sorted(mesh_objects(), key=lambda item: item.name)):
        obj.data.calc_loop_triangles()
        loop_uv = obj.data.uv_layers.active.data if obj.data.uv_layers.active else None
        start = vertex_cursor
        label, part_surface_counts = wheel_label(obj), Counter()
        for tri in obj.data.loop_triangles:
            mat = obj.data.materials[tri.material_index] if tri.material_index < len(obj.data.materials) else None
            mat_name = mat.name if mat else ""
            role = surface_role(mat_name, obj)
            part_surface_counts[role] += 1
            for loop_index in tri.loops:
                loop = obj.data.loops[loop_index]
                position = np.asarray(obj.data.vertices[loop.vertex_index].co, np.float32)
                positions.append(position)
                normals.append(np.asarray(loop.normal, np.float32))
                uvs.append(np.asarray(loop_uv[loop_index].uv if loop_uv else (0.0, 0.0), np.float32))
                surface_ids.append(SURFACES.index(role))
                source_material_ids.append(source_mat_index.get(mat_name, 0))
                part_ids.append(part_id)
                damage_ids.append(DAMAGE_ZONES.index(damage_zone(position, obj, profile)))
                vertex_cursor += 1
        parts.append({
            "id": part_id, "name": obj.name, "wheel": label,
            "vertex_start": start, "vertex_count": vertex_cursor - start,
            "surface_triangles": dict(part_surface_counts),
        })
    render_position = np.asarray(positions, np.float32)
    render_normal = np.asarray(normals, np.float32)
    normal_length = np.linalg.norm(render_normal, axis=1)
    bad = normal_length < 1e-6
    if np.any(bad):
        triangle = render_position.reshape(-1, 3, 3)
        face = np.cross(triangle[:, 1] - triangle[:, 0], triangle[:, 2] - triangle[:, 0])
        face_length = np.linalg.norm(face, axis=1, keepdims=True)
        face /= np.maximum(face_length, 1e-12)
        fallback = np.repeat(face, 3, axis=0)
        render_normal[bad] = fallback[bad]
        normal_length = np.linalg.norm(render_normal, axis=1)
    render_normal[normal_length < 1e-6] = (0.0, 0.0, 1.0)
    normal_length = np.linalg.norm(render_normal, axis=1)
    render_normal /= np.maximum(normal_length[:, None], 1e-12)
    packed = {
        "position": render_position,
        "normal": render_normal,
        "uv0": np.asarray(uvs, np.float32),
        "surface_id": np.asarray(surface_ids, np.uint8),
        "source_material_id": np.asarray(source_material_ids, np.uint16),
        "part_id": np.asarray(part_ids, np.uint16),
        "damage_zone_id": np.asarray(damage_ids, np.uint8),
        "coordinate_convention": np.asarray("+X right,+Y front,+Z up; metres; ground z=0"),
    }
    np.savez_compressed(path, **packed)
    xyz = packed["position"]
    return {
        "vertices": len(xyz), "triangles": len(xyz) // 3,
        "bounds": [xyz.min(axis=0).tolist(), xyz.max(axis=0).tolist()],
        "uv_coverage": float(np.count_nonzero(np.linalg.norm(packed["uv0"], axis=1) > 1e-8) / len(xyz)),
        "surfaces": dict(Counter(SURFACES[index] for index in surface_ids)),
        "damage_zones": dict(Counter(DAMAGE_ZONES[index] for index in damage_ids)),
        "parts": parts,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("profile", choices=("black-suv", "yellow-supercar", "ice-blue-sports"))
    parser.add_argument("--output-root", type=Path, default=HERE / "outputs")
    args = parser.parse_args()
    profile = json.loads(PROFILES.read_text())[args.profile]
    source = ROOT / profile["source"]
    if not source.is_file():
        raise FileNotFoundError(source)
    output = args.output_root / args.profile
    output.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(source.resolve()))
    original_materials = source_materials()
    bake_geometry(profile)
    configure_paint(profile)
    if profile["procedural_g_shell"]:
        add_g_shell(profile)
    if args.profile == "yellow-supercar":
        add_yellow_tail_lights()
    bpy.context.view_layer.update()

    mesh_path = output / "render-mesh.npz"
    palette_path = output / "pbr-palette.png"
    material_path = output / "materials.json"
    manifest_path = output / "manifest.json"
    mesh = export_render_mesh(mesh_path, profile)
    palette = dict(PALETTE)
    palette["paint"] = (profile["paint"], 0.76, 0.14)
    write_palette_png(palette_path, palette)
    materials = {
        "surfaces": [{
            "id": index, "name": name,
            "atlas_uv": [(index * 8 + 4) / (8 * len(SURFACES)), 0.5],
            "base_color": palette[name][0], "metallic": palette[name][1],
            "roughness": palette[name][2],
        } for index, name in enumerate(SURFACES)],
        "source_materials": original_materials,
        "merge_policy": "one VAO; surface_id selects a compact material palette; original material ids and UV0 are preserved",
    }
    material_path.write_text(json.dumps(materials, indent=2) + "\n")
    wheel_centers = {
        label: [
            (-1 if label.endswith("l") else 1) * profile["target_wheel_x"],
            profile["target_axles"]["front" if label.startswith("f") else "rear"],
            profile["target_wheel_radius"],
        ] for label in ("fl", "fr", "rl", "rr")
    }
    manifest = {
        "name": args.profile, "source": profile["source"],
        "source_name": profile["source_name"], "source_url": profile["source_url"],
        "source_sha256": sha256(source), "license": profile["license"],
        "attribution": profile.get("attribution"),
        "coordinate_convention": "+X right,+Y front,+Z up; metres; ground z=0",
        "target": {
            "bounds": profile["target_bounds"], "axles": profile["target_axles"],
            "wheel_x": profile["target_wheel_x"], "wheel_radius": profile["target_wheel_radius"],
            "wheel_centers": wheel_centers,
        },
        "mesh": mesh,
        "semantic_tables": {"surface": list(SURFACES), "damage_zone": list(DAMAGE_ZONES)},
        "structure_interface": {
            "cage_bounds": [[-0.96, -2.22, 0.28], [0.96, 2.22, 1.88]] if args.profile == "black-suv" else None,
            "undertray_z": 0.28 if args.profile == "black-suv" else None,
            "binding": "damage_zone_id is stable per render vertex; cage weights are owned by the structure stage",
        },
        "shader_overlays": {"twin_white_stripes": {
            "enabled": args.profile == "black-suv", "local_x_centers": [-0.145, 0.145],
            "width_m": 0.13, "material_surface": "stripe",
            "note": "actual hood and roof stripe geometry is also included",
        }},
        "limitations": profile["limitations"], "outputs": {},
    }
    for path in (mesh_path, palette_path, material_path):
        manifest["outputs"][path.name] = {"bytes": path.stat().st_size, "sha256": sha256(path)}
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n")
    print(json.dumps({"profile": args.profile, "mesh": mesh, "outputs": manifest["outputs"]}, indent=2))


if __name__ == "__main__":
    main()
