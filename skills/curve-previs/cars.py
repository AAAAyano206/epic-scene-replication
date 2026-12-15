"""Low-poly, original vehicle assets for the curve-previs Blender scene.

The public entry point is :func:`build`.  Every returned object is unparented and
uses local metres with +Y pointing through the nose, +X to the driver's right,
and Z up.  The body origin remains at the road contact plane and each wheel
origin remains at its axle centre, which lets the caller animate the whole car
or spin the wheels without compensating transforms.
"""

from __future__ import annotations

import math
import re

import bpy

_SPECS = {
    "suv": {
        "width": 1.98,
        "length": 4.78,
        "wheelbase": 2.86,
        "wheel_radius": 0.39,
        "body_z": 0.72,
        "body_height": 0.82,
        "cabin": (1.66, 2.28, 0.82),
        "cabin_y": -0.23,
        "cabin_z": 1.31,
        "glass_z": 1.37,
        "lamp_z": 0.83,
        "mirror_z": 1.28,
    },
    "sport": {
        "width": 1.96,
        "length": 4.72,
        "wheelbase": 2.76,
        "wheel_radius": 0.34,
        "body_z": 0.45,
        "body_height": 0.54,
        "cabin": (1.50, 1.72, 0.54),
        "cabin_y": -0.40,
        "cabin_z": 0.95,
        "glass_z": 0.97,
        "lamp_z": 0.51,
        "mirror_z": 0.91,
    },
    "sedan": {
        "width": 1.92,
        "length": 4.76,
        "wheelbase": 2.82,
        "wheel_radius": 0.35,
        "body_z": 0.57,
        "body_height": 0.70,
        "cabin": (1.58, 2.18, 0.67),
        "cabin_y": -0.25,
        "cabin_z": 1.12,
        "glass_z": 1.16,
        "lamp_z": 0.70,
        "mirror_z": 1.06,
    },
}


def _rgb(value: str) -> tuple[float, float, float, float]:
    if not re.fullmatch(r"[0-9a-fA-F]{6}", value):
        raise ValueError("color must be a six-digit sRGB hexadecimal string")

    # Blender's shader inputs expect scene-linear values.
    def linear(channel: int) -> float:
        v = channel / 255.0
        return v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4

    channels = tuple(int(value[i : i + 2], 16) for i in (0, 2, 4))
    return (*map(linear, channels), 1.0)


def _material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    metallic: float = 0.0,
    roughness: float = 0.34,
    emission: tuple[float, float, float, float] | None = None,
    emission_strength: float = 0.0,
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in shader.inputs:
        shader.inputs["Coat Weight"].default_value = 0.35 if metallic else 0.08
        shader.inputs["Coat Roughness"].default_value = 0.12
    if emission is not None:
        socket = shader.inputs.get("Emission Color") or shader.inputs.get("Emission")
        if socket is not None:
            socket.default_value = emission
        shader.inputs["Emission Strength"].default_value = emission_strength
    return material


def _activate(obj: bpy.types.Object) -> None:
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def _box(
    name: str,
    dimensions: tuple[float, float, float],
    location: tuple[float, float, float],
    material: bpy.types.Material,
    *,
    bevel: float = 0.04,
    rotation: tuple[float, float, float] = (0.0, 0.0, 0.0),
    segments: int = 2,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(location=location, rotation=rotation)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    _activate(obj)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        modifier = obj.modifiers.new("soft stamped edge", "BEVEL")
        modifier.width = bevel
        modifier.segments = segments
        modifier.limit_method = "ANGLE"
        bpy.ops.object.modifier_apply(modifier=modifier.name)
    obj.data.materials.append(material)
    return obj


def _cylinder(
    name: str,
    radius: float,
    depth: float,
    location: tuple[float, float, float],
    material: bpy.types.Material,
    *,
    vertices: int = 20,
    rotation: tuple[float, float, float] = (0.0, math.pi / 2.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        end_fill_type="NGON",
        location=location,
        rotation=rotation,
    )
    obj = bpy.context.object
    obj.name = name
    obj.data.materials.append(material)
    _activate(obj)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    return obj


def _join(
    objects: list[bpy.types.Object], active: bpy.types.Object, name: str
) -> bpy.types.Object:
    bpy.ops.object.select_all(action="DESELECT")
    for obj in objects:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = active
    bpy.ops.object.join()
    active.name = name
    return active


def _origin_at_world_zero(obj: bpy.types.Object) -> None:
    """Move an object's origin to the scene origin without moving its mesh."""

    old_cursor = bpy.context.scene.cursor.location.copy()
    bpy.context.scene.cursor.location = (0.0, 0.0, 0.0)
    _activate(obj)
    bpy.ops.object.origin_set(type="ORIGIN_CURSOR", center="MEDIAN")
    bpy.context.scene.cursor.location = old_cursor


def _wheel(
    name: str,
    location: tuple[float, float, float],
    radius: float,
    tire: bpy.types.Material,
    alloy: bpy.types.Material,
    dark: bpy.types.Material,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_torus_add(
        align="WORLD",
        major_segments=24,
        minor_segments=8,
        location=location,
        rotation=(0.0, math.pi / 2.0, 0.0),
        major_radius=radius * 0.73,
        minor_radius=radius * 0.27,
    )
    outer = bpy.context.object
    outer.name = name + ".tire"
    outer.data.materials.append(tire)
    _activate(outer)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)

    parts = [outer]
    parts.append(
        _cylinder(name + ".rim", radius * 0.61, 0.235, location, alloy, vertices=24)
    )
    parts.append(
        _cylinder(name + ".hub", radius * 0.14, 0.255, location, dark, vertices=20)
    )
    # Five thick spokes remain legible in motion and cost very little geometry.
    for index in range(5):
        angle = index * math.tau / 5.0
        parts.append(
            _box(
                f"{name}.spoke.{index}",
                (0.255, radius * 0.10, radius * 0.47),
                (
                    location[0],
                    location[1] + math.sin(angle) * radius * 0.22,
                    location[2] + math.cos(angle) * radius * 0.22,
                ),
                alloy,
                bevel=0.012,
                rotation=(angle, 0.0, 0.0),
                segments=1,
            )
        )
    wheel = _join(parts, outer, name)
    wheel["radius"] = radius
    return wheel


def build(
    kind: str, color: str, name: str
) -> tuple[bpy.types.Object, list[bpy.types.Object]]:
    """Build one unbranded vehicle and return ``(body, four_wheels)``.

    The wheel order is front-left, front-right, rear-left, rear-right.  Existing
    objects are never reused, so callers may create several cars with the same
    visual specification and subsequently link their meshes if desired.
    """

    if kind not in _SPECS:
        raise ValueError(
            f"unknown vehicle kind {kind!r}; expected one of {sorted(_SPECS)}"
        )
    if not name or "." in name:
        raise ValueError("name must be a non-empty simple identifier")
    spec = _SPECS[kind]

    paint = _material(name + ".paint", _rgb(color), metallic=0.72, roughness=0.18)
    black = _material(
        name + ".trim", (0.008, 0.011, 0.014, 1.0), metallic=0.18, roughness=0.27
    )
    glass = _material(
        name + ".glass", (0.012, 0.028, 0.040, 1.0), metallic=0.42, roughness=0.10
    )
    chrome = _material(
        name + ".alloy", (0.32, 0.38, 0.41, 1.0), metallic=0.94, roughness=0.16
    )
    tire_mat = _material(name + ".rubber", (0.006, 0.007, 0.008, 1.0), roughness=0.72)
    headlight = _material(
        name + ".headlight",
        (0.75, 0.88, 1.0, 1.0),
        roughness=0.12,
        emission=(0.65, 0.84, 1.0, 1.0),
        emission_strength=5.5,
    )
    taillight = _material(
        name + ".taillight",
        (0.65, 0.005, 0.004, 1.0),
        roughness=0.18,
        emission=(1.0, 0.003, 0.002, 1.0),
        emission_strength=2.5,
    )

    width = spec["width"]
    length = spec["length"]
    body_z = spec["body_z"]
    body_height = spec["body_height"]
    front_y = length / 2.0

    shell = _box(
        name + ".main-shell",
        (width, length, body_height),
        (0.0, 0.0, body_z),
        paint,
        bevel=0.18 if kind != "sport" else 0.24,
        segments=3,
    )
    parts = [shell]
    # A dark lower sill grounds the car and hides the deliberately simple wheel arches.
    parts.append(
        _box(
            name + ".lower-sill",
            (width * 0.98, length * 0.91, 0.20),
            (0.0, -0.03, spec["wheel_radius"] * 0.78),
            black,
            bevel=0.055,
        )
    )
    cabin_w, cabin_l, cabin_h = spec["cabin"]
    # Raked glasshouse, narrower at the roof. Each body has a distinct screen angle.
    floor_z = body_z + body_height * 0.5 - 0.035
    top_z = spec["cabin_z"] + cabin_h * 0.5
    roof_l = cabin_l * (0.88 if kind == "suv" else 0.78)
    cy = spec["cabin_y"]
    windscreen_y = cy + cabin_l * 0.55
    glasshouse = _box(
        name + ".windows",
        (cabin_w, cabin_l, top_z - floor_z),
        (0, cy, (top_z + floor_z) / 2),
        glass,
        bevel=0.09,
        segments=3,
    )
    rake = {"sport": 0.88, "sedan": 0.66, "suv": 0.34}[kind]
    for v in glasshouse.data.vertices:
        h = v.co.z / (top_z - floor_z) + 0.5
        v.co.x *= 1.035 - 0.13 * h
        v.co.y *= (roof_l + 2 * rake * (1 - h)) / cabin_l
    parts.append(glasshouse)
    parts.append(
        _box(
            name + ".roof",
            (cabin_w * 0.92, roof_l + 0.05, 0.068),
            (0, cy, top_z - 0.003),
            paint,
            bevel=0.032,
        )
    )
    for side in (-1.0, 1.0):
        parts.append(
            _box(
                name + ".pillar",
                (0.054, 0.085, top_z - floor_z),
                (side * cabin_w * 0.483, cy - 0.09, (top_z + floor_z) / 2),
                black,
                bevel=0.012,
                rotation=(0, -side * 0.18, 0),
            )
        )
    if kind == "sport":
        for v in shell.data.vertices:
            u = max(0.0, (v.co.y - 0.6) / 1.8)
            v.co.z -= 0.116 * u * max(0.0, v.co.z / body_height + 0.5)
            v.co.x *= 1 - 0.10 * u
    # A short glass roof breaks up the painted cabin mass in high-angle scale shots.
    parts.append(
        _box(
            name + ".glass-roof",
            (cabin_w * 0.66, cabin_l * 0.30, 0.035),
            (0.0, spec["cabin_y"] - 0.05, spec["cabin_z"] + cabin_h * 0.51),
            glass,
            bevel=0.08,
        )
    )

    # Front fascia carries enough highlights for identity tracking in a 1344 px frame.
    grille_w = width * (0.49 if kind == "sport" else 0.55)
    parts.append(
        _box(
            name + ".grille",
            (grille_w, 0.075, 0.28 if kind != "sport" else 0.22),
            (0.0, front_y + 0.008, spec["lamp_z"] - 0.16),
            black,
            bevel=0.06,
        )
    )
    for index in range(5):
        parts.append(
            _box(
                f"{name}.grille-bar.{index}",
                (0.018, 0.087, 0.21 if kind != "sport" else 0.16),
                ((index - 2) * grille_w / 6.5, front_y + 0.008, spec["lamp_z"] - 0.16),
                chrome,
                bevel=0.005,
                segments=1,
            )
        )
    for side in (-1.0, 1.0):
        parts.append(
            _box(
                name + (".headlight-left" if side < 0 else ".headlight-right"),
                (
                    0.47 if kind != "sport" else 0.39,
                    0.09,
                    0.105 if kind != "sport" else 0.068,
                ),
                (
                    side * width * 0.327,
                    front_y + 0.006,
                    spec["lamp_z"] - (0.075 if kind == "sport" else 0.0),
                ),
                headlight,
                bevel=0.07,
                rotation=(0.0, 0.0, side * math.radians(5)),
            )
        )
        parts.append(
            _box(
                name + (".intake-left" if side < 0 else ".intake-right"),
                (0.35, 0.08, 0.17),
                (side * width * 0.36, front_y + 0.008, spec["lamp_z"] - 0.245),
                black,
                bevel=0.055,
            )
        )
        parts.append(
            _box(
                name + (".tail-left" if side < 0 else ".tail-right"),
                (0.45, 0.075, 0.14),
                (side * width * 0.32, -front_y + 0.05, spec["lamp_z"] + 0.02),
                taillight,
                bevel=0.055,
            )
        )
        # Mirrors define the overall width but stay inside the requested 2.24 m envelope.
        mirror_x = side * min(1.01, width * 0.52)
        parts.append(
            _box(
                name + (".mirror-left" if side < 0 else ".mirror-right"),
                (0.20, 0.31, 0.13),
                (mirror_x, windscreen_y - 0.29, spec["mirror_z"]),
                paint,
                bevel=0.065,
            )
        )

    if kind == "suv":
        # Roof rails and a wide skid plate distinguish the tall silhouette.
        for side in (-1.0, 1.0):
            parts.append(
                _box(
                    name + (".rail-left" if side < 0 else ".rail-right"),
                    (0.045, 2.12, 0.055),
                    (side * 0.58, -0.26, 1.79),
                    chrome,
                    bevel=0.02,
                )
            )
        parts.append(
            _box(
                name + ".skid",
                (0.84, 0.09, 0.11),
                (0, front_y - 0.06, 0.33),
                chrome,
                bevel=0.035,
            )
        )
    elif kind == "sport":
        # A shallow splitter and rear deck spoiler make the low car readable at distance.
        parts.append(
            _box(
                name + ".splitter",
                (1.70, 0.24, 0.065),
                (0, front_y - 0.13, 0.22),
                black,
                bevel=0.025,
            )
        )
        parts.append(
            _box(
                name + ".spoiler",
                (1.42, 0.20, 0.07),
                (0, -front_y + 0.24, 0.95),
                black,
                bevel=0.025,
            )
        )
    else:
        parts.append(
            _box(
                name + ".lower-chrome",
                (0.82, 0.09, 0.045),
                (0, front_y - 0.06, 0.36),
                chrome,
                bevel=0.018,
            )
        )

    body = _join(parts, shell, name + ".body")
    _origin_at_world_zero(body)
    body["vehicle_kind"] = kind
    body["paint_srgb"] = color.upper()

    wheels = []
    track = width - 0.10
    axle = spec["wheelbase"] / 2.0
    for label, x, y in (
        ("front-left", -track / 2.0, axle),
        ("front-right", track / 2.0, axle),
        ("rear-left", -track / 2.0, -axle),
        ("rear-right", track / 2.0, -axle),
    ):
        wheels.append(
            _wheel(
                f"{name}.wheel.{label}",
                (x, y, spec["wheel_radius"]),
                spec["wheel_radius"],
                tire_mat,
                chrome,
                black,
            )
        )
    return body, wheels
