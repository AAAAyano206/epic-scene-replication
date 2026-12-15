"""High-detail CC0 pursuer vehicles for the night-road sequence.

The shot contract is +X forward, +Y to the vehicle's left and +Z up.  The
returned root is the road point below the midpoint between the axles.  Motion,
suspension, steering and wheel spin are deliberately left to the shot builder.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Iterable

import bpy
from mathutils import Vector


_SPECS = {
    "black": {
        "file": "motors-suv-import-full.glb",
        "name": "Pursuer.black",
        "length": 4.80,
        "width": 2.00,
        "height": 1.78,
        "wheelbase": 2.86,
        "track": 1.68,
        "radius": 0.370,
        "lamp_z": 0.69,
        "lamp_y": 0.57,
        "paint": (0.008, 0.013, 0.022, 1.0),
        "source": "https://tevy.dev/models/suv/v1/lod0.glb",
        "sha256": "f18997c19ba8220f0870456eda66c788b48db29b221113ee75fc57dc56771e41",
        "triangles": 44605,
    },
    "silver": {
        "file": "motors-family-sedan-import-full.glb",
        "name": "Pursuer.silver",
        "length": 4.62,
        "width": 1.90,
        "height": 1.45,
        "wheelbase": 2.74,
        "track": 1.60,
        "radius": 0.335,
        "lamp_z": 0.57,
        "lamp_y": 0.56,
        "paint": (0.32, 0.38, 0.47, 1.0),
        "source": "https://tevy.dev/models/family-sedan/v1/lod0.glb",
        "sha256": "0f5f333d67d76db1d4d39d3e19a21313206a32b81573691d378fb5698cfb7671",
        "triangles": 149996,
    },
}

_PANEL_NODES = {
    "body",
    "bonnet_body",
    "boot_body",
    "door_FL_body",
    "door_FR_body",
    "door_RL_body",
    "door_RR_body",
}


def _new_empty(name: str, parent: bpy.types.Object | None = None) -> bpy.types.Object:
    obj = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(obj)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 0.18
    obj.parent = parent
    return obj


def _source_material_name(material: bpy.types.Material) -> str:
    # Strip Blender's collision suffix, but retain internal names such as
    # chrome.001_body from the original asset.
    return re.sub(r"\.\d{3}$", "", material.name).lower()


def _shader(material: bpy.types.Material) -> bpy.types.Node:
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    if shader is None:
        shader = material.node_tree.nodes.new("ShaderNodeBsdfPrincipled")
        output = material.node_tree.nodes.get("Material Output")
        if output is None:
            output = material.node_tree.nodes.new("ShaderNodeOutputMaterial")
        material.node_tree.links.new(shader.outputs["BSDF"], output.inputs["Surface"])
    return shader


def _set_input(shader: bpy.types.Node, name: str, value) -> None:
    socket = shader.inputs.get(name)
    if socket is not None:
        socket.default_value = value


def _surface_material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    metallic: float,
    roughness: float,
    coat: float = 0.0,
    role: str,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material["vehicle_role"] = role
    shader = _shader(material)
    _set_input(shader, "Base Color", color)
    _set_input(shader, "Metallic", metallic)
    _set_input(shader, "Roughness", roughness)
    _set_input(shader, "Coat Weight", coat)
    _set_input(shader, "Coat Roughness", 0.065 if coat else roughness)
    _set_input(shader, "IOR", 1.48)
    return material


def _emission_material(
    name: str,
    color: tuple[float, float, float, float],
    strength: float,
    role: str,
) -> tuple[bpy.types.Material, bpy.types.NodeSocket]:
    material = _surface_material(
        name, color, metallic=0.05, roughness=0.11, coat=0.48, role=role
    )
    shader = _shader(material)
    _set_input(shader, "Emission Color", color)
    strength_socket = shader.inputs.get("Emission Strength")
    if strength_socket is None:
        raise RuntimeError("Principled BSDF has no Emission Strength input")
    strength_socket.default_value = strength
    return material, strength_socket


def _make_materials(name: str, paint_color):
    paint = _surface_material(
        name + ".paint",
        paint_color,
        metallic=0.78,
        roughness=0.14,
        coat=1.0,
        role="paint",
    )
    headlight, _ = _emission_material(
        name + ".headlight", (0.69, 0.82, 1.0, 1.0), 5.0, "headlight-emitter"
    )
    brake, brake_strength = _emission_material(
        name + ".brake", (1.0, 0.003, 0.001, 1.0), 2.0, "brake-emitter"
    )
    indicator, _ = _emission_material(
        name + ".indicator", (1.0, 0.11, 0.002, 1.0), 1.2, "indicator-emitter"
    )
    return {
        "paint": paint,
        "headlight": headlight,
        "brake": brake,
        "indicator": indicator,
    }, brake_strength


def _tune_existing_material(material: bpy.types.Material, source: str) -> None:
    shader = _shader(material)
    if "glass" in source or source in {"lens", "lens_red"}:
        material["vehicle_role"] = "glass"
        _set_input(shader, "Metallic", 0.0)
        _set_input(shader, "Roughness", 0.055)
        _set_input(shader, "IOR", 1.47)
        _set_input(shader, "Transmission Weight", 0.58)
        _set_input(shader, "Coat Weight", 0.35)
    elif source in {"tire", "rubber"}:
        material["vehicle_role"] = "tire-rubber"
        _set_input(shader, "Base Color", (0.006, 0.007, 0.008, 1.0))
        _set_input(shader, "Metallic", 0.0)
        _set_input(shader, "Roughness", 0.74)
        _set_input(shader, "Coat Weight", 0.0)
    elif source.startswith("rim_machined") or source.startswith("chrome"):
        material["vehicle_role"] = "wheel-metal"
        _set_input(shader, "Metallic", 0.96)
        _set_input(shader, "Roughness", 0.18)
        _set_input(shader, "Coat Weight", 0.2)
    elif source.startswith("rim_paint"):
        material["vehicle_role"] = "wheel-paint"
        _set_input(shader, "Metallic", 0.88)
        _set_input(shader, "Roughness", 0.24)
        _set_input(shader, "Coat Weight", 0.32)
    elif source == "brake_disc":
        material["vehicle_role"] = "brake-disc"
        _set_input(shader, "Metallic", 0.9)
        _set_input(shader, "Roughness", 0.34)
    elif source == "caliper":
        material["vehicle_role"] = "brake-caliper"
        _set_input(shader, "Metallic", 0.64)
        _set_input(shader, "Roughness", 0.22)
        _set_input(shader, "Coat Weight", 0.4)
    elif source in {"interior", "leather", "fabric"}:
        material["vehicle_role"] = "interior"


def _replace_materials(
    objects: Iterable[bpy.types.Object], materials: dict[str, bpy.types.Material]
) -> None:
    seen = set()
    for obj in objects:
        if obj.type != "MESH":
            continue
        for index, material in enumerate(obj.data.materials):
            if material is None:
                continue
            source = _source_material_name(material)
            replacement = None
            if source in {"paint", "paint_body"}:
                replacement = materials["paint"]
            elif source.startswith("light_front"):
                replacement = materials["headlight"]
            elif source.startswith("light_rear") or source.startswith("lamp_red"):
                replacement = materials["brake"]
            elif source.startswith("lamp_amber"):
                replacement = materials["indicator"]
            if replacement is not None:
                obj.data.materials[index] = replacement
            elif material not in seen:
                _tune_existing_material(material, source)
                seen.add(material)


def _world_bounds(objects: Iterable[bpy.types.Object]) -> tuple[Vector, Vector]:
    points = [
        obj.matrix_world @ Vector(corner)
        for obj in objects
        if obj.type == "MESH"
        for corner in obj.bound_box
    ]
    if not points:
        raise RuntimeError("vehicle asset contains no mesh objects")
    low = Vector(tuple(min(point[axis] for point in points) for axis in range(3)))
    high = Vector(tuple(max(point[axis] for point in points) for axis in range(3)))
    return low, high


def _find_source(objects: Iterable[bpy.types.Object], name: str, object_type=None):
    for obj in objects:
        if obj.name == name and (object_type is None or obj.type == object_type):
            return obj
    return None


def _move_preserving_world(obj: bpy.types.Object, parent: bpy.types.Object) -> None:
    matrix = obj.matrix_world.copy()
    obj.parent = parent
    obj.matrix_parent_inverse = parent.matrix_world.inverted()
    obj.matrix_world = matrix


def _add_headlamp(
    name: str,
    body: bpy.types.Object,
    location,
    *,
    role: str,
    energy: float,
    cone_degrees: float,
    pitch_degrees: float,
) -> bpy.types.Object:
    data = bpy.data.lights.new(name + ".data", "SPOT")
    data.color = (0.70, 0.82, 1.0)
    data.energy = energy
    data.spot_size = math.radians(cone_degrees)
    data.spot_blend = 0.56
    data.shadow_soft_size = 0.035
    data.use_shadow = True
    data["vehicle_role"] = role
    lamp = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(lamp)
    lamp.parent = body
    lamp.location = location
    # Blender spotlights point along local -Z; this maps -Z to vehicle +X.
    lamp.rotation_euler = (
        0.0,
        -math.pi / 2.0 + math.radians(pitch_degrees),
        0.0,
    )
    return lamp


def _add_brake_spill(
    name: str,
    body: bpy.types.Object,
    location,
    brake_material: bpy.types.Material,
) -> bpy.types.Object:
    """Add subtle rear spill driven by the same socket returned to the shot."""

    data = bpy.data.lights.new(name + ".data", "POINT")
    data.color = (1.0, 0.008, 0.002)
    data.energy = 4.0
    data.shadow_soft_size = 0.11
    data.use_shadow = True
    data["vehicle_role"] = "brake-spill"
    driver = data.driver_add("energy").driver
    driver.type = "SCRIPTED"
    variable = driver.variables.new()
    variable.name = "strength"
    variable.type = "SINGLE_PROP"
    variable.targets[0].id_type = "MATERIAL"
    variable.targets[0].id = brake_material
    variable.targets[0].data_path = (
        'node_tree.nodes["Principled BSDF"].inputs["Emission Strength"].default_value'
    )
    driver.expression = "4.0 + max(0.0, (strength - 2.0) * 2.3)"
    lamp = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(lamp)
    lamp.parent = body
    lamp.location = location
    return lamp


def _prefix_imported(objects: Iterable[bpy.types.Object], prefix: str) -> None:
    for obj in objects:
        obj["source_node"] = obj.name
        obj.name = prefix + ".asset." + obj.name


def make(tag: str, asset_dir: Path) -> dict[str, object]:
    """Build the black SUV or silver sedan and return animation controls."""

    if tag not in _SPECS:
        raise ValueError(f"unknown pursuer {tag!r}; expected 'black' or 'silver'")
    asset_dir = Path(asset_dir)
    spec = _SPECS[tag]
    path = asset_dir / spec["file"]
    if not path.is_file():
        raise FileNotFoundError(f"CC0 vehicle asset is missing: {path}")
    name = spec["name"]
    if name in bpy.data.objects:
        raise ValueError(f"vehicle root already exists: {name}")

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path), import_shading="NORMALS")
    imported = [obj for obj in bpy.data.objects if obj not in before]
    if not imported:
        raise RuntimeError(f"Blender imported no objects from {path}")
    for obj in imported:
        obj.animation_data_clear()

    root = _new_empty(name)
    body = _new_empty(name + ".body", root)
    asset = _new_empty(name + ".asset", body)
    for obj in imported:
        if obj.parent is None:
            _move_preserving_world(obj, asset)

    # Source nose is -Y.  A +90 degree turn gives the sequence's +X forward.
    low, high = _world_bounds(imported)
    size = high - low
    asset.scale = (
        spec["width"] / size.x,
        spec["length"] / size.y,
        spec["height"] / size.z,
    )
    asset.rotation_euler[2] = math.pi / 2.0
    bpy.context.view_layer.update()
    low, high = _world_bounds(imported)
    center = (low + high) * 0.5
    asset.location += Vector((-center.x, -center.y, -low.z))
    bpy.context.view_layer.update()

    materials, brake_strength = _make_materials(name, spec["paint"])
    _replace_materials(imported, materials)

    hubs: dict[str, bpy.types.Object] = {}
    spins: dict[str, bpy.types.Object] = {}
    half_wheelbase = spec["wheelbase"] * 0.5
    half_track = spec["track"] * 0.5
    targets = {
        "FL": Vector((half_wheelbase, half_track, spec["radius"])),
        "FR": Vector((half_wheelbase, -half_track, spec["radius"])),
        "RL": Vector((-half_wheelbase, half_track, spec["radius"])),
        "RR": Vector((-half_wheelbase, -half_track, spec["radius"])),
    }
    for label in ("FR", "FL", "RR", "RL"):
        wheel = _find_source(imported, "wheel_" + label, "EMPTY")
        if wheel is None:
            raise RuntimeError(f"source wheel node wheel_{label} is missing in {path}")
        source_center = wheel.matrix_world.translation.copy()
        target = targets[label]

        hub = _new_empty(name + ".hub." + label, root)
        hub.location = target
        hub["vehicle_hub"] = True
        hub["wheel_label"] = label
        hub["wheel_radius"] = spec["radius"]
        spin = _new_empty(name + ".spin." + label, hub)
        spin["vehicle_wheel_spin"] = True
        spin["spin_axis"] = "+Y"
        # Object transforms are lazily evaluated.  Resolve the hub/spin world
        # matrices before computing a parent inverse for the imported wheel.
        bpy.context.view_layer.update()

        wheel_world = wheel.matrix_world.copy()
        wheel_world.translation = target
        _move_preserving_world(wheel, spin)
        wheel.matrix_world = wheel_world
        bpy.context.view_layer.update()
        wheel_low, wheel_high = _world_bounds([wheel, *wheel.children_recursive])
        source_radius = (wheel_high.z - wheel_low.z) * 0.5
        if source_radius > 1.0e-5:
            wheel.scale *= spec["radius"] / source_radius

        # Calipers stay fixed to the hub; brake discs remain in the wheel mesh
        # and therefore rotate with the tyre and rim.
        caliper = _find_source(imported, "caliper_" + label, "MESH")
        if caliper is not None:
            caliper_world = caliper.matrix_world.copy()
            caliper_world.translation += target - source_center
            _move_preserving_world(caliper, hub)
            caliper.matrix_world = caliper_world
            caliper["vehicle_role"] = "fixed-brake-caliper"

        wheel["vehicle_wheel"] = True
        wheel["wheel_label"] = label
        wheel["wheel_radius"] = spec["radius"]
        hubs[label] = hub
        spins[label] = spin

    # The detailed meshes supply visible lamp lenses.  Paired near/far beam
    # distributions add actual road projection, shadowing and falloff.
    lamp_x = spec["length"] * 0.5 - 0.12
    for side, y in (("L", spec["lamp_y"]), ("R", -spec["lamp_y"])):
        _add_headlamp(
            name + ".lowbeam." + side,
            body,
            (lamp_x, y, spec["lamp_z"]),
            role="projected-low-beam",
            energy=820.0,
            cone_degrees=34.0,
            pitch_degrees=2.2,
        )
        _add_headlamp(
            name + ".highbeam." + side,
            body,
            (lamp_x + 0.01, y, spec["lamp_z"] + 0.015),
            role="projected-high-beam",
            energy=420.0,
            cone_degrees=18.0,
            pitch_degrees=0.15,
        )
        _add_brake_spill(
            name + ".brake-spill." + side,
            body,
            (-spec["length"] * 0.5 + 0.10, y, spec["lamp_z"] + 0.04),
            materials["brake"],
        )

    panels = []
    for obj in imported:
        if obj.name in _PANEL_NODES and obj.type == "MESH":
            obj["deformable_body"] = True
            panels.append(obj)

    _prefix_imported(imported, name)
    root["vehicle_kind"] = "suv" if tag == "black" else "sedan"
    root["vehicle_detail"] = "tevy-cc0-lod0"
    root["asset_source"] = spec["source"]
    root["asset_source_sha256"] = spec["sha256"]
    root["asset_license"] = "CC0-1.0"
    root["source_triangles"] = spec["triangles"]
    root["length_m"] = spec["length"]
    root["width_m"] = spec["width"]
    root["wheelbase_m"] = spec["wheelbase"]
    root["track_m"] = spec["track"]
    root["wheel_radius_m"] = spec["radius"]

    return {
        "root": root,
        "body": body,
        "hubs": hubs,
        "spins": spins,
        "brakes": [brake_strength],
        "panels": panels,
    }


__all__ = ["make"]
