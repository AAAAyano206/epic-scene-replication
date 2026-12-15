"""Cinematic architectural layer for the harbour cascade street.

The source set supplies the massing and traffic corridor.  This module adds the
small shadow lines and distinct roof silhouettes that must survive a moving
camera.  Every solid remains outside ``abs(x) == 10.85`` and the two cross
streets remain open below 4.8 metres.
"""

from __future__ import annotations

import math
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "skills/harbor-city"))
from street import Batch


COLLECTION = "Cascade / cinematic avenue"
PREFIX = "Cascade / avenue / "
SEED = 1261209
CORRIDOR = 10.85
FACADE = 14.62


def _linear(value: str):
    result = []
    for index in (0, 2, 4):
        item = int(value[index : index + 2], 16) / 255
        result.append(
            item / 12.92 if item <= 0.04045 else ((item + 0.055) / 1.055) ** 2.4
        )
    return (*result, 1.0)


def _material(name, color, roughness, metallic=0.0, emission=0.0):
    material = bpy.data.materials.get(PREFIX + name) or bpy.data.materials.new(
        PREFIX + name
    )
    material.use_nodes = True
    material.diffuse_color = _linear(color)
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = _linear(color)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Coat Weight"].default_value = 0.18 if metallic < 0.2 else 0.42
    shader.inputs["Coat Roughness"].default_value = min(roughness, 0.2)
    if emission:
        shader.inputs["Emission Color"].default_value = _linear(color)
        shader.inputs["Emission Strength"].default_value = emission
    return material


def _materials():
    return {
        key: _material(key, color, roughness, metallic, emission)
        for key, color, roughness, metallic, emission in [
            ("sandstone", "8A7560", 0.74, 0.0, 0.0),
            ("limestone", "B8A78F", 0.68, 0.0, 0.0),
            ("charcoal-stone", "343638", 0.72, 0.0, 0.0),
            ("brick", "5C3029", 0.72, 0.0, 0.0),
            ("terracotta", "7A3E2A", 0.76, 0.0, 0.0),
            ("slate", "182127", 0.69, 0.08, 0.0),
            ("lead", "34454B", 0.46, 0.72, 0.0),
            ("iron", "11181C", 0.33, 0.78, 0.0),
            ("brass", "80612B", 0.28, 0.74, 0.0),
            ("paint-red", "42150F", 0.42, 0.05, 0.0),
            ("paint-green", "102C27", 0.44, 0.05, 0.0),
            ("paint-blue", "102A3B", 0.38, 0.05, 0.0),
            ("glass-cold", "172A31", 0.10, 0.12, 0.0),
            ("glass-warm", "C6672A", 0.15, 0.08, 1.25),
            ("lamp", "FFC27A", 0.19, 0.04, 7.5),
            ("clock-face", "D6CDB6", 0.57, 0.0, 0.0),
            ("clock-hand", "171817", 0.31, 0.63, 0.0),
            ("canvas", "766A54", 0.86, 0.0, 0.0),
            ("foliage", "203526", 0.78, 0.0, 0.0),
        ]
    }


def _box(batch, side, y, z, depth, width, height, material, surface=FACADE):
    batch.box((side * (surface + depth * 0.5), y, z), (depth, width, height), material)


def _arch(batch, side, y, z, width, height, depth, material, segments=12):
    """Built architrave with vertical jambs and a true segmented semicircle."""
    spring = z + height * 0.19
    radius = width * 0.5
    _box(
        batch, side, y - radius, z - height * 0.22, depth, 0.13, height * 0.82, material
    )
    _box(
        batch, side, y + radius, z - height * 0.22, depth, 0.13, height * 0.82, material
    )
    for index in range(segments):
        a = math.pi * index / segments
        b = math.pi * (index + 1) / segments
        p = (
            side * (FACADE + depth * 0.56),
            y + radius * math.cos(a),
            spring + radius * math.sin(a),
        )
        q = (
            side * (FACADE + depth * 0.56),
            y + radius * math.cos(b),
            spring + radius * math.sin(b),
        )
        batch.tube(p, q, 0.075, material, 8)
    _box(
        batch,
        side,
        y,
        spring - radius * 0.16,
        depth * 0.74,
        width - 0.22,
        0.08,
        material,
    )


def _window(batch, side, y, z, width, height, materials, style, warm):
    glass = materials["glass-warm" if warm else "glass-cold"]
    stone = materials["limestone" if style % 3 else "sandstone"]
    _box(batch, side, y, z, 0.055, width, height, glass, FACADE + 0.018)
    _box(batch, side, y, z, 0.083, 0.055, height, materials["iron"], FACADE + 0.053)
    _box(batch, side, y, z, 0.083, width, 0.055, materials["iron"], FACADE + 0.053)
    if style % 4 == 0:
        _arch(batch, side, y, z, width + 0.30, height + 0.34, 0.14, stone, 14)
    else:
        for offset in (-1, 1):
            _box(
                batch,
                side,
                y + offset * (width * 0.5 + 0.09),
                z,
                0.16,
                0.11,
                height + 0.32,
                stone,
            )
        _box(batch, side, y, z + height * 0.5 + 0.16, 0.18, width + 0.48, 0.16, stone)
        _box(batch, side, y, z - height * 0.5 - 0.12, 0.21, width + 0.58, 0.17, stone)
    if style % 5 == 0:
        # Wrought-iron Juliet railing reads in low-angle tracking shots.
        for offset in range(-4, 5):
            yy = y + offset * width / 9
            batch.tube(
                (side * (FACADE + 0.29), yy, z - 0.48),
                (side * (FACADE + 0.29), yy, z + 0.17),
                0.018,
                materials["iron"],
                7,
            )
        batch.tube(
            (side * (FACADE + 0.29), y - width * 0.55, z + 0.17),
            (side * (FACADE + 0.29), y + width * 0.55, z + 0.17),
            0.024,
            materials["iron"],
            8,
        )


def _facades(batch, materials):
    ranges = [(-112.0, -47.0), (-25.0, 43.0), (61.5, 114.0)]
    windows = arches = balconies = 0
    for side in (-1, 1):
        for group, (start, end) in enumerate(ranges):
            count = round((end - start) / 4.25)
            span = (end - start) / count
            for bay in range(count):
                y = start + span * (bay + 0.5)
                style = bay + group * 7 + (3 if side > 0 else 0)
                for floor, z in enumerate((6.25, 9.35, 12.45, 15.55)):
                    # Missing windows and different lit floors break the repetitive grid.
                    if (style * 7 + floor * 5) % 17 == 0:
                        continue
                    width = min(1.44, span * (0.33 if style % 3 else 0.39))
                    height = 2.00 if floor < 2 else 1.84
                    _window(
                        batch,
                        side,
                        y + (0.09 if floor % 2 else -0.04),
                        z,
                        width,
                        height,
                        materials,
                        style + floor,
                        (style + floor * 3) % 7 in (0, 1),
                    )
                    windows += 1
                    arches += int((style + floor) % 4 == 0)
                    balconies += int((style + floor) % 5 == 0)
                if bay and bay % 3 == 0:
                    _box(
                        batch,
                        side,
                        start + span * bay,
                        10.6,
                        0.18,
                        0.12,
                        15.9,
                        materials["sandstone"],
                    )
            # String courses and a deeply shadowed cornice create scale across the block.
            for z, depth, height in (
                (4.30, 0.20, 0.18),
                (7.83, 0.18, 0.13),
                (10.95, 0.18, 0.13),
                (14.03, 0.17, 0.11),
                (17.35, 0.31, 0.25),
            ):
                _box(
                    batch,
                    side,
                    (start + end) * 0.5,
                    z,
                    depth,
                    end - start,
                    height,
                    materials["limestone"],
                )
            for index in range(count * 2):
                y = start + (index + 0.5) * (end - start) / (count * 2)
                _box(batch, side, y, 17.68, 0.27, 0.34, 0.62, materials["sandstone"])
    return windows, arches, balconies


def _storefronts(batch, materials):
    """Give the camera-height facade a varied, built shopfront rhythm."""
    ranges = [(-111.0, -48.0), (-24.5, 42.5), (62.0, 113.0)]
    shops = awnings = practicals = 0
    for side in (-1, 1):
        for group, (start, end) in enumerate(ranges):
            count = max(1, round((end - start) / 8.2))
            span = (end - start) / count
            for bay in range(count):
                y = start + span * (bay + 0.5)
                style = bay + 5 * group + (2 if side > 0 else 0)
                width = span - 0.62
                frame = materials["limestone" if style % 3 else "sandstone"]
                paint = materials[["paint-green", "paint-blue", "paint-red"][style % 3]]
                # Deep jambs, a stone stall riser and a fascia make this read as
                # constructed architecture instead of a texture on a blank box.
                for yy in (-width * 0.5, width * 0.5):
                    _box(batch, side, y + yy, 2.22, 0.22, 0.22, 4.08, frame)
                _box(batch, side, y, 4.14, 0.24, width + 0.36, 0.29, frame)
                _box(
                    batch, side, y, 0.72, 0.17, width, 0.53, materials["charcoal-stone"]
                )
                panel_width = (width - 0.48) / 3
                for panel in (-1, 0, 1):
                    yy = y + panel * (panel_width + 0.11)
                    glass = materials[
                        "glass-warm" if (style + panel) % 4 else "glass-cold"
                    ]
                    _box(
                        batch,
                        side,
                        yy,
                        2.26,
                        0.075,
                        panel_width,
                        2.73,
                        glass,
                        FACADE + 0.045,
                    )
                    _box(
                        batch,
                        side,
                        yy,
                        2.27,
                        0.095,
                        0.055,
                        2.80,
                        materials["brass"],
                        FACADE + 0.07,
                    )
                    _box(
                        batch,
                        side,
                        yy,
                        2.73,
                        0.095,
                        panel_width,
                        0.05,
                        materials["brass"],
                        FACADE + 0.07,
                    )
                # The central leaf and handle remain distinguishable in a low tracking shot.
                _box(
                    batch,
                    side,
                    y,
                    2.03,
                    0.105,
                    panel_width * 0.77,
                    3.17,
                    paint,
                    FACADE + 0.09,
                )
                _box(
                    batch,
                    side,
                    y - 0.19,
                    2.08,
                    0.13,
                    0.055,
                    0.36,
                    materials["brass"],
                    FACADE + 0.135,
                )
                # A coloured fascia breaks up long repeated elevations.
                _box(batch, side, y, 3.82, 0.15, width - 0.28, 0.47, paint)
                shops += 1
                if style % 3 != 1:
                    # Thin cantilever with two real struts, turned away from traffic.
                    batch.box(
                        (side * 14.18, y, 3.47),
                        (0.78, width - 0.42, 0.12),
                        materials["canvas"],
                    )
                    for yy in (-width * 0.38, width * 0.38):
                        batch.tube(
                            (side * 14.58, y + yy, 3.42),
                            (side * 13.84, y + yy, 3.12),
                            0.027,
                            materials["iron"],
                            7,
                        )
                    awnings += 1
                if style % 2 == 0:
                    # Emissive wall practicals, deliberately without point lights.
                    for yy in (-width * 0.44, width * 0.44):
                        batch.tube(
                            (side * 14.53, y + yy, 3.96),
                            (side * 14.31, y + yy, 4.08),
                            0.028,
                            materials["iron"],
                            7,
                        )
                        batch.orb(
                            (side * 14.24, y + yy, 4.12),
                            (0.095, 0.095, 0.12),
                            materials["lamp"],
                            10,
                            5,
                        )
                        practicals += 1
    return shops, awnings, practicals


def _roof_prism(batch, side, y0, y1, materials, profile, ridge):
    """Quads instead of a raised box, with real hips and visible eaves."""
    outer = side * 14.42
    inner = side * 21.40
    points = []
    for y in (y0, y1):
        points.extend([(outer, y, 17.62), (side * 18.1, y, profile), (inner, y, 18.18)])
    base = len(batch.v)
    batch.v.extend(points)
    for face in ((0, 3, 4, 1), (1, 4, 5, 2), (0, 1, 2), (3, 5, 4)):
        batch.face(tuple(base + i for i in face), materials["slate"])
    # Standing seams and edge flashing catch moving highlights.
    for index in range(round((y1 - y0) / 1.1) + 1):
        y = y0 + (y1 - y0) * index / max(1, round((y1 - y0) / 1.1))
        batch.tube(
            (outer, y, 17.66),
            (side * 18.1, y, profile + 0.035),
            0.025,
            materials["lead"],
            7,
        )
        batch.tube(
            (side * 18.1, y, profile + 0.035),
            (inner, y, 18.22),
            0.025,
            materials["lead"],
            7,
        )
    batch.tube(
        (side * 18.1, y0 - 0.06, profile + 0.06),
        (side * 18.1, y1 + 0.06, profile + 0.06),
        0.075,
        materials["lead"],
        9,
    )
    batch.tube(
        (outer - side * 0.07, y0, 17.68),
        (outer - side * 0.07, y1, 17.68),
        0.062,
        materials["lead"],
        8,
    )
    return ridge + 1


def _gable(batch, side, y, materials, large=False):
    width = 4.25 if large else 2.75
    height = 3.55 if large else 2.55
    x0 = side * 14.30
    x1 = side * 18.55
    z0 = 17.58
    base = len(batch.v)
    batch.v.extend(
        [
            (x0, y - width / 2, z0),
            (x0, y + width / 2, z0),
            (x0, y, z0 + height),
            (x1, y - width / 2, z0),
            (x1, y + width / 2, z0),
            (x1, y, z0 + height - 0.65),
        ]
    )
    for face in ((0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)):
        batch.face(
            tuple(base + i for i in face),
            materials["slate"] if len(face) == 4 else materials["sandstone"],
        )
    batch.tube(
        (x0 + side * 0.08, y - width / 2, z0 + 0.04),
        (x0 + side * 0.08, y, z0 + height + 0.04),
        0.07,
        materials["limestone"],
        8,
    )
    batch.tube(
        (x0 + side * 0.08, y, z0 + height + 0.04),
        (x0 + side * 0.08, y + width / 2, z0 + 0.04),
        0.07,
        materials["limestone"],
        8,
    )
    _window(
        batch,
        side,
        y,
        z0 + height * 0.43,
        0.83 if large else 0.65,
        1.12 if large else 0.86,
        materials,
        0,
        True,
    )


def _roofs(batch, materials):
    ranges = [(-111.5, -47.5, 22.1), (-24.5, 42.5, 21.2), (62.0, 113.5, 22.65)]
    ridges = gables = chimneys = dormers = 0
    for side in (-1, 1):
        for group, (y0, y1, peak) in enumerate(ranges):
            ridges = _roof_prism(
                batch, side, y0, y1, materials, peak + (0.35 if side > 0 else 0), ridges
            )
            for y in range(math.ceil(y0 + 7), math.floor(y1 - 4), 13):
                _gable(
                    batch,
                    side,
                    y + (2 if group % 2 else 0),
                    materials,
                    (y + group) % 3 == 0,
                )
                gables += 1
            for y in range(math.ceil(y0 + 4), math.floor(y1 - 2), 9):
                x = side * (19.3 if (y // 9) % 2 else 16.8)
                batch.box((x, y, peak + 0.55), (0.88, 0.75, 3.15), materials["brick"])
                batch.box(
                    (x, y, peak + 2.18), (1.12, 0.99, 0.17), materials["limestone"]
                )
                for offset in (-0.24, 0.24):
                    batch.tube(
                        (x + offset, y, peak + 2.25),
                        (x + offset, y, peak + 3.25),
                        0.13,
                        materials["terracotta"],
                        9,
                    )
                chimneys += 1
            # Small rooflights fill the long spans between distinctive gables.
            for y in range(math.ceil(y0 + 3), math.floor(y1), 6):
                x = side * 16.02
                batch.box(
                    (x, y, 19.0), (0.10, 1.35, 1.18), materials["glass-cold"], 0.0
                )
                batch.box(
                    (x - side * 0.04, y, 19.0), (0.20, 1.52, 0.09), materials["lead"]
                )
                dormers += 1
    return ridges, gables, chimneys, dormers


def _clock_tower(batch, materials):
    x = -18.2
    y = 67.6
    # Corner landmark has a stepped stone base, four clock faces and an open lantern.
    batch.box((x, y, 20.9), (6.4, 6.1, 6.4), materials["charcoal-stone"])
    batch.box((x, y, 24.22), (6.84, 6.55, 0.34), materials["limestone"])
    batch.box((x, y, 25.22), (5.48, 5.24, 1.82), materials["sandstone"])
    batch.box((x, y, 26.23), (5.91, 5.68, 0.26), materials["limestone"])
    # Main street-facing clock is built as a shallow circular relief in the YZ plane.
    # The clock relief overlaps the tower's road-facing plane by 11 cm.
    face_x = -14.89
    batch.orb((face_x, y, 22.20), (0.11, 1.74, 1.74), materials["clock-face"], 36, 14)
    for index in range(12):
        angle = 2 * math.pi * index / 12
        yy = y + math.sin(angle) * 1.45
        zz = 22.20 + math.cos(angle) * 1.45
        length = 0.26 if index % 3 else 0.40
        batch.box(
            (face_x + 0.13, yy, zz),
            (
                0.12,
                0.11 + length * abs(math.cos(angle)),
                0.11 + length * abs(math.sin(angle)),
            ),
            materials["clock-hand"],
            -angle,
        )
    batch.tube(
        (face_x + 0.20, y, 22.20),
        (face_x + 0.21, y + 0.58, 22.88),
        0.065,
        materials["clock-hand"],
        9,
    )
    batch.tube(
        (face_x + 0.22, y, 22.20),
        (face_x + 0.23, y - 0.92, 22.39),
        0.045,
        materials["clock-hand"],
        8,
    )
    # Lantern and lead cupola.
    for dx in (-1.65, 1.65):
        for dy in (-1.52, 1.52):
            batch.tube(
                (x + dx, y + dy, 26.3),
                (x + dx * 0.72, y + dy * 0.72, 29.1),
                0.12,
                materials["iron"],
                10,
            )
    batch.box((x, y, 28.0), (3.92, 3.65, 0.18), materials["lead"])
    # Octagonal dome expressed as tapered rings, avoiding the toy-like single pyramid.
    for index in range(8):
        z0 = 28.05 + index * 0.37
        z1 = z0 + 0.39
        r0 = 2.18 * (1 - index / 10.2)
        r1 = 2.18 * (1 - (index + 1) / 10.2)
        for segment in range(8):
            a = 2 * math.pi * segment / 8
            b = 2 * math.pi * (segment + 1) / 8
            base = len(batch.v)
            batch.v.extend(
                [
                    (x + r0 * math.cos(a), y + r0 * math.sin(a), z0),
                    (x + r0 * math.cos(b), y + r0 * math.sin(b), z0),
                    (x + r1 * math.cos(b), y + r1 * math.sin(b), z1),
                    (x + r1 * math.cos(a), y + r1 * math.sin(a), z1),
                ]
            )
            batch.face(tuple(range(base, base + 4)), materials["lead"])
    batch.tube((x, y, 31.0), (x, y, 33.2), 0.13, materials["brass"], 10, 0.045)
    batch.orb((x, y, 33.35), (0.27, 0.27, 0.27), materials["brass"], 14, 8)
    return 1


def _street_furniture(batch, materials):
    lamps = benches = kiosks = bollards = planters = 0
    # Collision zone stays untouched. These objects sit on the pavement behind the kerb.
    for side in (-1, 1):
        for y in (-91, -68, -17, 3, 73, 96):
            x = side * 11.28
            batch.tube((x, y, 0.12), (x, y, 3.62), 0.065, materials["iron"], 12, 0.046)
            # Arms turn toward the facade: no lens-sized practical hangs over traffic.
            batch.tube(
                (x, y, 3.32), (x + side * 0.62, y, 3.64), 0.047, materials["iron"], 10
            )
            batch.orb(
                (x + side * 0.73, y, 3.67), (0.24, 0.24, 0.19), materials["lamp"], 14, 7
            )
            lamps += 1
        for y in (-82, -12, 83):
            x = side * 11.72
            batch.box((x, y, 0.57), (0.14, 2.18, 0.13), materials["canvas"])
            for yy in (-0.88, 0.88):
                batch.tube(
                    (x, y + yy, 0.12), (x, y + yy, 0.57), 0.045, materials["iron"], 8
                )
            benches += 1
        for y in (-22.8, 42.5, 64.2):
            x = side * 11.90
            batch.box((x, y, 0.58), (0.76, 0.96, 1.02), materials["terracotta"])
            for index in range(9):
                angle = 2 * math.pi * index / 9
                batch.orb(
                    (x + 0.30 * math.cos(angle), y + 0.37 * math.sin(angle), 1.23),
                    (0.22, 0.24, 0.31),
                    materials["foliage"],
                    8,
                    5,
                )
            planters += 1
        for y in (-104, -55, 31, 108):
            x = side * 11.26
            batch.tube((x, y, 0.11), (x, y, 0.91), 0.072, materials["iron"], 10, 0.052)
            batch.orb((x, y, 0.94), (0.09, 0.09, 0.08), materials["brass"], 10, 5)
            bollards += 1
    # Two distinctive glazed kiosks are useful scale anchors in the overhead shot.
    for side, y, color in [(-1, 99.5, "paint-blue"), (1, -75.5, "paint-red")]:
        x = side * 12.15
        batch.box((x, y, 1.42), (1.32, 1.46, 2.72), materials[color])
        for yy in (-0.49, 0, 0.49):
            batch.box(
                (x - side * 0.69, y + yy, 1.62),
                (0.055, 0.39, 1.46),
                materials["glass-cold"],
            )
        batch.box((x, y, 2.91), (1.54, 1.69, 0.21), materials["lead"])
        kiosks += 1
    return lamps, benches, kiosks, bollards, planters


def _sign(collection, side, y, z, label, material, size=0.42):
    curve = bpy.data.curves.new(PREFIX + "sign / " + label, "FONT")
    curve.body = label
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = size
    curve.extrude = 0.014
    curve.bevel_depth = 0.004
    curve.bevel_resolution = 1
    curve.materials.append(material)
    obj = bpy.data.objects.new(PREFIX + "sign / " + label, curve)
    collection.objects.link(obj)
    obj.location = (side * (FACADE + 0.34), y, z)
    obj.rotation_euler = (math.pi / 2, 0, math.pi / 2 if side < 0 else -math.pi / 2)
    return obj


def apply(scene):
    """Add a deterministic, idempotent high-detail architectural layer."""
    existing = bpy.data.collections.get(COLLECTION)
    if existing:
        return dict(existing=True, **{key: existing[key] for key in existing.keys()})
    collection = bpy.data.collections.new(COLLECTION)
    scene.collection.children.link(collection)
    materials = _materials()
    batch = Batch()
    windows, arches, balconies = _facades(batch, materials)
    shops, awnings, practicals = _storefronts(batch, materials)
    ridges, gables, chimneys, dormers = _roofs(batch, materials)
    landmarks = _clock_tower(batch, materials)
    lamps, benches, kiosks, bollards, planters = _street_furniture(batch, materials)
    # A global bevel would multiply this detail-heavy mesh past the 300k budget.
    # Profiles and highlight edges are authored explicitly instead.
    geometry = batch.finish(PREFIX + "batched architecture", bevel=0.0)
    # Batch.finish links to the active collection. Re-home it without touching anything else.
    for owner in list(geometry.users_collection):
        owner.objects.unlink(geometry)
    collection.objects.link(geometry)
    signs = [
        _sign(collection, -1, -13.2, 3.35, "PIER 7 HOTEL", materials["brass"], 0.44),
        _sign(collection, 1, 8.6, 3.32, "THE ARCADE", materials["lamp"], 0.39),
        _sign(collection, -1, 76.2, 3.36, "MARINER HOUSE", materials["lamp"], 0.37),
        _sign(collection, 1, 91.0, 3.35, "NORTH QUAY", materials["brass"], 0.42),
    ]
    geometry.data.calc_loop_triangles()
    minimum_x = min(
        abs((geometry.matrix_world @ v.co).x)
        for v in geometry.data.vertices
        if v.co.z < 4.8
    )
    batched_triangles = len(geometry.data.loop_triangles)
    depsgraph = bpy.context.evaluated_depsgraph_get()
    triangles = 0
    for item in collection.objects:
        evaluated = item.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        if mesh:
            mesh.calc_loop_triangles()
            triangles += len(mesh.loop_triangles)
            evaluated.to_mesh_clear()
    report = dict(
        version=1,
        seed=SEED,
        collection=COLLECTION,
        triangles=triangles,
        batched_triangles=batched_triangles,
        materials=len(materials),
        windows=windows,
        arches=arches,
        juliet_balconies=balconies,
        storefronts=shops,
        awnings=awnings,
        storefront_practicals=practicals,
        roof_ridges=ridges,
        gables=gables,
        chimneys=chimneys,
        rooflights=dormers,
        clock_towers=landmarks,
        street_lamps=lamps,
        benches=benches,
        kiosks=kiosks,
        bollards=bollards,
        planters=planters,
        signs=len(signs),
        minimum_low_detail_abs_x=round(minimum_x, 3),
        vehicle_corridor_half_width=CORRIDOR,
        external_files=[],
        limitations=[
            "Authored geometry is based on the established fictional harbour massing, not a survey.",
            "Shop windows remain shallow architectural layers rather than complete interiors.",
            "No added furniture participates in collision physics.",
        ],
    )
    assert triangles < 300_000, triangles
    assert len(materials) <= 32
    assert minimum_x > CORRIDOR + 0.25, minimum_x
    for key, value in report.items():
        if isinstance(value, (str, int, float, bool)):
            collection[key] = value
    return report


if __name__ == "__main__":
    import json

    source = (
        Path(__file__).resolve().parents[2]
        / "research/2026-12-14-harbor-aftershock/outputs/corner.blend"
    )
    bpy.ops.wm.open_mainfile(filepath=str(source))
    print(json.dumps(apply(bpy.context.scene), indent=2))
