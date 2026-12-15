"""Reusable road vehicles for the harbor-city experiments.

Public coordinates are metres, Z-up, with the vehicle nose pointing along +Y.
``make`` always returns an Empty at the road-contact origin.  Its descendants
contain the body and four tagged wheel pivots, so the caller can move the root
without compensating individual pieces.

The detailed sport car uses Khronos' CarConcept glTF when the locally cached
asset is present.  The source car is CC BY 4.0; logo-bearing geometry and source
textures are discarded on import.  All other cars are original procedural
meshes.  A compact linked-mesh path is used for background traffic.
"""

from __future__ import annotations

import math
import re
from pathlib import Path
from typing import Iterable, Sequence

import bpy
from mathutils import Vector

_ROOT = Path(__file__).resolve().parents[2]
_CAR_CONCEPT = _ROOT / ".runtime" / "harbor-vehicles" / "CarConcept.glb"

_SPECS = {
    "sport": {
        "length": 4.70,
        "width": 1.93,
        "height": 1.24,
        "wheelbase": 2.82,
        "wheel_radius": 0.355,
    },
    "suv": {
        "length": 4.90,
        "width": 2.00,
        "height": 1.73,
        "wheelbase": 2.90,
        "wheel_radius": 0.405,
    },
    "sedan": {
        "length": 4.65,
        "width": 1.90,
        "height": 1.47,
        "wheelbase": 2.77,
        "wheel_radius": 0.355,
    },
    "bus": {
        "length": 10.50,
        "width": 2.50,
        "height": 3.15,
        "wheelbase": 5.60,
        "wheel_radius": 0.49,
    },
}

_BACKGROUND_TEMPLATES: dict[str, bpy.types.Object] = {}


def _linear(channel: int) -> float:
    value = channel / 255.0
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _rgb(value: str) -> tuple[float, float, float, float]:
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", value):
        raise ValueError("color must be six hexadecimal digits without '#'")
    channels = [int(value[i : i + 2], 16) for i in (0, 2, 4)]
    return (*(_linear(channel) for channel in channels), 1.0)


def _material(
    name: str,
    base: tuple[float, float, float, float],
    *,
    metallic: float = 0.0,
    roughness: float = 0.35,
    coat: float = 0.0,
    transmission: float = 0.0,
    alpha: float = 1.0,
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
    role: str = "detail",
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.diffuse_color = (*base[:3], alpha)
    material.use_nodes = True
    material["vehicle_role"] = role
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = base
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in shader.inputs:
        shader.inputs["Coat Weight"].default_value = coat
        shader.inputs["Coat Roughness"].default_value = min(0.35, roughness * 0.65)
    if "Transmission Weight" in shader.inputs:
        shader.inputs["Transmission Weight"].default_value = transmission
    if "Alpha" in shader.inputs:
        shader.inputs["Alpha"].default_value = alpha
    if emission is not None:
        socket = shader.inputs.get("Emission Color") or shader.inputs.get("Emission")
        if socket is not None:
            socket.default_value = emission
        shader.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 1.0:
        material.surface_render_method = "DITHERED"
    return material


def _palette(prefix: str, color: str) -> dict[str, bpy.types.Material]:
    paint = _rgb(color)
    return {
        "paint": _material(
            prefix + ".paint",
            paint,
            metallic=0.78,
            roughness=0.16,
            coat=0.52,
            role="paint",
        ),
        "paint_dark": _material(
            prefix + ".paint-dark",
            tuple(c * 0.33 for c in paint[:3]) + (1.0,),
            metallic=0.72,
            roughness=0.20,
            coat=0.40,
            role="paint_dark",
        ),
        # Near-black transparent glass reads as a featureless hole in Eevee.
        # A little blue lift and roughness keeps windows reflective and legible.
        "glass": _material(
            prefix + ".glass",
            (0.025, 0.055, 0.078, 1.0),
            metallic=0.08,
            roughness=0.13,
            coat=0.32,
            transmission=0.12,
            alpha=0.90,
            role="glass",
        ),
        "rubber": _material(
            prefix + ".rubber",
            (0.004, 0.005, 0.006, 1.0),
            roughness=0.72,
            role="rubber",
        ),
        "black": _material(
            prefix + ".trim",
            (0.018, 0.022, 0.027, 1.0),
            metallic=0.16,
            roughness=0.31,
            role="trim",
        ),
        "metal": _material(
            prefix + ".metal",
            (0.34, 0.38, 0.42, 1.0),
            metallic=0.96,
            roughness=0.15,
            coat=0.15,
            role="metal",
        ),
        "plate": _material(
            prefix + ".plate",
            (0.68, 0.72, 0.76, 1.0),
            metallic=0.14,
            roughness=0.26,
            coat=0.12,
            role="plate",
        ),
        "brake": _material(
            prefix + ".brake",
            (0.19, 0.014, 0.008, 1.0),
            metallic=0.72,
            roughness=0.24,
            role="brake",
        ),
        "head": _material(
            prefix + ".headlight",
            (0.62, 0.78, 1.0, 1.0),
            roughness=0.09,
            emission=(0.62, 0.82, 1.0, 1.0),
            emission_strength=1.7,
            role="headlight",
        ),
        "tail": _material(
            prefix + ".taillight",
            (0.65, 0.003, 0.002, 1.0),
            roughness=0.12,
            emission=(1.0, 0.001, 0.001, 1.0),
            emission_strength=1.45,
            role="taillight",
        ),
        "amber": _material(
            prefix + ".indicator",
            (0.95, 0.16, 0.005, 1.0),
            roughness=0.13,
            emission=(1.0, 0.07, 0.001, 1.0),
            emission_strength=2.2,
            role="indicator",
        ),
        "interior": _material(
            prefix + ".interior",
            (0.028, 0.024, 0.021, 1.0),
            roughness=0.48,
            role="interior",
        ),
    }


def _parent(obj: bpy.types.Object, parent: bpy.types.Object) -> None:
    obj.parent = parent


def _box(
    name: str,
    dimensions: Sequence[float],
    location: Sequence[float],
    material: bpy.types.Material,
    parent: bpy.types.Object,
    *,
    bevel: float = 0.04,
    segments: int = 3,
    rotation: Sequence[float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel > 0:
        modifier = obj.modifiers.new("manufactured edge", "BEVEL")
        modifier.width = bevel
        modifier.segments = segments
        modifier.limit_method = "ANGLE"
        bpy.context.view_layer.objects.active = obj
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.data.materials.append(material)
    _parent(obj, parent)
    return obj


def _ellipsoid(
    name: str,
    scale: Sequence[float],
    location: Sequence[float],
    material: bpy.types.Material,
    parent: bpy.types.Object,
    *,
    segments: int = 32,
    rings: int = 16,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_uv_sphere_add(
        segments=segments, ring_count=rings, location=location
    )
    obj = bpy.context.object
    obj.name = name
    obj.scale = scale
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(material)
    for polygon in obj.data.polygons:
        polygon.use_smooth = True
    _parent(obj, parent)
    return obj


def _loft(
    name: str,
    stations: Sequence[tuple[float, float, float, float]],
    material: bpy.types.Material,
    parent: bpy.types.Object,
    *,
    ring_segments: int = 16,
) -> bpy.types.Object:
    """Create a smooth closed body from ``(y, half_width, centre_z, half_z)`` rings."""

    vertices: list[tuple[float, float, float]] = []
    for y, half_width, centre_z, half_z in stations:
        for index in range(ring_segments):
            angle = math.tau * index / ring_segments
            # A slightly square superellipse keeps shoulder lines crisp while avoiding boxes.
            cosine = math.cos(angle)
            sine = math.sin(angle)
            x = half_width * math.copysign(abs(cosine) ** 0.62, cosine)
            z = centre_z + half_z * math.copysign(abs(sine) ** 0.74, sine)
            vertices.append((x, y, z))
    faces: list[tuple[int, ...]] = []
    for ring in range(len(stations) - 1):
        for index in range(ring_segments):
            nxt = (index + 1) % ring_segments
            a = ring * ring_segments + index
            b = ring * ring_segments + nxt
            c = (ring + 1) * ring_segments + nxt
            d = (ring + 1) * ring_segments + index
            faces.append((a, b, c, d))
    faces.append(tuple(reversed(range(ring_segments))))
    start = (len(stations) - 1) * ring_segments
    faces.append(tuple(start + index for index in range(ring_segments)))
    mesh = bpy.data.meshes.new(name + ".mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(obj)
    obj.data.materials.append(material)
    bevel = obj.modifiers.new("rolled panel edges", "BEVEL")
    bevel.width = 0.024
    bevel.segments = 2
    weighted = obj.modifiers.new("weighted panel normals", "WEIGHTED_NORMAL")
    weighted.keep_sharp = True
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    _parent(obj, parent)
    return obj


def _wheel(
    name: str,
    location: Sequence[float],
    radius: float,
    width: float,
    materials: dict[str, bpy.types.Material],
    parent: bpy.types.Object,
    *,
    detailed: bool,
) -> bpy.types.Object:
    pivot = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(pivot)
    pivot.location = location
    pivot["vehicle_wheel"] = True
    pivot["radius"] = radius
    _parent(pivot, parent)

    bpy.ops.mesh.primitive_torus_add(
        major_segments=40 if detailed else 20,
        minor_segments=12 if detailed else 6,
        major_radius=radius * 0.78,
        minor_radius=radius * 0.22,
        rotation=(0.0, math.pi / 2.0, 0.0),
    )
    tire = bpy.context.object
    tire.name = name + ".tire"
    # The unrotated torus axle is local Z.  Scale that axis before the Y rotation
    # is applied, otherwise the tire radius grows and no longer touches Z=0.
    tire.scale.z = width / (radius * 0.44)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    tire.data.materials.append(materials["rubber"])
    _parent(tire, pivot)

    bpy.ops.mesh.primitive_cylinder_add(
        vertices=40 if detailed else 16,
        radius=radius * 0.61,
        depth=width * 1.03,
        rotation=(0.0, math.pi / 2.0, 0.0),
    )
    rim = bpy.context.object
    rim.name = name + ".rim"
    rim.data.materials.append(materials["metal"])
    _parent(rim, pivot)

    if detailed:
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=40,
            radius=radius * 0.43,
            depth=width * 1.07,
            rotation=(0.0, math.pi / 2.0, 0.0),
        )
        disc = bpy.context.object
        disc.name = name + ".disc"
        disc.data.materials.append(materials["black"])
        _parent(disc, pivot)
        for index in range(10):
            angle = math.tau * index / 10.0
            spoke = _box(
                f"{name}.spoke.{index:02d}",
                (width * 1.12, radius * 0.085, radius * 0.49),
                (0.0, math.sin(angle) * radius * 0.23, math.cos(angle) * radius * 0.23),
                materials["metal"],
                pivot,
                bevel=0.008,
                segments=2,
                rotation=(angle, 0.0, 0.0),
            )
            spoke["wheel_detail"] = True
        caliper = _box(
            name + ".caliper",
            (width * 1.18, radius * 0.15, radius * 0.38),
            (0.0, -radius * 0.23, 0.0),
            materials["brake"],
            pivot,
            bevel=0.02,
        )
        caliper["wheel_detail"] = True
    return pivot


def _build_car(kind: str, color: str, name: str, detailed: bool) -> bpy.types.Object:
    spec = _SPECS[kind]
    length = spec["length"]
    width = spec["width"]
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root["vehicle_kind"] = kind
    root["vehicle_detail"] = (
        "procedural-detailed" if detailed else "procedural-background"
    )
    root["paint_srgb"] = color.upper()
    root["length_m"] = length
    root["width_m"] = width
    materials = _palette(name, color)

    body_z = {"sport": 0.58, "sedan": 0.66, "suv": 0.78}[kind]
    body_half_z = {"sport": 0.39, "sedan": 0.43, "suv": 0.53}[kind]
    front = length / 2.0
    shoulder = width * 0.49
    stations = [
        (-front, shoulder * 0.70, body_z, body_half_z * 0.74),
        (-front * 0.91, shoulder * 0.94, body_z, body_half_z * 0.94),
        (-front * 0.54, shoulder, body_z + 0.02, body_half_z),
        (0.0, shoulder, body_z + 0.05, body_half_z * 1.03),
        (
            front * 0.55,
            shoulder * 0.98,
            body_z + (0.02 if kind != "sport" else -0.04),
            body_half_z,
        ),
        (front * 0.90, shoulder * 0.91, body_z - 0.04, body_half_z * 0.86),
        (front, shoulder * 0.57, body_z - 0.06, body_half_z * 0.56),
    ]
    _loft(
        name + ".body",
        stations,
        materials["paint"],
        root,
        ring_segments=18 if detailed else 10,
    )

    cabin_base = {"sport": 0.82, "sedan": 0.90, "suv": 1.04}[kind]
    cabin_top = spec["height"] - 0.04
    cabin_y = {"sport": -0.20, "sedan": -0.18, "suv": -0.13}[kind]
    cabin_len = {"sport": 2.10, "sedan": 2.55, "suv": 2.85}[kind]
    glass_stations = [
        (
            cabin_y - cabin_len / 2,
            width * 0.36,
            (cabin_base + cabin_top) / 2,
            (cabin_top - cabin_base) * 0.33,
        ),
        (
            cabin_y - cabin_len * 0.36,
            width * 0.41,
            (cabin_base + cabin_top) / 2,
            (cabin_top - cabin_base) * 0.50,
        ),
        (
            cabin_y + cabin_len * 0.31,
            width * 0.40,
            (cabin_base + cabin_top) / 2,
            (cabin_top - cabin_base) * 0.50,
        ),
        (
            cabin_y + cabin_len / 2,
            width * 0.31,
            (cabin_base + cabin_top) / 2,
            (cabin_top - cabin_base) * 0.30,
        ),
    ]
    _loft(
        name + ".glasshouse",
        glass_stations,
        materials["glass"],
        root,
        ring_segments=16 if detailed else 8,
    )
    _box(
        name + ".roof",
        (width * 0.72, cabin_len * 0.54, 0.055),
        (0.0, cabin_y - 0.04, cabin_top),
        materials["paint"],
        root,
        bevel=0.04,
    )

    # Pillars, window borders and shut lines keep the silhouette readable in close shots.
    if detailed:
        for side in (-1.0, 1.0):
            for offset in (-0.65, 0.0, 0.65):
                _box(
                    f"{name}.pillar.{side:+.0f}.{offset:+.2f}",
                    (0.055, 0.075, cabin_top - cabin_base),
                    (
                        side * width * 0.405,
                        cabin_y + offset * cabin_len * 0.42,
                        (cabin_top + cabin_base) / 2,
                    ),
                    materials["black"],
                    root,
                    bevel=0.012,
                )
            _box(
                name + f".door-handle.{side:+.0f}",
                (0.10, 0.025, 0.028),
                (side * (width / 2 - 0.055), cabin_y - 0.15, body_z + 0.29),
                materials["metal"],
                root,
                bevel=0.01,
            )
            _ellipsoid(
                name + f".mirror.{side:+.0f}",
                (0.11, 0.19, 0.075),
                (
                    side * (width / 2 - 0.12),
                    cabin_y + cabin_len * 0.29,
                    cabin_base + 0.14,
                ),
                materials["paint"],
                root,
                segments=20,
                rings=10,
            )
        _box(
            name + ".dashboard",
            (width * 0.72, 0.42, 0.16),
            (0.0, cabin_y + 0.47, cabin_base + 0.07),
            materials["interior"],
            root,
            bevel=0.055,
        )
        for side in (-1.0, 1.0):
            # Keep seat backs below the belt line.  The earlier 0.48 m vertical
            # radius pierced the roof and appeared as two black roof holes.
            _ellipsoid(
                name + f".seat.{side:+.0f}",
                (0.27, 0.35, 0.24),
                (side * 0.34, cabin_y - 0.30, cabin_base + 0.11),
                materials["interior"],
                root,
                segments=20,
                rings=10,
            )

    # A manufactured fascia hides the loft cap and creates a clear bumper line.
    _box(
        name + ".front-fascia",
        (width * 0.93, 0.12, 0.39),
        (0.0, front - 0.075, body_z - 0.05),
        materials["paint"],
        root,
        bevel=0.105,
        segments=4,
    )
    _box(
        name + ".rear-fascia",
        (width * 0.92, 0.11, 0.37),
        (0.0, -front + 0.07, body_z - 0.04),
        materials["paint"],
        root,
        bevel=0.10,
        segments=4,
    )
    # Thin lamps and a restrained grille remain legible without becoming glowing blobs.
    for side in (-1.0, 1.0):
        _ellipsoid(
            name + f".headlight.{side:+.0f}",
            (width * 0.125, 0.032, 0.042),
            (side * width * 0.32, front - 0.009, body_z + 0.13),
            materials["head"],
            root,
            segments=24,
            rings=8,
        )
        _ellipsoid(
            name + f".taillight.{side:+.0f}",
            (width * 0.14, 0.030, 0.050),
            (side * width * 0.31, -front + 0.008, body_z + 0.14),
            materials["tail"],
            root,
            segments=24,
            rings=8,
        )
    _box(
        name + ".grille",
        (width * 0.39, 0.030, 0.14),
        (0.0, front - 0.008, body_z - 0.15),
        materials["black"],
        root,
        bevel=0.045,
    )
    _box(
        name + ".front-plate",
        (0.43, 0.022, 0.105),
        (0.0, front + 0.010, body_z - 0.11),
        materials["plate"],
        root,
        bevel=0.018,
    )
    _box(
        name + ".rear-plate",
        (0.43, 0.022, 0.105),
        (0.0, -front - 0.004, body_z - 0.10),
        materials["plate"],
        root,
        bevel=0.018,
    )
    _box(
        name + ".splitter",
        (width * 0.88, 0.15, 0.045),
        (0.0, front - 0.04, 0.24),
        materials["black"],
        root,
        bevel=0.018,
    )
    _box(
        name + ".rear-diffuser",
        (width * 0.70, 0.12, 0.075),
        (0.0, -front + 0.03, 0.27),
        materials["black"],
        root,
        bevel=0.02,
    )
    _box(
        name + ".undertray",
        (width * 0.76, length * 0.68, 0.055),
        (0.0, 0.0, 0.205),
        materials["black"],
        root,
        bevel=0.022,
    )
    if kind == "suv":
        for side in (-1.0, 1.0):
            _box(
                name + f".roof-rail.{side:+.0f}",
                (0.045, cabin_len * 0.78, 0.052),
                (side * width * 0.31, cabin_y, cabin_top + 0.07),
                materials["metal"],
                root,
                bevel=0.02,
            )
    if kind == "sport":
        _box(
            name + ".rear-spoiler",
            (width * 0.74, 0.18, 0.055),
            (0.0, -front + 0.38, 1.02),
            materials["black"],
            root,
            bevel=0.022,
        )

    axle = spec["wheelbase"] / 2.0
    track = width * 0.89
    for label, x, y in (
        ("front-left", -track / 2.0, axle),
        ("front-right", track / 2.0, axle),
        ("rear-left", -track / 2.0, -axle),
        ("rear-right", track / 2.0, -axle),
    ):
        _wheel(
            name + ".wheel." + label,
            (x, y, spec["wheel_radius"]),
            spec["wheel_radius"],
            0.225 if detailed else 0.20,
            materials,
            root,
            detailed=detailed,
        )
    return root


def _build_bus(color: str, name: str, detailed: bool) -> bpy.types.Object:
    spec = _SPECS["bus"]
    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root["vehicle_kind"] = "bus"
    root["vehicle_detail"] = (
        "procedural-detailed" if detailed else "procedural-background"
    )
    root["paint_srgb"] = color.upper()
    root["length_m"] = spec["length"]
    root["width_m"] = spec["width"]
    materials = _palette(name, color)
    _box(
        name + ".lower-body",
        (2.50, 10.50, 1.02),
        (0.0, 0.0, 0.88),
        materials["paint"],
        root,
        bevel=0.20 if detailed else 0.12,
        segments=4,
    )
    _box(
        name + ".upper-body",
        (2.44, 10.15, 1.80),
        (0.0, -0.03, 2.05),
        materials["paint"],
        root,
        bevel=0.16 if detailed else 0.10,
        segments=4,
    )
    _box(
        name + ".front-windscreen",
        (2.22, 0.055, 1.22),
        (0.0, 5.09, 2.28),
        materials["glass"],
        root,
        bevel=0.12,
    )
    _box(
        name + ".rear-window",
        (2.17, 0.055, 0.83),
        (0.0, -5.10, 2.40),
        materials["glass"],
        root,
        bevel=0.10,
    )
    _box(
        name + ".front-bumper",
        (2.28, 0.13, 0.28),
        (0.0, 5.19, 0.55),
        materials["paint"],
        root,
        bevel=0.09,
    )
    _box(
        name + ".rear-bumper",
        (2.26, 0.13, 0.27),
        (0.0, -5.19, 0.57),
        materials["paint"],
        root,
        bevel=0.09,
    )
    _box(
        name + ".front-grille",
        (0.82, 0.035, 0.13),
        (0.0, 5.265, 0.69),
        materials["black"],
        root,
        bevel=0.035,
    )
    _box(
        name + ".front-plate",
        (0.48, 0.025, 0.12),
        (0.0, 5.290, 0.49),
        materials["plate"],
        root,
        bevel=0.018,
    )
    _box(
        name + ".rear-plate",
        (0.48, 0.025, 0.12),
        (0.0, -5.290, 0.62),
        materials["plate"],
        root,
        bevel=0.018,
    )
    _box(
        name + ".undertray",
        (1.78, 7.55, 0.10),
        (0.0, -0.12, 0.30),
        materials["black"],
        root,
        bevel=0.035,
    )
    window_count = 7 if detailed else 5
    for side in (-1.0, 1.0):
        for index in range(window_count):
            y = -3.77 + index * (7.54 / max(1, window_count - 1))
            _box(
                name + f".side-window.{side:+.0f}.{index:02d}",
                (0.045, 0.91 if detailed else 1.36, 0.80),
                (side * 1.226, y, 2.34),
                materials["glass"],
                root,
                bevel=0.055,
            )
        _box(
            name + f".rub-rail.{side:+.0f}",
            (0.055, 9.90, 0.08),
            (side * 1.218, -0.05, 1.21),
            materials["black"],
            root,
            bevel=0.02,
        )
    # Door leaves, destination display, lamps and roof equipment make this a city bus.
    if detailed:
        for y in (2.75, -2.38):
            for side_y in (-0.32, 0.32):
                _box(
                    name + f".door.{y:+.2f}.{side_y:+.2f}",
                    (0.05, 0.59, 1.69),
                    (-1.228, y + side_y, 1.53),
                    materials["glass"],
                    root,
                    bevel=0.045,
                )
        _box(
            name + ".destination",
            (1.34, 0.04, 0.27),
            (0.0, 5.12, 2.95),
            materials["black"],
            root,
            bevel=0.025,
        )
        _box(
            name + ".hvac",
            (1.42, 2.15, 0.24),
            (0.0, -0.56, 3.02),
            materials["black"],
            root,
            bevel=0.10,
        )
        for side in (-1.0, 1.0):
            _ellipsoid(
                name + f".headlight.{side:+.0f}",
                (0.30, 0.028, 0.055),
                (side * 0.73, 5.265, 0.84),
                materials["head"],
                root,
                segments=24,
                rings=8,
            )
            _ellipsoid(
                name + f".taillight.{side:+.0f}",
                (0.20, 0.027, 0.115),
                (side * 0.83, -5.265, 0.96),
                materials["tail"],
                root,
                segments=24,
                rings=8,
            )
    for label, x, y in (
        ("front-left", -1.05, 2.80),
        ("front-right", 1.05, 2.80),
        ("rear-left", -1.05, -2.80),
        ("rear-right", 1.05, -2.80),
    ):
        _wheel(
            name + ".wheel." + label,
            (x, y, spec["wheel_radius"]),
            spec["wheel_radius"],
            0.29,
            materials,
            root,
            detailed=detailed,
        )
    return root


def _remove_imported_object(obj: bpy.types.Object) -> None:
    for child in list(obj.children):
        _remove_imported_object(child)
    bpy.data.objects.remove(obj, do_unlink=True)


def _world_bounds(objects: Iterable[bpy.types.Object]) -> tuple[Vector, Vector]:
    points = [
        obj.matrix_world @ Vector(corner)
        for obj in objects
        if obj.type == "MESH"
        for corner in obj.bound_box
    ]
    if not points:
        raise RuntimeError("vehicle asset contains no meshes")
    low = Vector(tuple(min(point[axis] for point in points) for axis in range(3)))
    high = Vector(tuple(max(point[axis] for point in points) for axis in range(3)))
    return low, high


def _mesh_minimum_z(objects: Iterable[bpy.types.Object]) -> float:
    """Return the actual vertex minimum, not a rotated bounding-box estimate."""

    values = [
        (obj.matrix_world @ vertex.co).z
        for obj in objects
        if obj.type == "MESH"
        for vertex in obj.data.vertices
    ]
    if not values:
        raise RuntimeError("vehicle part contains no mesh vertices")
    return min(values)


def _build_asset_sport(color: str, name: str) -> bpy.types.Object:
    if not _CAR_CONCEPT.is_file():
        return _build_car("sport", color, name, True)
    before_names = set(bpy.data.objects.keys())
    bpy.ops.import_scene.gltf(
        filepath=str(_CAR_CONCEPT),
        import_shading="NORMALS",
        bone_heuristic="TEMPERANCE",
    )
    imported = [obj for obj in bpy.data.objects if obj.name not in before_names]
    for obj in list(imported):
        lowered = obj.name.lower()
        if any(
            token in lowered
            for token in (
                "license plate",
                "steeringemblem",
                "khronos",
                "wiper",
                "axles",
            )
        ):
            _remove_imported_object(obj)
    imported = [obj for obj in bpy.data.objects if obj.name not in before_names]
    for obj in imported:
        obj.animation_data_clear()

    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    asset = bpy.data.objects.new(name + ".asset", None)
    bpy.context.collection.objects.link(asset)
    _parent(asset, root)
    for obj in imported:
        if obj.parent is None:
            matrix = obj.matrix_world.copy()
            obj.parent = asset
            obj.matrix_world = matrix

    source_wheels = {
        source_name: next((obj for obj in imported if obj.name == source_name), None)
        for source_name in ("WheelFrontL", "WheelFrontR", "WheelRearL", "WheelRearR")
    }
    wheel_meshes = [
        child
        for wheel in source_wheels.values()
        if wheel is not None
        for child in wheel.children_recursive
        if child.type == "MESH"
    ]
    source_wheel_minimum = _mesh_minimum_z(wheel_meshes)

    low, high = _world_bounds(imported)
    current = high - low
    spec = _SPECS["sport"]
    asset.rotation_euler[2] = math.pi  # The source hood points along -Y.
    asset.scale = (
        spec["width"] / current.x,
        spec["length"] / current.y,
        spec["length"] / current.y,
    )
    centre = (low + high) * 0.5
    # The public origin is the tire contact plane.  The concept car contains
    # underside geometry below that plane, so aligning the global mesh minimum
    # makes all four tires visibly hover by roughly 27 cm.
    asset.location = (
        asset.scale.x * centre.x,
        asset.scale.y * centre.y,
        -asset.scale.z * source_wheel_minimum,
    )
    bpy.context.view_layer.update()

    materials = _palette(name, color)
    for obj in imported:
        if obj.type != "MESH":
            continue
        for index, slot in enumerate(obj.material_slots):
            source_name = (slot.material.name if slot.material else "").lower()
            if "paint" in source_name or "panel" in source_name:
                obj.data.materials[index] = (
                    materials["paint"]
                    if "2" not in source_name
                    else materials["paint_dark"]
                )
            elif "glass" in source_name or "window" in source_name:
                obj.data.materials[index] = materials["glass"]
            elif "tire" in source_name:
                obj.data.materials[index] = materials["rubber"]
            elif (
                "rim" in source_name
                or "disc" in source_name
                or "hardware" in source_name
            ):
                obj.data.materials[index] = materials["metal"]
            elif "brake" in source_name and "light" not in source_name:
                obj.data.materials[index] = materials["brake"]
            elif "headlight" in source_name:
                obj.data.materials[index] = materials["head"]
            elif "brakelight" in source_name or "taillight" in source_name:
                obj.data.materials[index] = materials["tail"]
            elif "signal" in source_name:
                obj.data.materials[index] = materials["amber"]
            elif (
                "interior" in source_name
                or "floor" in source_name
                or "dashboard" in source_name
            ):
                obj.data.materials[index] = materials["interior"]
            else:
                obj.data.materials[index] = materials["black"]

    # Preserve each source wheel's authored orientation below a clean roll pivot.
    # Directly keying the imported parent overwrites its rest rotation and turns the
    # wheel face toward the camera after a few metres of travel.
    for source_name, label in (
        ("WheelFrontL", "front-left"),
        ("WheelFrontR", "front-right"),
        ("WheelRearL", "rear-left"),
        ("WheelRearR", "rear-right"),
    ):
        wheel = source_wheels[source_name]
        if wheel is not None:
            children = list(wheel.children)
            pivot = bpy.data.objects.new(name + ".wheel." + label, None)
            bpy.context.collection.objects.link(pivot)
            # Preserve the source wheel node's deliberately authored rest
            # transform.  Its direct mesh children are centred on local X, so a
            # child pivot rolls cleanly without double-transforming the wheel.
            pivot.parent = wheel
            pivot.location = (0.0, 0.0, 0.0)
            pivot.rotation_euler = (0.0, 0.0, 0.0)
            pivot.scale = (1.0, 1.0, 1.0)
            bpy.context.view_layer.update()
            for child in children:
                local = child.matrix_local.copy()
                child.parent = pivot
                child.matrix_local = local
            wheel.name = name + ".wheel-source." + label
            pivot["vehicle_wheel"] = True
            pivot["radius"] = 0.414  # measured radius of the scaled rolling surface

    root["vehicle_kind"] = "sport"
    root["vehicle_detail"] = "khronos-car-concept"
    root["paint_srgb"] = color.upper()
    root["length_m"] = spec["length"]
    root["width_m"] = spec["width"]
    root["asset_source"] = "Khronos glTF Sample Assets / CarConcept"
    root["asset_license"] = "CC-BY-4.0; source logos and textures removed"
    return root


def _clone_tree(source: bpy.types.Object, name: str) -> bpy.types.Object:
    originals = [source] + list(source.children_recursive)
    clones: dict[bpy.types.Object, bpy.types.Object] = {}
    for original in originals:
        clone = original.copy()
        clone.data = original.data
        clone.animation_data_clear()
        clone.hide_render = False
        clone.hide_viewport = False
        bpy.context.collection.objects.link(clone)
        clones[original] = clone
    for original, clone in clones.items():
        clone.parent = clones.get(original.parent)
        clone.matrix_local = original.matrix_local.copy()
    root = clones[source]
    root.name = name
    for obj in clones.values():
        if obj is not root and obj.name.startswith(source.name):
            obj.name = name + obj.name[len(source.name) :]
    return root


def _background_vehicle(kind: str, color: str, name: str) -> bpy.types.Object:
    template = _BACKGROUND_TEMPLATES.get(kind)
    if template is None or template.name not in bpy.data.objects:
        template_name = "__vehicle-template-" + kind
        template = (
            _build_bus("777777", template_name, False)
            if kind == "bus"
            else _build_car(kind, "777777", template_name, False)
        )
        for obj in [template] + list(template.children_recursive):
            obj.hide_render = True
            obj.hide_viewport = True
        _BACKGROUND_TEMPLATES[kind] = template
    root = _clone_tree(template, name)
    paint = _material(
        name + ".paint",
        _rgb(color),
        metallic=0.66,
        roughness=0.23,
        coat=0.32,
        role="paint",
    )
    paint_dark = _material(
        name + ".paint-dark",
        tuple(c * 0.33 for c in _rgb(color)[:3]) + (1.0,),
        metallic=0.61,
        roughness=0.26,
        coat=0.25,
        role="paint_dark",
    )
    for obj in [root] + list(root.children_recursive):
        if obj.type != "MESH":
            continue
        for slot in obj.material_slots:
            role = slot.material.get("vehicle_role") if slot.material else None
            if role in {"paint", "paint_dark"}:
                slot.link = "OBJECT"
                slot.material = paint if role == "paint" else paint_dark
    root["paint_srgb"] = color.upper()
    return root


def make(kind: str, color: str, name: str, detailed: bool = True) -> bpy.types.Object:
    """Create a vehicle and return its road-contact Empty.

    ``kind`` is ``sport``, ``suv``, ``sedan`` or ``bus``.  ``color`` is a
    six-digit sRGB hexadecimal value without ``#``.  Detailed sport cars use the
    cached Khronos asset when available; other detailed vehicles use original
    smooth procedural bodies.  Background vehicles share mesh datablocks.
    """

    if kind not in _SPECS:
        raise ValueError(f"unknown vehicle kind {kind!r}; expected {sorted(_SPECS)}")
    _rgb(color)
    if not name or name in bpy.data.objects:
        raise ValueError(
            "name must be non-empty and unique in the current Blender file"
        )
    if not detailed:
        return _background_vehicle(kind, color, name)
    if kind == "sport":
        return _build_asset_sport(color, name)
    if kind == "bus":
        return _build_bus(color, name, True)
    return _build_car(kind, color, name, True)


def wheel_objects(root: bpy.types.Object) -> list[bpy.types.Object]:
    """Return the four wheel pivots in stable name order."""

    wheels = [obj for obj in root.children_recursive if bool(obj.get("vehicle_wheel"))]
    return sorted(wheels, key=lambda obj: obj.name)


def keyframe_path(
    root: bpy.types.Object,
    samples: Sequence[tuple[int, Sequence[float], float]],
    *,
    interpolation: str = "BEZIER",
) -> None:
    """Keyframe root motion and matching wheel roll.

    Each sample is ``(frame, (x, y, z), heading_radians)``.  Heading zero points
    along +Y.  Wheel pivots roll around local X using travelled world distance
    and their tagged radius.  Use ``LINEAR`` interpolation for measured paths.
    """

    if not samples:
        raise ValueError("samples must contain at least one motion key")
    wheels = wheel_objects(root)
    cumulative = 0.0
    previous = Vector(samples[0][1])
    for frame, position, heading in samples:
        point = Vector(position)
        cumulative += (point - previous).length
        previous = point
        root.location = point
        root.rotation_euler[2] = heading
        root.keyframe_insert("location", frame=frame)
        root.keyframe_insert("rotation_euler", index=2, frame=frame)
        for wheel in wheels:
            radius = float(wheel.get("radius", 0.35))
            wheel.rotation_mode = "XYZ"
            wheel.rotation_euler[0] = -cumulative / radius
            wheel.keyframe_insert("rotation_euler", index=0, frame=frame)
    if root.animation_data and root.animation_data.action:
        for curve in root.animation_data.action.fcurves:
            for key in curve.keyframe_points:
                key.interpolation = interpolation
    for wheel in wheels:
        if wheel.animation_data and wheel.animation_data.action:
            for curve in wheel.animation_data.action.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = interpolation


__all__ = ["make", "wheel_objects", "keyframe_path"]
