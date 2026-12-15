"""Licensed close-shot vehicles for the harbor impact sequence.

The two source files are pinned CC0 assets from tevy.  Their public coordinate
system is converted to the project's contract here.  ``+Y`` points through the
bonnet, ``+Z`` is up and the returned Empty sits on the tyre contact plane.
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Iterable

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[2]
ASSET_DIR = ROOT / ".runtime" / "impact"

_SPECS = {
    "black": {
        "file": ASSET_DIR / "motors-suv-import-full.glb",
        "name": "Drive.black",
        "size": (2.00, 4.90, 1.78),
        "color": (0.006, 0.009, 0.013, 1.0),
        "source": "https://tevy.dev/models/suv/v1/lod0.glb",
        "source_sha256": "f18997c19ba8220f0870456eda66c788b48db29b221113ee75fc57dc56771e41",
        "source_triangles": 44605,
    },
    "silver": {
        "file": ASSET_DIR / "motors-family-sedan-import-full.glb",
        "name": "Drive.silver",
        "size": (1.90, 4.65, 1.45),
        "color": (0.48, 0.55, 0.64, 1.0),
        "source": "https://tevy.dev/models/family-sedan/v1/lod0.glb",
        "source_sha256": "0f5f333d67d76db1d4d39d3e19a21313206a32b81573691d378fb5698cfb7671",
        "source_triangles": 149996,
    },
}


def _material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    metallic: float = 0.0,
    roughness: float = 0.3,
    coat: float = 0.0,
    emission_strength: float = 0.0,
    role: str,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    material.diffuse_color = color
    material["vehicle_role"] = role
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in shader.inputs:
        shader.inputs["Coat Weight"].default_value = coat
        shader.inputs["Coat Roughness"].default_value = min(0.24, roughness)
    if emission_strength:
        emission = shader.inputs.get("Emission Color") or shader.inputs.get("Emission")
        if emission is not None:
            emission.default_value = color
        shader.inputs["Emission Strength"].default_value = emission_strength
    return material


def _materials(
    name: str, paint: tuple[float, float, float, float]
) -> dict[str, bpy.types.Material]:
    return {
        "paint": _material(
            name + ".paint",
            paint,
            metallic=0.82,
            roughness=0.145,
            coat=0.62,
            role="paint",
        ),
        "headlight": _material(
            name + ".headlight",
            (0.70, 0.84, 1.0, 1.0),
            roughness=0.08,
            emission_strength=2.6,
            role="headlight",
        ),
        "taillight": _material(
            name + ".taillight",
            (0.82, 0.002, 0.001, 1.0),
            roughness=0.10,
            emission_strength=1.5,
            role="taillight",
        ),
        "indicator": _material(
            name + ".indicator",
            (1.0, 0.13, 0.002, 1.0),
            roughness=0.10,
            emission_strength=1.7,
            role="indicator",
        ),
    }


def _world_bounds(objects: Iterable[bpy.types.Object]) -> tuple[Vector, Vector]:
    points = [
        obj.matrix_world @ Vector(corner)
        for obj in objects
        if obj.type == "MESH"
        for corner in obj.bound_box
    ]
    if not points:
        raise RuntimeError("the vehicle contains no mesh objects")
    low = Vector(tuple(min(point[axis] for point in points) for axis in range(3)))
    high = Vector(tuple(max(point[axis] for point in points) for axis in range(3)))
    return low, high


def _replace_materials(
    objects: Iterable[bpy.types.Object], materials: dict[str, bpy.types.Material]
) -> None:
    for obj in objects:
        if obj.type != "MESH":
            continue
        for index, material in enumerate(obj.data.materials):
            if material is None:
                continue
            source = material.name.split(".", 1)[0].lower()
            replacement = None
            if source in {"paint", "paint_body"}:
                replacement = materials["paint"]
            elif source.startswith("light_front"):
                replacement = materials["headlight"]
            elif source.startswith("light_rear") or source.startswith("lamp_red"):
                replacement = materials["taillight"]
            elif source.startswith("lamp_amber"):
                replacement = materials["indicator"]
            if replacement is not None:
                obj.data.materials[index] = replacement
            elif "glass" in source or "lens" in source:
                material["vehicle_role"] = "glass"
            elif source == "tire":
                material["vehicle_role"] = "rubber"
            elif source in {"interior", "leather", "fabric"}:
                material["vehicle_role"] = "interior"


def _prefix_imported(objects: Iterable[bpy.types.Object], prefix: str) -> None:
    for obj in objects:
        source_name = obj.name
        obj["source_node"] = source_name
        obj.name = prefix + "." + source_name


def make(kind: str) -> bpy.types.Object:
    """Import ``black`` SUV or ``silver`` sedan and return its road-contact root."""

    if kind not in _SPECS:
        raise ValueError(f"unknown vehicle {kind!r}; expected 'black' or 'silver'")
    spec = _SPECS[kind]
    name = spec["name"]
    if name in bpy.data.objects:
        raise ValueError(f"vehicle root already exists: {name}")
    path = spec["file"]
    if not path.is_file():
        raise FileNotFoundError(
            f"converted CC0 vehicle is missing: {path}; see motors-sources.md"
        )

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path), import_shading="NORMALS")
    imported = [obj for obj in bpy.data.objects if obj not in before]
    if not imported:
        raise RuntimeError(f"Blender imported no objects from {path}")
    for obj in imported:
        obj.animation_data_clear()

    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    asset = bpy.data.objects.new(name + ".asset", None)
    bpy.context.collection.objects.link(asset)
    asset.parent = root
    for obj in imported:
        if obj.parent is None:
            matrix = obj.matrix_world.copy()
            obj.parent = asset
            obj.matrix_world = matrix

    low, high = _world_bounds(imported)
    current = high - low
    target_width, target_length, target_height = spec["size"]
    asset.scale = (
        target_width / current.x,
        target_length / current.y,
        target_height / current.z,
    )
    # tevy declares +Z as forward.  After Blender's Y-up glTF conversion the
    # lamps face -Y, so a half turn satisfies the project-wide +Y contract.
    asset.rotation_euler[2] = math.pi
    bpy.context.view_layer.update()
    transformed_low, transformed_high = _world_bounds(imported)
    transformed_center = (transformed_low + transformed_high) * 0.5
    asset.location += Vector(
        (-transformed_center.x, -transformed_center.y, -transformed_low.z)
    )
    bpy.context.view_layer.update()

    materials = _materials(name, spec["color"])
    _replace_materials(imported, materials)

    wheel_radius_values = []
    for label in ("FL", "FR", "RL", "RR"):
        wheel = next(
            (
                obj
                for obj in imported
                if obj.type == "EMPTY"
                and obj.name.lower().split(".", 1)[0] == ("wheel_" + label).lower()
            ),
            None,
        )
        if wheel is None:
            raise RuntimeError(f"source wheel node wheel_{label} is missing in {path}")
        # The wheel Empty can sit below steering and suspension parents, so its
        # local Z is not a radius.  At the road-contact origin the world-space
        # hub height is the rolling radius.
        radius = wheel.matrix_world.translation.z
        wheel["vehicle_wheel"] = True
        wheel["radius"] = radius
        wheel["wheel_radius"] = radius
        wheel["wheel_label"] = label.lower()
        wheel_radius_values.append(radius)

    _prefix_imported(imported, name)
    for obj in imported:
        if obj.type == "MESH" and obj.get("source_node") in {
            "body",
            "bonnet_body",
            "boot_body",
            "door_FL_body",
            "door_FR_body",
            "door_RL_body",
            "door_RR_body",
        }:
            obj["deformable_body"] = True

    root["vehicle_kind"] = "suv" if kind == "black" else "sedan"
    root["vehicle_detail"] = "tevy-cc0-lod0"
    root["paint_srgb"] = "111820" if kind == "black" else "BAC4D0"
    root["length_m"] = target_length
    root["width_m"] = target_width
    root["height_m"] = target_height
    root["asset_source"] = spec["source"]
    root["asset_source_sha256"] = spec["source_sha256"]
    root["asset_license"] = "CC0-1.0"
    root["source_triangles"] = spec["source_triangles"]
    root["wheel_radius_m"] = sum(wheel_radius_values) / len(wheel_radius_values)
    return root


def wheel_objects(root: bpy.types.Object) -> list[bpy.types.Object]:
    return sorted(
        [obj for obj in root.children_recursive if bool(obj.get("vehicle_wheel"))],
        key=lambda obj: obj.name,
    )


__all__ = ["make", "wheel_objects"]
