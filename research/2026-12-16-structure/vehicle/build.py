#!/usr/bin/env python3
"""Build the solver-facing chase SUV from Tevy's real CC0 LOD0 mesh.

The source mesh is kept as separable objects. Exterior topology is refined
with simple (non-smoothing) subdivision so that structural interpolation has
enough sampling density without inventing a different silhouette.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE_ORIGINAL = ROOT / ".runtime/impact/motors-suv.glb"
SOURCE_IMPORT = ROOT / ".runtime/impact/motors-suv-import-full.glb"
SOURCE_PAGE = ROOT / ".runtime/impact/motors-suv-source.html"
OUT = HERE / "outputs"
TARGET_SIZE = np.array((1.96, 4.90, 1.72), np.float64)
TARGET_LOWER_Z = -0.62
EXPECTED_SOURCE_SHA256 = "f18997c19ba8220f0870456eda66c788b48db29b221113ee75fc57dc56771e41"
SOURCE_URL = "https://tevy.dev/models/suv/v1/lod0.glb"


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def mesh_objects() -> list[bpy.types.Object]:
    return [obj for obj in bpy.context.scene.objects if obj.type == "MESH"]


def world_bounds(objects: list[bpy.types.Object]) -> tuple[np.ndarray, np.ndarray]:
    points = [obj.matrix_world @ vertex.co for obj in objects for vertex in obj.data.vertices]
    xyz = np.asarray(points, np.float64)
    return xyz.min(axis=0), xyz.max(axis=0)


def role(name: str) -> str:
    lower = name.lower()
    if "interior" in lower or "steering" in lower:
        return "interior"
    if "wheel_" in lower or "caliper_" in lower:
        return "wheel"
    if lower.startswith("glass_"):
        return "glass"
    if lower.startswith("mirror_"):
        return "mirror"
    if "roof" in lower:
        return "roof"
    if "spoiler" in lower:
        return "rear"
    return "body"


def material_role(name: str, object_role: str) -> str:
    lower = name.lower()
    if "glass" in lower:
        return "glass"
    if "tire" in lower:
        return "tire"
    if "lamp_red" in lower or "light_rear" in lower:
        return "lamp_red"
    if "light" in lower or "reflector" in lower or "screen" in lower:
        return "lamp_clear"
    if "panel_gap" in lower or "trim" in lower:
        return "trim"
    if "leather" in lower or "interior" in lower:
        return "interior"
    if object_role == "wheel" or any(token in lower for token in ("rim", "disc", "caliper")):
        return "metal"
    if "paint" in lower:
        return "paint"
    return "paint" if object_role in {"body", "mirror", "rear"} else "metal"


def configure_black_paint() -> None:
    """Only replace body paint; keep lamps, glass, gaps, rubber and trim."""
    for mat in bpy.data.materials:
        if mat.name not in {"paint_body", "paint", "paint.001"}:
            continue
        mat.diffuse_color = (0.008, 0.012, 0.017, 1.0)
        mat.metallic = 0.78
        mat.roughness = 0.16
        mat.use_nodes = True
        bsdf = mat.node_tree.nodes.get("Principled BSDF")
        if bsdf is None:
            continue
        bsdf.inputs["Base Color"].default_value = (0.004, 0.007, 0.011, 1.0)
        bsdf.inputs["Metallic"].default_value = 0.80
        bsdf.inputs["Roughness"].default_value = 0.16
        if "Coat Weight" in bsdf.inputs:
            bsdf.inputs["Coat Weight"].default_value = 0.42
            bsdf.inputs["Coat Roughness"].default_value = 0.09


def refine_exterior(objects: list[bpy.types.Object]) -> dict[str, int]:
    """Add deformation samples without smoothing or changing the silhouette."""
    before = sum(len(obj.data.loop_triangles) for obj in objects)
    refined = []
    for obj in objects:
        if role(obj.name) not in {"body", "glass", "mirror", "roof", "rear"}:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.mesh.subdivide(number_cuts=1, smoothness=0.0)
        bpy.ops.object.mode_set(mode="OBJECT")
        obj.select_set(False)
        refined.append(obj.name)
    for obj in objects:
        obj.data.calc_loop_triangles()
    after = sum(len(obj.data.loop_triangles) for obj in objects)
    return {"triangles_before": before, "triangles_after": after, "objects_refined": len(refined)}


def normalize(objects: list[bpy.types.Object]) -> dict[str, list[float]]:
    lower, upper = world_bounds(objects)
    extent = upper - lower
    scale = TARGET_SIZE / extent
    center = (lower + upper) * 0.5
    # Tevy/Blender import: +X vehicle-left, -Y front, +Z up.
    transform = Matrix(
        (
            (-scale[0], 0.0, 0.0, scale[0] * center[0]),
            (0.0, -scale[1], 0.0, scale[1] * center[1]),
            (0.0, 0.0, scale[2], TARGET_LOWER_Z - scale[2] * lower[2]),
            (0.0, 0.0, 0.0, 1.0),
        )
    )
    for obj in bpy.context.scene.objects:
        if obj.parent is None:
            obj.matrix_world = transform @ obj.matrix_world
    bpy.context.view_layer.update()
    lo2, hi2 = world_bounds(objects)
    return {"lower": lo2.tolist(), "upper": hi2.tolist(), "extent": (hi2 - lo2).tolist()}


def damage_zone(xyz: np.ndarray, current_role: str) -> np.ndarray:
    if current_role == "wheel":
        return np.full(len(xyz), "wheel", dtype="U20")
    if current_role == "glass":
        return np.full(len(xyz), "glass", dtype="U20")
    zone = np.full(len(xyz), "cabin", dtype="U20")
    zone[xyz[:, 1] > 1.35] = "front_crush"
    zone[xyz[:, 1] < -1.55] = "rear_crush"
    middle = (xyz[:, 1] <= 1.35) & (xyz[:, 1] >= -1.55)
    zone[middle & (xyz[:, 2] > 0.72)] = "roof"
    zone[middle & (xyz[:, 0] > 0.63)] = "side_right"
    zone[middle & (xyz[:, 0] < -0.63)] = "side_left"
    return zone


def export_solver_mesh(objects: list[bpy.types.Object], path: Path) -> dict[str, object]:
    vertices: list[list[float]] = []
    triangles: list[list[int]] = []
    vertex_part: list[int] = []
    triangle_part: list[int] = []
    vertex_zone: list[str] = []
    triangle_zone: list[str] = []
    triangle_material: list[str] = []
    names: list[str] = []
    roles: list[str] = []
    starts: list[int] = []
    for part_id, obj in enumerate(sorted(objects, key=lambda item: item.name)):
        current_role = role(obj.name)
        names.append(obj.name)
        roles.append(current_role)
        starts.append(len(vertices))
        offset = len(vertices)
        matrix = np.asarray(obj.matrix_world, np.float64).reshape(4, 4)
        local = np.array([vertex.co[:] for vertex in obj.data.vertices], np.float64)
        world = np.c_[local, np.ones(len(local))] @ matrix.T
        world = world[:, :3].astype(np.float32)
        zones = damage_zone(world, current_role)
        vertices.extend(world.tolist())
        vertex_zone.extend(zones.tolist())
        vertex_part.extend([part_id] * len(local))
        obj.data.calc_loop_triangles()
        for tri in obj.data.loop_triangles:
            ids = np.asarray(tri.vertices, np.int32)
            triangles.append((ids + offset).tolist())
            triangle_part.append(part_id)
            triangle_zone.append(Counter(zones[ids].tolist()).most_common(1)[0][0])
            mat = obj.data.materials[tri.material_index]
            triangle_material.append(material_role(mat.name if mat else "", current_role))
    payload = {
        "vertices": np.asarray(vertices, np.float32),
        "triangles": np.asarray(triangles, np.int32),
        "vertex_part": np.asarray(vertex_part, np.int16),
        "triangle_part": np.asarray(triangle_part, np.int16),
        "vertex_zone": np.asarray(vertex_zone, "U20"),
        "triangle_zone": np.asarray(triangle_zone, "U20"),
        "triangle_material": np.asarray(triangle_material, "U20"),
        "part_name": np.asarray(names, "U80"),
        "part_role": np.asarray(roles, "U24"),
        "part_vertex_start": np.asarray(starts, np.int32),
        "coordinate_convention": np.asarray("+X right,+Y front,+Z up; metres"),
    }
    np.savez_compressed(path, **payload)
    return {
        "vertices": len(vertices),
        "triangles": len(triangles),
        "parts": len(names),
        "roles": dict(Counter(roles)),
        "damage_zones": dict(Counter(vertex_zone)),
        "material_roles": dict(Counter(triangle_material)),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, default=SOURCE_IMPORT)
    parser.add_argument("--output-dir", type=Path, default=OUT)
    parser.add_argument("--no-refine", action="store_true")
    args = parser.parse_args()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    for required in (args.source, SOURCE_ORIGINAL, SOURCE_PAGE):
        if not required.is_file():
            raise FileNotFoundError(required)
    if sha256(SOURCE_ORIGINAL) != EXPECTED_SOURCE_SHA256:
        raise ValueError("Tevy source hash does not match the pinned LOD0 release")

    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(args.source.resolve()))
    objects = mesh_objects()
    for obj in objects:
        obj.data.calc_loop_triangles()
    source_triangles = sum(len(obj.data.loop_triangles) for obj in objects)
    if source_triangles != 44_605:
        raise ValueError(f"expected 44,605 source triangles, got {source_triangles}")
    refinement = {"triangles_before": source_triangles, "triangles_after": source_triangles, "objects_refined": 0}
    if not args.no_refine:
        refinement = refine_exterior(objects)
    bounds = normalize(objects)
    configure_black_paint()
    for obj in objects:
        obj["damage_role"] = role(obj.name)
        obj["coordinate_convention"] = "+X right,+Y front,+Z up"
        obj["asset_license"] = "CC0-1.0"
    bpy.context.scene["source_asset"] = "Tevy Mid-Size SUV v1 LOD0"
    bpy.context.scene["source_license"] = "CC0-1.0"
    bpy.context.scene["source_url"] = SOURCE_URL

    blend = args.output_dir / "chase-suv.blend"
    glb = args.output_dir / "chase-suv.glb"
    canonical = args.output_dir / "canonical-mesh.npz"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(blend.resolve()))
    # Blender may store the file browser's last folder in the uncompressed screen block.
    # Clear this exact, null-terminated home field without changing any block lengths.
    data = blend.read_bytes()
    folder = str(Path.home()).encode() + b"\0"
    if data.startswith(b"BLENDER") and folder in data:
        blend.write_bytes(data.replace(folder, b"//".ljust(len(folder), b"\0")))
    bpy.ops.export_scene.gltf(filepath=str(glb.resolve()), export_format="GLB", export_extras=True)
    mesh = export_solver_mesh(objects, canonical)
    result = {
        "source": str(SOURCE_ORIGINAL.relative_to(ROOT)),
        "source_import_derivative": str(args.source.relative_to(ROOT)),
        "source_url": SOURCE_URL,
        "source_sha256": sha256(SOURCE_ORIGINAL),
        "source_import_sha256": sha256(args.source),
        "source_license": "CC0-1.0",
        "source_name": "Tevy Mid-Size SUV v1 LOD0",
        "source_triangles": source_triangles,
        "topology_refinement": refinement,
        "coordinate_convention": "+X right,+Y front,+Z up; metres",
        "bounds_m": bounds,
        "mesh": mesh,
        "limitations": [
            "generic unbranded crossover, not a licensed G-Class digital twin",
            "simple subdivision increases deformation samples but does not add captured surface detail",
            "no manufacturer crash material, weld or tyre constitutive data",
        ],
        "outputs": {p.name: {"bytes": p.stat().st_size, "sha256": sha256(p)} for p in (blend, glb, canonical)},
    }
    (args.output_dir / "manifest.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
