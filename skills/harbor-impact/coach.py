"""Detailed original low-floor city coach for the harbor impact sequence.

The module is deliberately side-effect free on import.  :func:`make` builds one
bus in the current collection and returns a ground-contact Empty.  Coordinates
are metres, Z-up, and the vehicle nose points along +Y.
"""

from __future__ import annotations

import math
import re
from collections.abc import Sequence
from pathlib import Path

import bpy


LENGTH = 10.50
WIDTH = 2.50
HEIGHT = 3.15
WHEEL_RADIUS = 0.49
_ROOT = Path(__file__).resolve().parents[2]
_CITY_BUS = _ROOT / ".runtime" / "impact" / "coach-city-bus-import.glb"


def _linear(channel: int) -> float:
    value = channel / 255.0
    return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4


def _rgb(value: str) -> tuple[float, float, float, float]:
    if not re.fullmatch(r"[0-9A-Fa-f]{6}", value):
        raise ValueError("paint must be six hexadecimal digits without '#'")
    return (*(_linear(int(value[index : index + 2], 16)) for index in (0, 2, 4)), 1.0)


def _material(
    name: str,
    color: tuple[float, float, float, float],
    *,
    metallic: float = 0.0,
    roughness: float = 0.36,
    coat: float = 0.0,
    transmission: float = 0.0,
    alpha: float = 1.0,
    emission: tuple[float, float, float, float] | None = None,
    strength: float = 0.0,
    role: str = "detail",
) -> bpy.types.Material:
    result = bpy.data.materials.new(name)
    result.diffuse_color = (*color[:3], alpha)
    result.use_nodes = True
    result["vehicle_role"] = role
    shader = result.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Coat Weight"].default_value = coat
    shader.inputs["Coat Roughness"].default_value = min(0.32, roughness)
    shader.inputs["Transmission Weight"].default_value = transmission
    shader.inputs["Alpha"].default_value = alpha
    if emission is not None:
        shader.inputs["Emission Color"].default_value = emission
        shader.inputs["Emission Strength"].default_value = strength
    if alpha < 1.0:
        result.surface_render_method = "DITHERED"
    return result


def _palette(prefix: str, paint_hex: str) -> dict[str, bpy.types.Material]:
    paint = _rgb(paint_hex)
    return {
        "paint": _material(
            prefix + ".paint",
            paint,
            metallic=0.72,
            roughness=0.19,
            coat=0.55,
            role="paint",
        ),
        "navy": _material(
            prefix + ".teal",
            (0.010, 0.205, 0.165, 1),
            metallic=0.48,
            roughness=0.20,
            coat=0.48,
            role="paint_dark",
        ),
        "glass": _material(
            prefix + ".glass",
            (0.018, 0.047, 0.071, 1),
            metallic=0.10,
            roughness=0.10,
            coat=0.45,
            transmission=0.18,
            alpha=0.83,
            role="glass",
        ),
        "black": _material(
            prefix + ".black", (0.006, 0.008, 0.010, 1), roughness=0.31, role="trim"
        ),
        "rubber": _material(
            prefix + ".rubber", (0.003, 0.004, 0.005, 1), roughness=0.76, role="rubber"
        ),
        "metal": _material(
            prefix + ".metal",
            (0.29, 0.34, 0.38, 1),
            metallic=0.94,
            roughness=0.16,
            role="metal",
        ),
        "floor": _material(
            prefix + ".floor", (0.045, 0.050, 0.054, 1), roughness=0.70, role="interior"
        ),
        "seat": _material(
            prefix + ".seat", (0.025, 0.12, 0.18, 1), roughness=0.50, role="interior"
        ),
        "yellow": _material(
            prefix + ".yellow",
            (0.80, 0.45, 0.028, 1),
            metallic=0.50,
            roughness=0.24,
            role="interior",
        ),
        "white": _material(
            prefix + ".white",
            (0.70, 0.74, 0.77, 1),
            roughness=0.20,
            emission=(0.65, 0.74, 0.83, 1),
            strength=2.8,
            role="headlight",
        ),
        "red": _material(
            prefix + ".red",
            (0.42, 0.004, 0.002, 1),
            roughness=0.15,
            emission=(1.0, 0.001, 0.001, 1),
            strength=2.5,
            role="taillight",
        ),
        "amber": _material(
            prefix + ".amber",
            (0.88, 0.13, 0.003, 1),
            roughness=0.14,
            emission=(1.0, 0.10, 0.001, 1),
            strength=3.2,
            role="indicator",
        ),
        "display": _material(
            prefix + ".display",
            (0.005, 0.003, 0.001, 1),
            roughness=0.22,
            role="display",
        ),
        "led": _material(
            prefix + ".led",
            (0.72, 0.20, 0.004, 1),
            roughness=0.28,
            emission=(1.0, 0.19, 0.002, 1),
            strength=7.5,
            role="display",
        ),
        "plate": _material(
            prefix + ".plate", (0.73, 0.75, 0.68, 1), roughness=0.29, role="plate"
        ),
    }


def _link_parent(obj: bpy.types.Object, parent: bpy.types.Object) -> bpy.types.Object:
    obj.parent = parent
    return obj


def _box(
    name: str,
    dimensions: Sequence[float],
    location: Sequence[float],
    material: bpy.types.Material,
    parent: bpy.types.Object,
    *,
    bevel: float = 0.025,
    segments: int = 3,
    rotation: Sequence[float] = (0.0, 0.0, 0.0),
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cube_add(location=location, rotation=rotation)
    result = bpy.context.object
    result.name = name
    result.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        modifier = result.modifiers.new("soft manufactured edge", "BEVEL")
        modifier.width = bevel
        modifier.segments = segments
        modifier.limit_method = "ANGLE"
    result.data.materials.append(material)
    return _link_parent(result, parent)


def _cylinder(
    name: str,
    radius: float,
    depth: float,
    location: Sequence[float],
    material: bpy.types.Material,
    parent: bpy.types.Object,
    *,
    rotation: Sequence[float] = (0.0, 0.0, 0.0),
    vertices: int = 32,
) -> bpy.types.Object:
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=vertices,
        radius=radius,
        depth=depth,
        location=location,
        rotation=rotation,
    )
    result = bpy.context.object
    result.name = name
    result.data.materials.append(material)
    for face in result.data.polygons:
        face.use_smooth = True
    return _link_parent(result, parent)


def _tube(
    name: str,
    points: Sequence[Sequence[float]],
    radius: float,
    material: bpy.types.Material,
    parent: bpy.types.Object,
) -> bpy.types.Object:
    curve = bpy.data.curves.new(name + ".curve", "CURVE")
    curve.dimensions = "3D"
    curve.bevel_depth = radius
    curve.bevel_resolution = 2
    spline = curve.splines.new("POLY")
    spline.points.add(len(points) - 1)
    for point, coordinate in zip(spline.points, points, strict=True):
        point.co = (*coordinate, 1.0)
    result = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(result)
    result.data.materials.append(material)
    return _link_parent(result, parent)


def _text(
    name: str,
    body: str,
    location: Sequence[float],
    rotation: Sequence[float],
    size: float,
    material: bpy.types.Material,
    parent: bpy.types.Object,
) -> bpy.types.Object:
    curve = bpy.data.curves.new(name + ".curve", "FONT")
    curve.body = body
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = size
    curve.extrude = 0.004
    curve.bevel_depth = 0.002
    result = bpy.data.objects.new(name, curve)
    bpy.context.collection.objects.link(result)
    result.location = location
    result.rotation_euler = rotation
    result.data.materials.append(material)
    return _link_parent(result, parent)


def _loft_shell(
    name: str, material: bpy.types.Material, parent: bpy.types.Object
) -> bpy.types.Object:
    """Smooth closed bus skin with tapered, radiused front and rear corners."""

    # y, half-width, centre-z, half-height.  The extrema remain exactly inside
    # the declared 10.50 x 2.50 x 3.15 metre package.
    stations = (
        (-5.25, 0.94, 1.57, 1.40),
        (-5.15, 1.17, 1.57, 1.51),
        (-4.82, 1.235, 1.57, 1.55),
        (-2.50, 1.25, 1.57, 1.57),
        (2.45, 1.25, 1.57, 1.57),
        (4.78, 1.235, 1.57, 1.55),
        (5.13, 1.16, 1.56, 1.49),
        (5.25, 0.90, 1.50, 1.32),
    )
    ring_segments = 24
    vertices: list[tuple[float, float, float]] = []
    for y, half_width, centre_z, half_height in stations:
        for index in range(ring_segments):
            angle = math.tau * index / ring_segments
            c, s = math.cos(angle), math.sin(angle)
            # Superellipse gives the characteristic upright coach sides while
            # leaving genuinely curved roof shoulders and lower skirts.
            x = half_width * math.copysign(abs(c) ** 0.56, c)
            z = centre_z + half_height * math.copysign(abs(s) ** 0.64, s)
            vertices.append((x, y, max(0.02, min(3.15, z))))
    faces: list[tuple[int, ...]] = []
    for station in range(len(stations) - 1):
        for index in range(ring_segments):
            nxt = (index + 1) % ring_segments
            a = station * ring_segments + index
            b = station * ring_segments + nxt
            c = (station + 1) * ring_segments + nxt
            d = (station + 1) * ring_segments + index
            faces.append((a, b, c, d))
    faces.append(tuple(reversed(range(ring_segments))))
    final = (len(stations) - 1) * ring_segments
    faces.append(tuple(final + index for index in range(ring_segments)))
    mesh = bpy.data.meshes.new(name + ".mesh")
    mesh.from_pydata(vertices, [], faces)
    mesh.update()
    result = bpy.data.objects.new(name, mesh)
    bpy.context.collection.objects.link(result)
    result.data.materials.append(material)
    for face in mesh.polygons:
        face.use_smooth = True
    bevel = result.modifiers.new("pressed panel seams", "BEVEL")
    bevel.width = 0.012
    bevel.segments = 2
    return _link_parent(result, parent)


def _wheel(
    name: str,
    x: float,
    y: float,
    materials: dict[str, bpy.types.Material],
    root: bpy.types.Object,
) -> bpy.types.Object:
    pivot = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(pivot)
    pivot.location = (x, y, WHEEL_RADIUS)
    pivot["vehicle_wheel"] = True
    pivot["wheel_radius"] = WHEEL_RADIUS
    pivot["radius"] = WHEEL_RADIUS
    pivot["axle_axis"] = "local-X"
    pivot.parent = root
    bpy.ops.mesh.primitive_torus_add(
        major_segments=48,
        minor_segments=14,
        major_radius=WHEEL_RADIUS * 0.78,
        minor_radius=WHEEL_RADIUS * 0.22,
        rotation=(0.0, math.pi / 2.0, 0.0),
    )
    tire = bpy.context.object
    tire.name = name + ".tire"
    tire.scale.z = 0.30 / (WHEEL_RADIUS * 0.44)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    tire.data.materials.append(materials["rubber"])
    tire.parent = pivot
    # Radial tread blocks read in close three-quarter shots.
    for index in range(24):
        angle = math.tau * index / 24
        block = _box(
            name + f".tread.{index:02d}",
            (0.318, 0.052, 0.022),
            (
                0.0,
                math.sin(angle) * WHEEL_RADIUS * 0.965,
                math.cos(angle) * WHEEL_RADIUS * 0.965,
            ),
            materials["rubber"],
            pivot,
            bevel=0.006,
            segments=1,
            rotation=(angle, 0.0, 0.0),
        )
        block["wheel_detail"] = True
    _cylinder(
        name + ".rim",
        WHEEL_RADIUS * 0.60,
        0.325,
        (0, 0, 0),
        materials["metal"],
        pivot,
        rotation=(0, math.pi / 2, 0),
        vertices=48,
    )
    _cylinder(
        name + ".hub",
        WHEEL_RADIUS * 0.22,
        0.345,
        (0, 0, 0),
        materials["black"],
        pivot,
        rotation=(0, math.pi / 2, 0),
        vertices=32,
    )
    for index in range(10):
        angle = math.tau * index / 10
        _cylinder(
            name + f".lug.{index:02d}",
            0.025,
            0.355,
            (0.0, math.sin(angle) * 0.17, math.cos(angle) * 0.17),
            materials["metal"],
            pivot,
            rotation=(0, math.pi / 2, 0),
            vertices=12,
        )
    return pivot


def _wheel_arches(
    name: str, materials: dict[str, bpy.types.Material], root: bpy.types.Object
) -> None:
    """Raised black arch rings visually cut the wheel openings from the side skin."""

    for side in (-1, 1):
        for axle_name, y in (("front", 3.18), ("rear", -3.10)):
            bpy.ops.mesh.primitive_torus_add(
                major_segments=48,
                minor_segments=8,
                major_radius=0.555,
                minor_radius=0.030,
                location=(side * 1.276, y, 0.49),
                rotation=(0.0, math.pi / 2.0, 0.0),
            )
            arch = bpy.context.object
            arch.name = name + f".wheel-arch.{axle_name}.{side:+d}"
            arch.data.materials.append(materials["black"])
            arch.parent = root
            # A black inner liner behind the tire prevents the bright side panel
            # from showing through the nominal wheel opening.
            _cylinder(
                name + f".wheel-well.{axle_name}.{side:+d}",
                0.535,
                0.022,
                (side * 1.268, y, 0.49),
                materials["black"],
                root,
                rotation=(0, math.pi / 2, 0),
                vertices=48,
            )


def _windows(
    name: str, materials: dict[str, bpy.types.Material], root: bpy.types.Object
) -> None:
    # Continuous black window band plus inset panes and mullions avoids the toy
    # appearance caused by unrelated window boxes.
    for side in (-1, 1):
        x = side * 1.244
        _box(
            name + f".window-band.{side:+d}",
            (0.030, 8.78, 1.04),
            (x, -0.10, 2.27),
            materials["black"],
            root,
            bevel=0.055,
        )
        spans = (
            (-4.25, -3.35),
            (-3.22, -2.18),
            (-2.05, -0.95),
            (-0.82, 0.30),
            (0.44, 1.48),
            (1.62, 2.62),
            (2.76, 3.67),
            (3.80, 4.40),
        )
        for index, (low, high) in enumerate(spans):
            # Right side has real glazed doors at the front and centre.
            material = materials["glass"]
            _box(
                name + f".side-glass.{side:+d}.{index:02d}",
                (0.037, high - low, 0.91),
                (x + side * 0.012, (low + high) / 2, 2.30),
                material,
                root,
                bevel=0.035,
            )
        for y in (-3.28, -2.11, -0.89, 0.36, 1.55, 2.70, 3.74):
            _box(
                name + f".mullion.{side:+d}.{y:+.2f}",
                (0.052, 0.055, 1.05),
                (x + side * 0.026, y, 2.27),
                materials["black"],
                root,
                bevel=0.012,
            )
        _box(
            name + f".belt.{side:+d}",
            (0.050, 9.72, 0.095),
            (side * 1.245, -0.05, 1.61),
            materials["navy"],
            root,
            bevel=0.022,
        )


def _doors(
    name: str, materials: dict[str, bpy.types.Material], root: bpy.types.Object
) -> None:
    # Two double-leaf low-floor doors on the kerb side (left in local coordinates).
    side = -1
    x = side * 1.269
    for centre in (3.05, -1.50):
        for leaf in (-0.39, 0.39):
            _box(
                name + f".door.{centre:+.2f}.{leaf:+.2f}",
                (0.042, 0.72, 1.72),
                (x, centre + leaf, 1.46),
                materials["glass"],
                root,
                bevel=0.040,
            )
            _box(
                name + f".door-frame.{centre:+.2f}.{leaf:+.2f}",
                (0.052, 0.045, 1.76),
                (x - 0.009, centre + leaf, 1.46),
                materials["black"],
                root,
                bevel=0.010,
            )
        _box(
            name + f".door-divider.{centre:+.2f}",
            (0.054, 0.052, 1.77),
            (x - 0.010, centre, 1.46),
            materials["black"],
            root,
            bevel=0.010,
        )
        _box(
            name + f".step.{centre:+.2f}",
            (0.17, 1.47, 0.075),
            (-1.19, centre, 0.28),
            materials["metal"],
            root,
            bevel=0.018,
        )
        for offset in (-0.25, 0.25):
            _tube(
                name + f".door-handle.{centre:+.2f}.{offset:+.2f}",
                ((-1.302, centre + offset, 0.78), (-1.302, centre + offset, 1.72)),
                0.016,
                materials["yellow"],
                root,
            )


def _interior(
    name: str, materials: dict[str, bpy.types.Material], root: bpy.types.Object
) -> None:
    _box(
        name + ".floor",
        (2.12, 9.55, 0.09),
        (0, -0.05, 0.49),
        materials["floor"],
        root,
        bevel=0.035,
    )
    _box(
        name + ".dashboard",
        (1.94, 0.55, 0.46),
        (0, 4.55, 0.98),
        materials["black"],
        root,
        bevel=0.12,
    )
    _cylinder(
        name + ".steering",
        0.19,
        0.035,
        (0.56, 4.35, 1.28),
        materials["black"],
        root,
        rotation=(math.pi / 2, 0, 0),
        vertices=36,
    )
    # Fourteen visible passenger seats with separate squabs and backs.
    index = 0
    for y in (-3.85, -2.92, -2.02, -0.52, 0.45, 1.39, 2.34):
        for x in (-0.72, 0.72):
            # Keep the front door aisle legible.
            if x < 0 and y > 1.3:
                continue
            _box(
                name + f".seat.{index:02d}.base",
                (0.53, 0.49, 0.16),
                (x, y, 0.82),
                materials["seat"],
                root,
                bevel=0.10,
            )
            _box(
                name + f".seat.{index:02d}.back",
                (0.53, 0.15, 0.72),
                (x, y - 0.22, 1.13),
                materials["seat"],
                root,
                bevel=0.10,
                rotation=(-0.08, 0, 0),
            )
            _tube(
                name + f".seat.{index:02d}.rail",
                (
                    (x - 0.20, y, 0.50),
                    (x - 0.20, y, 0.75),
                    (x + 0.20, y, 0.75),
                    (x + 0.20, y, 0.50),
                ),
                0.014,
                materials["metal"],
                root,
            )
            index += 1
    for x in (-0.91, 0.91):
        _tube(
            name + f".ceiling-rail.{x:+.2f}",
            ((x, -4.15, 2.39), (x, 4.13, 2.39)),
            0.021,
            materials["yellow"],
            root,
        )
    for y in (-3.5, -2.25, -0.9, 0.5, 1.75, 3.0):
        _tube(
            name + f".stanchion.{y:+.2f}",
            ((-0.03, y, 0.50), (-0.03, y, 2.40)),
            0.020,
            materials["yellow"],
            root,
        )
    for y in (-3.6, -2.4, -1.2, 0, 1.2, 2.4, 3.6):
        _box(
            name + f".saloon-light.{y:+.2f}",
            (1.02, 0.42, 0.028),
            (0, y, 2.88),
            materials["white"],
            root,
            bevel=0.045,
        )


def _front_rear(
    name: str, materials: dict[str, bpy.types.Material], root: bpy.types.Object
) -> None:
    # Black glass masks with inset glazing, destination equipment and separated lamps.
    _box(
        name + ".front-mask",
        (2.21, 0.050, 1.57),
        (0, 5.165, 2.18),
        materials["black"],
        root,
        bevel=0.15,
        segments=5,
    )
    _box(
        name + ".windscreen",
        (2.02, 0.036, 1.02),
        (0, 5.197, 2.17),
        materials["glass"],
        root,
        bevel=0.13,
        segments=5,
        rotation=(0.045, 0, 0),
    )
    _box(
        name + ".destination",
        (1.55, 0.030, 0.30),
        (0, 5.222, 2.91),
        materials["display"],
        root,
        bevel=0.045,
    )
    _text(
        name + ".destination-led",
        "07  HARBOR",
        (0, 5.243, 2.90),
        (math.pi / 2, 0, 0),
        0.18,
        materials["led"],
        root,
    )
    _box(
        name + ".front-lower",
        (2.30, 0.16, 0.75),
        (0, 5.12, 0.76),
        materials["navy"],
        root,
        bevel=0.16,
        segments=5,
    )
    _box(
        name + ".front-bumper",
        (2.27, 0.16, 0.19),
        (0, 5.19, 0.31),
        materials["paint"],
        root,
        bevel=0.075,
    )
    _box(
        name + ".front-grille",
        (0.72, 0.035, 0.16),
        (0, 5.274, 0.61),
        materials["black"],
        root,
        bevel=0.045,
    )
    _box(
        name + ".front-plate",
        (0.50, 0.025, 0.12),
        (0, 5.299, 0.40),
        materials["plate"],
        root,
        bevel=0.018,
    )
    for side in (-1, 1):
        _box(
            name + f".headlight.{side:+d}",
            (0.46, 0.040, 0.18),
            (side * 0.75, 5.286, 0.75),
            materials["white"],
            root,
            bevel=0.075,
        )
        _box(
            name + f".front-indicator.{side:+d}",
            (0.17, 0.042, 0.08),
            (side * 0.97, 5.273, 0.97),
            materials["amber"],
            root,
            bevel=0.025,
        )
    # Windscreen wipers follow the glass rake.
    for side in (-1, 1):
        _tube(
            name + f".wiper.{side:+d}",
            ((side * 0.24, 5.232, 1.69), (side * 0.72, 5.245, 2.34)),
            0.012,
            materials["black"],
            root,
        )

    _box(
        name + ".rear-mask",
        (2.21, 0.050, 1.30),
        (0, -5.166, 2.27),
        materials["black"],
        root,
        bevel=0.15,
        segments=5,
    )
    _box(
        name + ".rear-window",
        (1.89, 0.034, 0.72),
        (0, -5.197, 2.42),
        materials["glass"],
        root,
        bevel=0.11,
        segments=5,
    )
    _box(
        name + ".rear-destination",
        (1.42, 0.030, 0.24),
        (0, -5.223, 2.91),
        materials["display"],
        root,
        bevel=0.04,
    )
    _text(
        name + ".rear-destination-led",
        "07 HARBOR",
        (0, -5.243, 2.90),
        (math.pi / 2, 0, math.pi),
        0.14,
        materials["led"],
        root,
    )
    _box(
        name + ".rear-lower",
        (2.30, 0.15, 0.95),
        (0, -5.13, 0.85),
        materials["navy"],
        root,
        bevel=0.15,
        segments=5,
    )
    _box(
        name + ".rear-bumper",
        (2.27, 0.16, 0.21),
        (0, -5.19, 0.32),
        materials["paint"],
        root,
        bevel=0.07,
    )
    _box(
        name + ".rear-plate",
        (0.50, 0.025, 0.12),
        (0, -5.299, 0.54),
        materials["plate"],
        root,
        bevel=0.018,
    )
    _box(
        name + ".rear-grille",
        (1.12, 0.035, 0.42),
        (0, -5.267, 1.46),
        materials["black"],
        root,
        bevel=0.035,
    )
    for index in range(7):
        _box(
            name + f".rear-louver.{index:02d}",
            (0.96, 0.019, 0.025),
            (0, -5.290, 1.30 + index * 0.055),
            materials["metal"],
            root,
            bevel=0.005,
            segments=1,
        )
    for side in (-1, 1):
        for index, (z, material) in enumerate(
            ((1.35, "red"), (1.08, "amber"), (0.81, "red"))
        ):
            _box(
                name + f".rear-lamp.{side:+d}.{index}",
                (0.21, 0.041, 0.19),
                (side * 0.92, -5.282, z),
                materials[material],
                root,
                bevel=0.065,
            )
    _tube(
        name + ".rear-wiper",
        ((0, -5.228, 2.11), (0.59, -5.239, 2.58)),
        0.012,
        materials["black"],
        root,
    )


def _exterior_details(
    name: str, materials: dict[str, bpy.types.Material], root: bpy.types.Object
) -> None:
    _box(
        name + ".lower-skirt",
        (2.46, 9.74, 0.40),
        (0, -0.04, 0.56),
        materials["navy"],
        root,
        bevel=0.12,
        segments=4,
    )
    _box(
        name + ".waist-stripe",
        (2.505, 9.62, 0.17),
        (0, -0.03, 1.42),
        materials["navy"],
        root,
        bevel=0.025,
    )
    for side in (-1, 1):
        _box(
            name + f".rub-rail.{side:+d}",
            (0.065, 9.68, 0.07),
            (side * 1.252, -0.05, 1.16),
            materials["black"],
            root,
            bevel=0.020,
        )
        # Articulated mirror arm and housing.
        _tube(
            name + f".mirror-arm.{side:+d}",
            (
                (side * 1.18, 4.55, 2.31),
                (side * 1.48, 4.70, 2.31),
                (side * 1.54, 4.83, 2.17),
            ),
            0.023,
            materials["black"],
            root,
        )
        _box(
            name + f".mirror.{side:+d}",
            (0.13, 0.25, 0.39),
            (side * 1.54, 4.84, 2.08),
            materials["black"],
            root,
            bevel=0.08,
            segments=4,
        )
        _box(
            name + f".marker-front.{side:+d}",
            (0.040, 0.14, 0.07),
            (side * 1.271, 3.95, 1.15),
            materials["amber"],
            root,
            bevel=0.020,
        )
        _box(
            name + f".marker-rear.{side:+d}",
            (0.040, 0.14, 0.07),
            (side * 1.271, -3.95, 1.15),
            materials["red"],
            root,
            bevel=0.020,
        )
    # Roof HVAC, cooling grilles and antenna are prominent in elevated shots.
    _box(
        name + ".roof-hvac",
        (1.48, 2.25, 0.20),
        (0, -0.62, 3.10),
        materials["black"],
        root,
        bevel=0.13,
        segments=5,
    )
    for index in range(7):
        _box(
            name + f".hvac-slat.{index:02d}",
            (1.17, 0.035, 0.028),
            (0, -1.36 + index * 0.24, 3.205),
            materials["metal"],
            root,
            bevel=0.008,
            segments=1,
        )
    _cylinder(
        name + ".antenna",
        0.018,
        0.30,
        (0.58, -2.0, 3.25),
        materials["black"],
        root,
        vertices=16,
    )


def make_procedural(paint: str = "E8DEC4", name: str = "Drive.bus") -> bpy.types.Object:
    """Build and return a detailed, original 10.5 metre city coach.

    The current scene and collection are preserved.  Callers own placement,
    animation and removal.  Four wheel pivots are direct children of the root.
    """

    root = bpy.data.objects.new(name, None)
    bpy.context.collection.objects.link(root)
    root.empty_display_type = "ARROWS"
    root.empty_display_size = 0.55
    root["vehicle_kind"] = "bus"
    root["vehicle_detail"] = "original-procedural-professional"
    root["asset_license"] = "original-code-generated"
    root["paint_srgb"] = paint.upper()
    root["length_m"] = LENGTH
    root["width_m"] = WIDTH
    root["height_m"] = HEIGHT
    materials = _palette(name, paint)
    _loft_shell(name + ".body-shell", materials["paint"], root)
    _interior(name, materials, root)
    _windows(name, materials, root)
    _doors(name, materials, root)
    _front_rear(name, materials, root)
    _exterior_details(name, materials, root)
    _wheel_arches(name, materials, root)
    for label, x, y in (
        ("front-left", -1.19, 3.18),
        ("front-right", 1.19, 3.18),
        ("rear-left", -1.19, -3.10),
        ("rear-right", 1.19, -3.10),
    ):
        _wheel(name + ".wheel." + label, x, y, materials, root)
    return root


def _set_principled(
    material: bpy.types.Material, color: tuple[float, float, float, float]
) -> None:
    material.diffuse_color = color
    if material.use_nodes:
        shader = material.node_tree.nodes.get("Principled BSDF")
        if shader:
            shader.inputs["Base Color"].default_value = color


def _asset_details(name: str, root: bpy.types.Object) -> None:
    """Add project-specific route and plate details to the licensed bus mesh."""

    materials = _palette(name + ".project", "159A9C")
    # Imported source coordinates before root scaling: front is -Y, up is +Z.
    _box(
        name + ".front-route-board",
        (1.60, 0.035, 0.28),
        (0, -6.075, 2.66),
        materials["display"],
        root,
        bevel=0.035,
    )
    _text(
        name + ".front-route",
        "07  HARBOR",
        (0, -6.097, 2.65),
        (math.pi / 2, 0, 0),
        0.17,
        materials["led"],
        root,
    )
    _box(
        name + ".front-plate",
        (0.52, 0.025, 0.13),
        (0, -6.105, 0.43),
        materials["plate"],
        root,
        bevel=0.018,
    )
    _box(
        name + ".rear-route-board",
        (1.38, 0.035, 0.23),
        (0, 6.025, 2.63),
        materials["display"],
        root,
        bevel=0.030,
    )
    _text(
        name + ".rear-route",
        "07 HARBOR",
        (0, 6.047, 2.62),
        (math.pi / 2, 0, math.pi),
        0.135,
        materials["led"],
        root,
    )
    _box(
        name + ".rear-plate",
        (0.52, 0.025, 0.13),
        (0, 6.105, 0.43),
        materials["plate"],
        root,
        bevel=0.018,
    )


def make(paint: str = "159A9C", name: str = "Drive.bus") -> bpy.types.Object:
    """Import and adapt the CC0 Tevy low-floor city bus.

    The converted local GLB is required so that Blender 4.5 can read the
    source's Meshopt geometry and KTX2 textures.  The bus body is scaled to
    10.50 x 2.50 x 3.15 m while wheel pivots are compensated to remain round.
    Importing this module never resets or otherwise edits the current scene.
    """

    if not _CITY_BUS.is_file():
        raise FileNotFoundError(
            f"converted CC0 city bus is missing: {_CITY_BUS}; see coach.md"
        )
    before_objects = set(bpy.data.objects)
    before_materials = set(bpy.data.materials)
    result = bpy.ops.import_scene.gltf(filepath=str(_CITY_BUS), import_pack_images=True)
    if "FINISHED" not in result:
        raise RuntimeError(f"city bus import failed: {result}")
    created = set(bpy.data.objects) - before_objects
    roots = [obj for obj in created if obj.parent is None]
    if len(roots) != 1:
        raise RuntimeError(f"expected one imported bus root, found {len(roots)}")
    root = roots[0]
    root.name = name
    # Source dimensions exclude mirrors for width and length.  Scaling each
    # package axis avoids a 12 m bus changing the established traffic spacing.
    # The catalog's 2.55 m nominal width excludes protruding body trim.  The
    # imported LOD0 body mesh itself measures 2.767 m, so use measured geometry
    # to keep the traffic collision package at exactly 2.50 m.
    scale_x = WIDTH / 2.767
    scale_y = LENGTH / 12.0
    scale_z = HEIGHT / 3.104
    root.scale = (scale_x, scale_y, scale_z)
    # Blender's glTF import gives Z-up but the source nose is -Y.
    root.rotation_mode = "XYZ"
    root.rotation_euler[2] = math.pi
    root.empty_display_type = "ARROWS"
    root.empty_display_size = 0.55
    root["vehicle_kind"] = "bus"
    root["vehicle_detail"] = "tevy-cc0-lod0-professional"
    root["asset_source"] = "https://tevy.dev/models/city-bus/v1/lod0.glb"
    root["asset_license"] = "CC0-1.0"
    root["asset_source_sha256"] = (
        "179db489f1b35c6413f08a676385f86d37478ae4089f204ece1c3fbfd009841c"
    )
    root["paint_srgb"] = paint.upper()
    root["length_m"] = LENGTH
    root["width_m"] = WIDTH
    root["height_m"] = HEIGHT

    created_materials = set(bpy.data.materials) - before_materials
    teal = _rgb(paint)
    cream = _rgb("E8DEC4")
    for material in created_materials:
        if material.name.startswith("paint_body"):
            _set_principled(material, teal)
            material["vehicle_role"] = "paint"
        elif material.name.startswith(("roof_paint", "ceiling")):
            _set_principled(material, cream)
            material["vehicle_role"] = "paint_light"
        elif material.name.startswith("glass"):
            material["vehicle_role"] = "glass"
        elif material.name.startswith("tire"):
            material["vehicle_role"] = "rubber"
        elif material.name.startswith(("light_rear", "lamp_red")):
            material["vehicle_role"] = "taillight"
        elif material.name.startswith("light_front"):
            material["vehicle_role"] = "headlight"

    wheel_names = {
        "wheel_FL": "front-left",
        "wheel_FR": "front-right",
        "wheel_RL": "rear-left",
        "wheel_RR": "rear-right",
    }
    wheels: list[bpy.types.Object] = []
    for source_name, label in wheel_names.items():
        candidates = [
            obj
            for obj in created
            if obj.name == source_name or obj.name.startswith(source_name + ".")
        ]
        if len(candidates) != 1:
            raise RuntimeError(f"missing independent source wheel: {source_name}")
        wheel = candidates[0]
        wheel.name = name + ".wheel." + label
        wheel["vehicle_wheel"] = True
        wheel["wheel_radius"] = WHEEL_RADIUS
        wheel["radius"] = WHEEL_RADIUS
        wheel["axle_axis"] = "local-X"
        # The source wheel radius is 0.48 m.  Cancel the non-uniform body scale
        # in the rolling plane and normalize to the established 0.49 m radius.
        wheel.scale.y = WHEEL_RADIUS / (0.48 * scale_y)
        wheel.scale.z = WHEEL_RADIUS / (0.48 * scale_z)
        wheels.append(wheel)
    _asset_details(name, root)
    root["wheel_pivots"] = len(wheels)
    return root
