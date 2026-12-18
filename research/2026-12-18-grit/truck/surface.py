"""Photographic surface response and sub-silhouette detail for the two tow pickups.

The plugin deliberately leaves every existing object transform, animation curve,
shape key, collision proxy and camera untouched.  It runs after Slipway's common
finish pass, then changes only material nodes and adds shallow detail below the
existing front/body silhouette.
"""

from __future__ import annotations

import math

import bpy
from stage import load


def _input(node: bpy.types.ShaderNodeBsdfPrincipled, name: str):
    socket = node.inputs.get(name)
    if socket is None:
        raise RuntimeError(f"Principled input {name!r} is unavailable")
    return socket


def _disconnect(material: bpy.types.Material, socket) -> None:
    links = material.node_tree.links
    for link in list(socket.links):
        links.remove(link)


def _paint(material: bpy.types.Material) -> None:
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = nodes.get("Principled BSDF")
    if shader is None:
        return

    base = _input(shader, "Base Color")
    original = tuple(base.default_value)
    _disconnect(material, base)
    roughness = _input(shader, "Roughness")
    normal = _input(shader, "Normal")
    _disconnect(material, roughness)
    _disconnect(material, normal)

    coordinates = nodes.new("ShaderNodeTexCoord")
    broad = nodes.new("ShaderNodeTexNoise")
    broad.inputs["Scale"].default_value = 3.7
    broad.inputs["Detail"].default_value = 3.2
    broad.inputs["Roughness"].default_value = 0.72
    fine = nodes.new("ShaderNodeTexNoise")
    fine.inputs["Scale"].default_value = 235.0
    fine.inputs["Detail"].default_value = 2.1
    fine.inputs["Roughness"].default_value = 0.64
    links.new(coordinates.outputs["Generated"], broad.inputs["Vector"])
    links.new(coordinates.outputs["Generated"], fine.inputs["Vector"])

    colour = nodes.new("ShaderNodeValToRGB")
    colour.color_ramp.elements[0].position = 0.14
    colour.color_ramp.elements[1].position = 0.86
    darker = tuple(max(0.0, channel * 0.71) for channel in original[:3]) + (1.0,)
    lighter = tuple(min(1.0, channel * 1.07 + 0.006) for channel in original[:3]) + (1.0,)
    colour.color_ramp.elements[0].color = darker
    colour.color_ramp.elements[1].color = lighter
    links.new(broad.outputs["Fac"], colour.inputs["Fac"])
    links.new(colour.outputs["Color"], base)

    rough_map = nodes.new("ShaderNodeMapRange")
    rough_map.inputs["From Min"].default_value = 0.14
    rough_map.inputs["From Max"].default_value = 0.86
    rough_map.inputs["To Min"].default_value = 0.155
    rough_map.inputs["To Max"].default_value = 0.29
    links.new(broad.outputs["Fac"], rough_map.inputs["Value"])
    links.new(rough_map.outputs["Result"], roughness)

    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.12
    bump.inputs["Distance"].default_value = 0.00065
    links.new(fine.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], normal)

    # Automotive pigment is a dielectric under a clear coat.  The old metallic
    # value made the whole body behave like coloured aluminium.
    _input(shader, "Metallic").default_value = 0.035
    _input(shader, "Coat Weight").default_value = 0.92
    _input(shader, "Coat Roughness").default_value = 0.085
    if shader.inputs.get("IOR"):
        shader.inputs["IOR"].default_value = 1.51


def _glass(material: bpy.types.Material) -> None:
    shader = material.node_tree.nodes.get("Principled BSDF")
    if shader is None:
        return
    _input(shader, "Base Color").default_value = (0.007, 0.014, 0.019, 1.0)
    _input(shader, "Metallic").default_value = 0.0
    _input(shader, "Roughness").default_value = 0.105
    _input(shader, "Transmission Weight").default_value = 0.90
    _input(shader, "IOR").default_value = 1.45
    _input(shader, "Alpha").default_value = 0.42
    if shader.inputs.get("Coat Weight"):
        shader.inputs["Coat Weight"].default_value = 0.0
    material.diffuse_color = (0.007, 0.014, 0.019, 0.42)


def _rubber(material: bpy.types.Material) -> None:
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = nodes.get("Principled BSDF")
    if shader is None:
        return
    base = _input(shader, "Base Color")
    roughness = _input(shader, "Roughness")
    normal = _input(shader, "Normal")
    for socket in (base, roughness, normal):
        _disconnect(material, socket)
    coordinates = nodes.new("ShaderNodeTexCoord")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 74.0
    noise.inputs["Detail"].default_value = 4.0
    noise.inputs["Roughness"].default_value = 0.77
    links.new(coordinates.outputs["Generated"], noise.inputs["Vector"])
    colour = nodes.new("ShaderNodeValToRGB")
    colour.color_ramp.elements[0].color = (0.006, 0.007, 0.0075, 1.0)
    colour.color_ramp.elements[1].color = (0.026, 0.028, 0.029, 1.0)
    links.new(noise.outputs["Fac"], colour.inputs["Fac"])
    links.new(colour.outputs["Color"], base)
    rough_map = nodes.new("ShaderNodeMapRange")
    rough_map.inputs["To Min"].default_value = 0.50
    rough_map.inputs["To Max"].default_value = 0.73
    links.new(noise.outputs["Fac"], rough_map.inputs["Value"])
    links.new(rough_map.outputs["Result"], roughness)
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.23
    bump.inputs["Distance"].default_value = 0.0018
    links.new(noise.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], normal)
    _input(shader, "Metallic").default_value = 0.0


def _black_metal(material: bpy.types.Material) -> None:
    shader = material.node_tree.nodes.get("Principled BSDF")
    if shader is None:
        return
    _input(shader, "Metallic").default_value = 0.18
    _input(shader, "Roughness").default_value = 0.43
    if shader.inputs.get("Coat Weight"):
        shader.inputs["Coat Weight"].default_value = 0.11


def _front_detail(car, tag: str) -> None:
    root = car.motion
    dark = load.steel(f"{tag} grille void", (0.003, 0.004, 0.0045), 0.55, 0.02)
    satin = load.steel(f"{tag} grille edge", (0.082, 0.088, 0.091), 0.31, 0.58, True)
    lens = load.steel(f"{tag} lamp lens", (0.44, 0.58, 0.66), 0.075, 0.0)
    lens.node_tree.nodes["Principled BSDF"].inputs["Transmission Weight"].default_value = 0.52

    # The old face read as six bars on one plane.  Recessed cells and a second
    # edge plane create parallax while staying behind the existing bumper.
    for row in range(5):
        z = 0.82 + row * 0.078
        for column in range(-8, 9):
            x = column * 0.070 + (0.035 if row % 2 else 0.0)
            load.shape(
                f"{tag} grille cell {row} {column}",
                (x, 2.925, z),
                (0.022, 0.006, 0.020),
                dark,
                root,
                0.002,
                6,
                (math.pi / 2, 0, 0),
            )
    for x in (-0.63, -0.31, 0.0, 0.31, 0.63):
        load.shape(f"{tag} grille stay {x}", (x, 2.938, 0.98),
                   (0.008, 0.009, 0.23), satin, root, 0.002)
    for side in (-1, 1):
        load.shape(f"{tag} headlamp lens {side}", (0.76 * side, 2.928, 1.10),
                   (0.145, 0.009, 0.055), lens, root, 0.006)
        load.shape(f"{tag} lower intake {side}", (0.58 * side, 2.846, 0.55),
                   (0.19, 0.020, 0.055), dark, root, 0.013)
    load.shape(f"{tag} centre badge", (0, 2.953, 0.98),
               (0.065, 0.008, 0.045), satin, root, 0.007)


def dress(cars, vault, scene, state, frames, track) -> None:
    del vault, scene, state, frames, track
    before = {index: car.root.matrix_world.copy() for index, car in cars.items()}
    for material in list(bpy.data.materials):
        if not material.use_nodes:
            continue
        name = material.name.lower()
        if name.startswith(("fleet.gold.00.paint", "fleet.blue.01.paint")):
            _paint(material)
        elif "automotive-glass" in name and name.startswith(("fleet.gold.00", "fleet.blue.01")):
            _glass(material)
        elif name.startswith(("fleet.gold.00", "fleet.blue.01")) and any(
            token in name for token in ("tread", "tyre", "tire", "rubber")
        ):
            _rubber(material)
        elif name.startswith(("fleet.gold.00", "fleet.blue.01")) and any(
            token in name for token in ("widebody-black", "hitch")
        ):
            _black_metal(material)
    for index, tag in ((0, "gold"), (1, "blue")):
        _front_detail(cars[index], tag)
    for index, matrix in before.items():
        if cars[index].root.matrix_world != matrix:
            raise AssertionError(f"surface plugin changed fleet root {index}")
    print("GRIT_TRUCK_SURFACE", len(bpy.data.materials), flush=True)
