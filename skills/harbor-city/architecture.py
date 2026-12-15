"""Procedural old-harbour architecture for Blender.

The module only adds architecture to the current scene.  It does not reset the
scene, create roads, vehicles, cameras, or lights.  All dimensions are metres,
Z is up, and the principal street follows +Y.  The detailed façades sit at
X=-15 and X=+15 and face the street.

Public entry point::

    result = build(seed=137, variant="harbor")

``result`` contains the new collection, material and object lists, and geometry
statistics.  ``variant="market"`` uses lower, brighter blocks and more awnings
while preserving the same road and cross-street clearances.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from random import Random

import bpy
from mathutils import Matrix

FRONT_X = 15.0
CURB_Z = 0.15
CROSS_STREETS = ((-45.0, -27.0), (43.0, 61.0))


@dataclass(slots=True)
class _Building:
    side: int
    y0: float
    y1: float
    depth: float
    height: float
    floors: int
    style: int
    wall: bpy.types.Material
    trim: bpy.types.Material


class _MeshBatch:
    """Accumulate static primitives into one mesh per material."""

    def __init__(self, name: str, material: bpy.types.Material):
        self.name = name
        self.material = material
        self.vertices: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, ...]] = []

    def poly(self, points):
        start = len(self.vertices)
        self.vertices.extend(tuple(map(float, point)) for point in points)
        self.faces.append(tuple(range(start, len(self.vertices))))

    def box(self, center, size):
        cx, cy, cz = center
        sx, sy, sz = (value * 0.5 for value in size)
        start = len(self.vertices)
        self.vertices.extend(
            (cx + x * sx, cy + y * sy, cz + z * sz)
            for x, y, z in (
                (-1, -1, -1),
                (1, -1, -1),
                (1, 1, -1),
                (-1, 1, -1),
                (-1, -1, 1),
                (1, -1, 1),
                (1, 1, 1),
                (-1, 1, 1),
            )
        )
        self.faces.extend(
            tuple(start + index for index in face)
            for face in (
                (0, 3, 2, 1),
                (4, 5, 6, 7),
                (0, 1, 5, 4),
                (1, 2, 6, 5),
                (2, 3, 7, 6),
                (3, 0, 4, 7),
            )
        )

    def cylinder(self, center, radius, height, sides=10):
        cx, cy, cz = center
        start = len(self.vertices)
        for z in (-height * 0.5, height * 0.5):
            self.vertices.extend(
                (
                    cx + math.cos(i * math.tau / sides) * radius,
                    cy + math.sin(i * math.tau / sides) * radius,
                    cz + z,
                )
                for i in range(sides)
            )
        self.faces.append(tuple(start + i for i in reversed(range(sides))))
        self.faces.append(tuple(start + sides + i for i in range(sides)))
        for i in range(sides):
            j = (i + 1) % sides
            self.faces.append(
                (start + i, start + j, start + sides + j, start + sides + i)
            )

    def roof_prism(self, side, y0, y1, facade_x, depth, z0, rise, mansard=False):
        if mansard:
            profile = [
                (0.0, z0),
                (depth, z0),
                (depth - 0.7, z0 + rise * 0.72),
                (depth * 0.60, z0 + rise),
                (depth * 0.40, z0 + rise),
                (0.7, z0 + rise * 0.72),
            ]
        else:
            profile = [(0.0, z0), (depth, z0), (depth * 0.5, z0 + rise)]
        points = [(facade_x + side * d, y, z) for y in (y0, y1) for d, z in profile]
        start = len(self.vertices)
        self.vertices.extend(points)
        count = len(profile)
        self.faces.append(tuple(start + i for i in reversed(range(count))))
        self.faces.append(tuple(start + count + i for i in range(count)))
        for i in range(count):
            j = (i + 1) % count
            self.faces.append(
                (start + i, start + j, start + count + j, start + count + i)
            )

    def object(self, collection):
        if not self.vertices:
            return None
        mesh = bpy.data.meshes.new(self.name)
        mesh.from_pydata(self.vertices, [], self.faces)
        mesh.materials.append(self.material)
        mesh.update()
        obj = bpy.data.objects.new(self.name, mesh)
        collection.objects.link(obj)
        return obj


def _srgb(value: str):
    channels = [int(value[index : index + 2], 16) / 255.0 for index in (0, 2, 4)]

    def linear(channel):
        return (
            channel / 12.92
            if channel <= 0.04045
            else ((channel + 0.055) / 1.055) ** 2.4
        )

    return tuple(linear(channel) for channel in channels) + (1.0,)


def _material(
    name,
    color,
    *,
    roughness=0.55,
    metallic=0.0,
    emission=None,
    strength=0.0,
    transmission=0.0,
):
    material = bpy.data.materials.new(name)
    material.diffuse_color = _srgb(color)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = _srgb(color)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Transmission Weight"].default_value = transmission
    if emission:
        shader.inputs["Emission Color"].default_value = _srgb(emission)
        shader.inputs["Emission Strength"].default_value = strength
    return material


def _masonry(name, dark, light, *, scale=5.5, roughness=0.77):
    material = _material(name, dark, roughness=roughness)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = nodes.get("Principled BSDF")
    tex = nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = scale
    tex.inputs["Detail"].default_value = 5.0
    tex.inputs["Roughness"].default_value = 0.72
    tex.inputs["Distortion"].default_value = 0.18
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = _srgb(dark)
    ramp.color_ramp.elements[1].position = 0.76
    ramp.color_ramp.elements[1].color = _srgb(light)
    bump = nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.20
    bump.inputs["Distance"].default_value = 0.09
    geometry = nodes.new("ShaderNodeNewGeometry")
    links.new(geometry.outputs["Position"], tex.inputs["Vector"])
    links.new(tex.outputs["Fac"], ramp.inputs["Fac"])
    links.new(tex.outputs["Fac"], bump.inputs["Height"])
    links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return material


def _materials(prefix, variant):
    if variant == "market":
        walls = [
            _masonry(prefix + ".wall-ochre", "7f553b", "c69b6a", scale=7.2),
            _masonry(prefix + ".wall-cream", "988b76", "ded2b8", scale=6.2),
            _masonry(prefix + ".wall-rose", "7b4c48", "bd8071", scale=8.5),
            _masonry(prefix + ".wall-sage", "637265", "9cac91", scale=5.8),
        ]
    else:
        walls = [
            _masonry(prefix + ".wall-sandstone", "755b49", "ad8b6a", scale=6.8),
            _masonry(prefix + ".wall-honey", "806047", "c0996a", scale=8.2),
            _masonry(prefix + ".wall-smoke", "595653", "908981", scale=5.6),
            _masonry(prefix + ".wall-brick", "633f36", "a26d55", scale=11.0),
        ]
    trims = [
        _material(prefix + ".trim-limestone", "b6a995", roughness=0.72),
        _material(prefix + ".trim-sand", "927b64", roughness=0.76),
        _material(prefix + ".trim-charcoal", "262827", roughness=0.68),
    ]
    materials = {
        "walls": walls,
        "trims": trims,
        "slate": _masonry(
            prefix + ".roof-slate", "22272a", "465158", scale=16, roughness=0.68
        ),
        "roof-rib": _material(
            prefix + ".roof-rib", "58646a", roughness=0.63, metallic=0.08
        ),
        "copper": _material(
            prefix + ".aged-copper", "315b50", roughness=0.48, metallic=0.67
        ),
        "glass": _material(
            prefix + ".window-glass",
            "12232a",
            roughness=0.12,
            metallic=0.03,
            transmission=0.16,
        ),
        "warm": _material(
            prefix + ".window-warm",
            "8f4f24",
            roughness=0.34,
            emission="f08b3e",
            strength=0.72,
        ),
        "wood": _masonry(
            prefix + ".shop-wood", "241912", "56301e", scale=4.0, roughness=0.51
        ),
        "black": _material(prefix + ".iron", "111415", roughness=0.35, metallic=0.72),
        "brass": _material(
            prefix + ".brass",
            "9a6624",
            roughness=0.29,
            metallic=0.78,
            emission="d28b32",
            strength=0.25,
        ),
        "awning-red": _material(prefix + ".awning-red", "6f1f1d", roughness=0.72),
        "awning-green": _material(prefix + ".awning-green", "173f36", roughness=0.72),
        "awning-cream": _material(prefix + ".awning-cream", "c8b98d", roughness=0.76),
        "grime": _material(prefix + ".rain-grime", "242422", roughness=0.86),
    }
    glass = materials["glass"]
    glass.diffuse_color = (*glass.diffuse_color[:3], 0.34)
    glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.34
    glass.surface_render_method = "DITHERED"
    return materials


def _batched(prefix, materials):
    entries = []
    for index, material in enumerate(materials["walls"]):
        entries.append(("wall-%02d" % index, material))
    for index, material in enumerate(materials["trims"]):
        entries.append(("trim-%02d" % index, material))
    entries.extend(
        (key, value)
        for key, value in materials.items()
        if key not in {"walls", "trims"}
    )
    return {key: _MeshBatch(prefix + "." + key, material) for key, material in entries}


def _front_blocks(rng, variant, materials):
    spans = ((-130.0, -45.0), (-27.0, 43.0), (61.0, 160.0))
    buildings = []
    for side in (-1, 1):
        for block_index, (start, stop) in enumerate(spans):
            cursor = start
            while cursor < stop - 7.0:
                max_width = min(18.0, stop - cursor)
                width = rng.uniform(10.5, max_width)
                if stop - (cursor + width) < 7.0:
                    width = stop - cursor
                gap = rng.uniform(0.08, 0.24)
                y0, y1 = cursor + gap, cursor + width - gap
                style = rng.randrange(5)
                floors = (
                    rng.choice((3, 4, 4, 5, 5, 6))
                    if variant == "harbor"
                    else rng.choice((3, 3, 4, 4, 5))
                )
                floor_h = rng.uniform(3.05, 3.38)
                height = 1.0 + floors * floor_h
                if block_index == 1 and -20 < (y0 + y1) * 0.5 < 35:
                    height += rng.uniform(1.0, 3.3)
                buildings.append(
                    _Building(
                        side,
                        y0,
                        y1,
                        rng.uniform(10.0, 15.5),
                        height,
                        floors,
                        style,
                        rng.choice(materials["walls"]),
                        rng.choice(materials["trims"]),
                    )
                )
                cursor += width
    return buildings


def _batch_for_material(batches, material, prefix):
    for key, batch in batches.items():
        if batch.material == material:
            return batch
    raise KeyError(prefix + material.name)


def _facade_box(batch, side, y, z, depth, width, height, surface=FRONT_X):
    roadward = -side
    batch.box((side * surface + roadward * depth * 0.5, y, z), (depth, width, height))


def _window(batches, materials, building, y, z, width, height, lit, ornate=False):
    side = building.side
    trim = _batch_for_material(batches, building.trim, "window")
    if lit:
        # Put warm light behind a dark reflective pane.  Both sit just ahead of
        # the structural wall, so the layered result works without booleans.
        _facade_box(
            batches["warm"],
            side,
            y,
            z,
            0.06,
            width * 0.91,
            height * 0.91,
            surface=FRONT_X - 0.05,
        )
    _facade_box(
        batches["glass"], side, y, z, 0.055, width, height, surface=FRONT_X - 0.19
    )
    edge = 0.13 if ornate else 0.10
    _facade_box(
        trim, side, y, z + height * 0.5 + edge * 0.5, 0.16, width + edge * 2, edge
    )
    _facade_box(trim, side, y, z - height * 0.5 - edge * 0.5, 0.21, width + 0.30, edge)
    for dy in (-width * 0.5 - edge * 0.5, width * 0.5 + edge * 0.5):
        _facade_box(trim, side, y + dy, z, 0.16, edge, height + edge * 2)
    if ornate:
        _facade_box(trim, side, y, z + height * 0.5 + 0.27, 0.24, width + 0.55, 0.16)
        # A shallow triangular hood gives close shots a legible period detail.
        x = side * (FRONT_X - 0.18)
        road = -side
        trim.poly(
            [
                (x + road * 0.02, y - width * 0.68, z + height * 0.5 + 0.20),
                (x + road * 0.02, y + width * 0.68, z + height * 0.5 + 0.20),
                (x + road * 0.02, y, z + height * 0.5 + 0.55),
            ]
        )
    _facade_box(trim, side, y, z, 0.19, 0.055, height)
    _facade_box(trim, side, y, z + height * 0.08, 0.19, width, 0.055)


def _storefront(batches, materials, building, rng, bay_centers, bay_width, ground_top):
    side = building.side
    wood = batches["wood"]
    brass = batches["brass"]
    trim = _batch_for_material(batches, building.trim, "store")
    store_y0 = building.y0 + 0.35
    store_y1 = building.y1 - 0.35
    _facade_box(
        wood, side, (store_y0 + store_y1) * 0.5, 0.72, 0.25, store_y1 - store_y0, 0.92
    )
    for boundary in range(len(bay_centers) + 1):
        yy = building.y0 + bay_width * boundary
        _facade_box(wood, side, yy, 2.08, 0.27, 0.18, 3.35)
    for index, y in enumerate(bay_centers):
        if index == len(bay_centers) // 2:
            _facade_box(wood, side, y, 1.48, 0.22, bay_width * 0.48, 2.55)
            _facade_box(
                batches["warm"],
                side,
                y,
                1.73,
                0.05,
                bay_width * 0.23,
                1.48,
                surface=FRONT_X - 0.03,
            )
            _facade_box(
                batches["glass"],
                side,
                y,
                1.73,
                0.055,
                bay_width * 0.27,
                1.63,
                surface=FRONT_X - 0.20,
            )
            _facade_box(brass, side, y + bay_width * 0.12, 1.40, 0.23, 0.055, 0.22)
        else:
            if rng.random() < 0.60:
                _facade_box(
                    batches["warm"],
                    side,
                    y,
                    1.78,
                    0.05,
                    bay_width * 0.62,
                    1.87,
                    surface=FRONT_X - 0.03,
                )
            _facade_box(
                batches["glass"],
                side,
                y,
                1.78,
                0.055,
                bay_width * 0.69,
                2.03,
                surface=FRONT_X - 0.20,
            )
            _facade_box(trim, side, y, 1.77, 0.18, 0.075, 2.24, surface=FRONT_X - 0.18)
            _facade_box(
                trim,
                side,
                y,
                1.84,
                0.18,
                bay_width * 0.69,
                0.09,
                surface=FRONT_X - 0.18,
            )
            # Two shelves and a few silhouetted products provide actual depth
            # cues behind the glass instead of an uninterrupted orange panel.
            for shelf_z in (1.12, 1.72):
                _facade_box(
                    wood,
                    side,
                    y,
                    shelf_z,
                    0.045,
                    bay_width * 0.60,
                    0.055,
                    surface=FRONT_X - 0.07,
                )
            for product in range(3):
                py = y + (product - 1) * bay_width * 0.15
                pz = 1.32 + 0.10 * (product % 2)
                _facade_box(
                    brass if product == 1 else wood,
                    side,
                    py,
                    pz,
                    0.04,
                    0.13,
                    0.32 + product * 0.07,
                    surface=FRONT_X - 0.07,
                )
    sign_z = min(ground_top - 0.30, 3.75)
    _facade_box(
        wood, side, (store_y0 + store_y1) * 0.5, sign_z, 0.25, store_y1 - store_y0, 0.66
    )
    for y in (store_y0 + 0.28, store_y1 - 0.28):
        _facade_box(brass, side, y, sign_z, 0.28, 0.10, 0.52)
    if building.style % 3 != 0:
        awning = batches[rng.choice(("awning-red", "awning-green", "awning-cream"))]
        # Down-sloped canopy as a thin four-sided prism, visible in street-level shots.
        road = -side
        x0 = side * (FRONT_X - 0.24)
        x1 = x0 + road * 1.15
        y0, y1 = store_y0 + 0.2, store_y1 - 0.2
        z0, z1 = sign_z - 0.46, sign_z - 0.77
        awning.poly([(x0, y0, z0), (x0, y1, z0), (x1, y1, z1), (x1, y0, z1)])
        awning.poly(
            [(x1, y0, z1 - 0.22), (x1, y1, z1 - 0.22), (x1, y1, z1), (x1, y0, z1)]
        )


def _detail_building(batches, materials, building, rng):
    side = building.side
    mid_y = (building.y0 + building.y1) * 0.5
    width = building.y1 - building.y0
    body = _batch_for_material(batches, building.wall, "body")
    trim = _batch_for_material(batches, building.trim, "body-trim")
    body.box(
        (
            side * (FRONT_X + building.depth * 0.5),
            mid_y,
            CURB_Z + building.height * 0.5,
        ),
        (building.depth, width, building.height),
    )

    floor_h = (building.height - 1.0) / building.floors
    ground_top = CURB_Z + floor_h + 0.55
    # Plinth, storey bands, cornice and corner quoins remain readable from oblique angles.
    _facade_box(trim, side, mid_y, 0.55, 0.26, width, 0.76)
    for floor in range(1, building.floors):
        z = CURB_Z + 0.80 + floor * floor_h
        _facade_box(trim, side, mid_y, z, 0.20, width, 0.13 if floor > 1 else 0.24)
    _facade_box(
        trim, side, mid_y, CURB_Z + building.height - 0.22, 0.40, width + 0.34, 0.34
    )
    for y in (building.y0 + 0.22, building.y1 - 0.22):
        for floor in range(building.floors):
            z = CURB_Z + 0.76 + floor * floor_h + floor_h * 0.5
            _facade_box(trim, side, y, z, 0.30, 0.35, floor_h - 0.28)
            for step in range(3):
                _facade_box(
                    trim,
                    side,
                    y,
                    CURB_Z + 0.42 + floor * floor_h + step * (floor_h / 3),
                    0.34,
                    0.47,
                    0.13,
                )

    bay_count = max(2, int(width / 3.0))
    bay_width = width / bay_count
    bay_centers = [
        building.y0 + bay_width * (index + 0.5) for index in range(bay_count)
    ]
    if building.style != 4:
        _storefront(
            batches, materials, building, rng, bay_centers, bay_width, ground_top
        )
    else:
        for y in bay_centers:
            _window(
                batches,
                materials,
                building,
                y,
                2.0,
                bay_width * 0.55,
                2.35,
                rng.random() < 0.4,
                True,
            )

    for floor in range(1, building.floors):
        z = CURB_Z + 0.75 + floor * floor_h + floor_h * 0.49
        for bay, y in enumerate(bay_centers):
            _window(
                batches,
                materials,
                building,
                y,
                z,
                min(1.42, bay_width * 0.50),
                min(2.16, floor_h * 0.64),
                lit=(rng.random() < (0.23 if floor > 1 else 0.35)),
                ornate=(building.style in (1, 3) and (bay + floor) % 2 == 0),
            )

    # Shallow stone-and-glass oriels introduce a different silhouette while
    # retaining more than 1.1 m between the architecture and |X|=13.3.
    if building.style == 2 and width > 10.5:
        road = -side
        x = side * FRONT_X + road * 0.42
        bay_y = mid_y
        bay_w = min(width * 0.34, 4.0)
        for floor in (2, 3):
            if floor >= building.floors:
                continue
            z = CURB_Z + 0.75 + floor * floor_h + floor_h * 0.48
            trim.box((x, bay_y, z), (0.78, bay_w, 2.38))
            batches["glass"].box(
                (x + road * 0.41, bay_y, z), (0.08, bay_w * 0.67, 1.72)
            )
            batches["glass"].box((x, bay_y - bay_w * 0.42, z), (0.70, 0.08, 1.72))
            batches["glass"].box((x, bay_y + bay_w * 0.42, z), (0.70, 0.08, 1.72))
        trim.box((x, bay_y, CURB_Z + 0.75 + 4 * floor_h), (0.98, bay_w + 0.35, 0.19))

    roof_rise = rng.uniform(2.8, 4.8)
    batches["slate"].roof_prism(
        side,
        building.y0 - 0.18,
        building.y1 + 0.18,
        side * FRONT_X,
        building.depth,
        CURB_Z + building.height,
        roof_rise,
        mansard=building.style in (1, 2),
    )
    # Raised slate courses cast fine shadows in high and oblique views.  The
    # course height follows the simple gable profile used above.
    for course in range(1, max(2, int(building.depth / 1.6))):
        d = building.depth * course / max(2, int(building.depth / 1.6))
        slope = min(d, building.depth - d) / max(0.1, building.depth * 0.5)
        z = CURB_Z + building.height + roof_rise * slope + 0.04
        batches["roof-rib"].box(
            (side * (FRONT_X + d), mid_y, z),
            (0.075, width + 0.30, 0.075),
        )
    # Chimneys and dormers break the otherwise uniform roof line.
    chimney_count = max(1, int(width / 8.0))
    for index in range(chimney_count):
        y = building.y0 + width * (index + 0.5) / chimney_count
        x = side * (FRONT_X + building.depth * rng.uniform(0.58, 0.82))
        batches["wall-02" if "wall-02" in batches else "wall-00"].box(
            (x, y, CURB_Z + building.height + roof_rise * 0.70),
            (0.72, 0.85, roof_rise * 0.72),
        )
        trim.box((x, y, CURB_Z + building.height + roof_rise * 1.06), (0.88, 1.0, 0.19))
    if building.style in (1, 2):
        for y in bay_centers[::2]:
            z = CURB_Z + building.height + roof_rise * 0.42
            road = -side
            dormer_x = side * FRONT_X + road * 0.18
            trim.box((dormer_x, y, z), (0.44, min(1.38, bay_width * 0.56), 1.76))
            _facade_box(
                batches["glass"],
                side,
                y,
                z,
                0.12,
                min(0.88, bay_width * 0.36),
                1.04,
                surface=FRONT_X - 0.31,
            )
            _facade_box(trim, side, y, z - 0.65, 0.28, min(1.3, bay_width * 0.5), 0.16)
            batches["slate"].box(
                (dormer_x, y, z + 0.96), (0.72, min(1.62, bay_width * 0.66), 0.13)
            )

    # Wrought-iron balcony on selected central façades.
    if building.style == 3 and width > 11:
        z = CURB_Z + 0.75 + floor_h * 2.02
        road = -side
        x = side * FRONT_X + road * 0.54
        batches["black"].box((x, mid_y, z - 0.12), (1.0, width * 0.60, 0.12))
        y0, y1 = mid_y - width * 0.28, mid_y + width * 0.28
        batches["black"].box((x + road * 0.40, mid_y, z + 0.40), (0.06, y1 - y0, 0.08))
        for index in range(max(4, int((y1 - y0) / 0.38)) + 1):
            y = y0 + (y1 - y0) * index / max(1, int((y1 - y0) / 0.38))
            batches["black"].box((x + road * 0.39, y, z + 0.20), (0.055, 0.055, 0.52))

    # Downpipes articulate the edges and catch wet-street highlights.
    for y in (building.y0 + 0.38, building.y1 - 0.38):
        x = side * FRONT_X - side * 0.16
        batches["black"].cylinder(
            (x, y, building.height * 0.5), 0.075, building.height, 8
        )
        batches["grime"].box((x + side * 0.025, y, 1.20), (0.035, 0.28, 2.25))

    # The rear elevations are visible from crane, chase and skyline cameras.
    # Treat them as real façades: repeated recessed windows, sills, cornice,
    # loading doors and drain pipes.  The small projection is outward, so none
    # of this geometry can reduce the pedestrian clearance by the road.
    rear_x = side * (FRONT_X + building.depth)
    outward = side
    trim.box(
        (rear_x + outward * 0.10, mid_y, CURB_Z + building.height - 0.24),
        (0.24, width + 0.18, 0.38),
    )
    trim.box((rear_x + outward * 0.07, mid_y, 0.62), (0.18, width, 0.70))
    rear_bays = max(2, int(width / 3.25))
    for floor in range(1, building.floors):
        z = CURB_Z + 0.75 + floor * floor_h + floor_h * 0.49
        for bay in range(rear_bays):
            yy = building.y0 + width * (bay + 0.5) / rear_bays
            target = batches["warm"] if rng.random() < 0.12 else batches["glass"]
            target.box((rear_x + outward * 0.075, yy, z), (0.09, 1.14, 1.58))
            trim.box((rear_x + outward * 0.13, yy, z - 0.88), (0.18, 1.48, 0.13))
            trim.box((rear_x + outward * 0.13, yy, z), (0.18, 0.075, 1.70))
            trim.box((rear_x + outward * 0.13, yy, z + 0.18), (0.18, 1.14, 0.065))
    # A service entrance and transom prevent the ground floor becoming an
    # uninterrupted slab when the city is seen from behind.
    door_y = mid_y + width * (0.18 if building.style % 2 else -0.18)
    batches["wood"].box((rear_x + outward * 0.09, door_y, 1.45), (0.14, 1.58, 2.62))
    batches["glass"].box((rear_x + outward * 0.18, door_y, 2.37), (0.08, 1.10, 0.48))
    batches["brass"].box(
        (rear_x + outward * 0.18, door_y + 0.52, 1.45), (0.08, 0.08, 0.22)
    )
    batches["black"].cylinder(
        (rear_x + outward * 0.16, building.y0 + 0.42, building.height * 0.5),
        0.07,
        building.height,
        8,
    )

    # Fill every party/end wall, not just the two cross-street corners.  Most
    # are partly occluded in a street shot but become conspicuous in aerials.
    cross_edges = {-45.0, -27.0, 43.0, 61.0}
    for end_y in (building.y0, building.y1):
        gap_direction = -1 if end_y == building.y0 else 1
        surface_y = end_y + gap_direction * 0.05
        exposed_cross = min(abs(end_y - edge) for edge in cross_edges) <= 0.7
        side_bays = max(2, int(building.depth / 3.5))
        for floor in range(1, building.floors):
            z = CURB_Z + 0.75 + floor * floor_h + floor_h * 0.49
            for depth_index in range(side_bays):
                d = building.depth * (depth_index + 0.5) / side_bays
                x = side * (FRONT_X + d)
                target = (
                    batches["warm"]
                    if (floor * 3 + depth_index + building.style) % 13 == 0
                    else batches["glass"]
                )
                target.box((x, surface_y, z), (1.18, 0.10, 1.52))
                trim.box(
                    (x, surface_y + gap_direction * 0.05, z - 0.86), (1.46, 0.15, 0.13)
                )
                trim.box((x, surface_y + gap_direction * 0.06, z), (0.07, 0.15, 1.64))
                trim.box(
                    (x, surface_y + gap_direction * 0.06, z + 0.16), (1.18, 0.15, 0.06)
                )
        # Only cross-street ends receive illuminated ground-floor displays;
        # inner party walls retain quieter service treatment.
        if exposed_cross:
            plaque_x = side * (FRONT_X + building.depth * 0.48)
            batches["wood"].box(
                (plaque_x, surface_y + gap_direction * 0.09, 3.55),
                (min(4.8, building.depth * 0.50), 0.18, 0.78),
            )
            batches["brass"].box(
                (plaque_x, surface_y + gap_direction * 0.19, 3.55),
                (min(3.9, building.depth * 0.42), 0.06, 0.12),
            )
            for depth_index in range(1, max(2, int(building.depth / 3.3))):
                x = side * (
                    FRONT_X
                    + building.depth * depth_index / max(2, int(building.depth / 3.3))
                )
                batches["warm"].box(
                    (x, surface_y + gap_direction * 0.035, 1.82), (1.35, 0.05, 1.82)
                )
                batches["glass"].box(
                    (x, surface_y + gap_direction * 0.15, 1.82), (1.48, 0.055, 1.96)
                )
                trim.box(
                    (x, surface_y + gap_direction * 0.20, 1.82), (0.075, 0.07, 2.05)
                )
                trim.box(
                    (x, surface_y + gap_direction * 0.20, 1.82), (1.48, 0.07, 0.075)
                )


def _back_rows(batches, materials, rng, variant):
    # Offset blocks supply parallax through cross streets and a layered skyline.
    for side in (-1, 1):
        for row, distance in enumerate((31.0, 49.0, 68.0)):
            for span_start, span_stop in (
                (-150.0, -47.0),
                (-25.0, 41.0),
                (63.0, 169.0),
            ):
                y = span_start + row * 0.7
                while y < span_stop - 8.0:
                    width = min(rng.uniform(13.0, 24.0), span_stop - y)
                    if span_stop - (y + width) < 7.0:
                        width = span_stop - y
                    height = rng.uniform(16.0 + row * 2.0, 29.0 + row * 4.2)
                    if variant == "market":
                        height *= 0.84
                    depth = rng.uniform(11.0, 19.0)
                    wall_index = rng.randrange(len(materials["walls"]))
                    wall = batches["wall-%02d" % wall_index]
                    trim = batches["trim-%02d" % rng.randrange(len(materials["trims"]))]
                    x = side * (distance + depth * 0.5)
                    wall.box(
                        (x, y + width * 0.5, CURB_Z + height * 0.5),
                        (depth, width - 0.3, height),
                    )
                    face_x = side * distance
                    rear_x = side * (distance + depth)
                    road = -side
                    floors = max(4, int(height / 3.1))
                    bays = max(3, int(width / 3.4))
                    for floor in range(1, floors):
                        z = 1.25 + floor * (height / floors)
                        for bay in range(bays):
                            yy = y + width * (bay + 0.5) / bays
                            target = batches["warm" if rng.random() < 0.10 else "glass"]
                            target.box(
                                (face_x + road * 0.045, yy, z), (0.08, 1.05, 1.38)
                            )
                            # Rear elevations are fully dressed because they
                            # dominate the raised skyline/reveal angles.
                            rear_target = batches[
                                "warm" if rng.random() < 0.07 else "glass"
                            ]
                            rear_target.box(
                                (rear_x + side * 0.045, yy, z), (0.08, 1.05, 1.38)
                            )
                            if floor % 2 == 0:
                                trim.box(
                                    (rear_x + side * 0.09, yy, z - 0.79),
                                    (0.15, 1.30, 0.12),
                                )
                    # Windows and sills on both end walls prevent the block
                    # corners reading as untextured extrusions in aerials.
                    side_bays = max(2, int(depth / 3.5))
                    for end_y, end_sign in ((y, -1), (y + width, 1)):
                        for floor in range(1, floors):
                            z = 1.25 + floor * (height / floors)
                            for side_bay in range(side_bays):
                                xx = side * (
                                    distance + depth * (side_bay + 0.5) / side_bays
                                )
                                target = batches[
                                    "warm"
                                    if (floor + side_bay + row) % 17 == 0
                                    else "glass"
                                ]
                                target.box(
                                    (xx, end_y + end_sign * 0.045, z),
                                    (1.04, 0.09, 1.34),
                                )
                                trim.box(
                                    (xx, end_y + end_sign * 0.085, z - 0.77),
                                    (1.26, 0.14, 0.11),
                                )
                    # Strong storey bands and corner strips survive the lower
                    # screen resolution used for draft review.
                    trim.box(
                        (rear_x + side * 0.08, y + width * 0.5, height - 0.36),
                        (0.18, width, 0.34),
                    )
                    for end_y in (y + 0.18, y + width - 0.18):
                        trim.box(
                            (rear_x + side * 0.07, end_y, height * 0.52),
                            (0.16, 0.28, height - 0.55),
                        )

                    roof_rise = rng.uniform(2.2, 4.7)
                    batches["slate"].roof_prism(
                        side,
                        y,
                        y + width,
                        face_x,
                        depth,
                        CURB_Z + height,
                        roof_rise,
                        mansard=rng.random() < 0.35,
                    )
                    # Slate seams/ribs, ridge caps, skylights and chimneys turn
                    # the broad back-row roofs into readable constructed roofs.
                    course_count = max(3, int(depth / 2.1))
                    for course in range(1, course_count):
                        d = depth * course / course_count
                        slope = min(d, depth - d) / max(0.1, depth * 0.5)
                        batches["roof-rib"].box(
                            (
                                side * (distance + d),
                                y + width * 0.5,
                                CURB_Z + height + roof_rise * slope + 0.06,
                            ),
                            (0.09, width + 0.12, 0.09),
                        )
                    ridge_x = side * (distance + depth * 0.5)
                    batches["roof-rib"].box(
                        (ridge_x, y + width * 0.5, CURB_Z + height + roof_rise + 0.10),
                        (0.22, width + 0.20, 0.18),
                    )
                    chimney_count = max(1, int(width / 13.0))
                    for chimney in range(chimney_count):
                        chimney_y = y + width * (chimney + 0.5) / chimney_count
                        chimney_x = side * (
                            distance + depth * (0.62 + 0.14 * ((chimney + row) % 2))
                        )
                        wall.box(
                            (chimney_x, chimney_y, CURB_Z + height + roof_rise * 0.72),
                            (0.66, 0.78, roof_rise * 0.62),
                        )
                        trim.box(
                            (chimney_x, chimney_y, CURB_Z + height + roof_rise * 1.02),
                            (0.82, 0.94, 0.17),
                        )
                    skylight_count = max(1, int(width / 11.0))
                    for skylight in range(skylight_count):
                        skylight_y = y + width * (skylight + 0.5) / skylight_count
                        d = depth * (0.26 if skylight % 2 else 0.74)
                        slope = min(d, depth - d) / max(0.1, depth * 0.5)
                        batches["glass"].box(
                            (
                                side * (distance + d),
                                skylight_y,
                                CURB_Z + height + roof_rise * slope + 0.12,
                            ),
                            (1.10, 1.45, 0.12),
                        )
                        batches["roof-rib"].box(
                            (
                                side * (distance + d),
                                skylight_y,
                                CURB_Z + height + roof_rise * slope + 0.18,
                            ),
                            (0.08, 1.70, 0.08),
                        )
                    if row == 0 and rng.random() < 0.40:
                        trim.box(
                            (face_x + road * 0.10, y + width * 0.5, height - 0.45),
                            (0.16, width, 0.32),
                        )
                    y += width + rng.uniform(0.2, 1.2)


def _landmark(batches, materials, rng):
    # A civic hall terminates the main-street sight line near Y=185.
    wall = batches["wall-00"]
    trim = batches["trim-00"]
    glass = batches["glass"]
    slate = batches["slate"]
    # Two wings leave an 8 m-wide street portal at ground level.  The upper
    # bridge and tower keep a strong terminating landmark without a dead end.
    wall.box((-24.0, 193.0, 11.0), (20.0, 17.0, 22.0))
    wall.box((24.0, 193.0, 11.0), (20.0, 17.0, 22.0))
    wall.box((0.0, 193.0, 16.0), (28.0, 17.0, 12.0))
    trim.box((-24.0, 184.35, 1.25), (20.5, 0.55, 2.2))
    trim.box((24.0, 184.35, 1.25), (20.5, 0.55, 2.2))
    trim.box((0.0, 184.25, 20.7), (68.2, 0.72, 0.65))
    for window_index, x in enumerate(range(-30, 31, 5)):
        if abs(x) >= 14:
            glass.box((x, 184.05, 7.6), (1.38, 0.10, 3.3))
        target = batches["warm"] if window_index in (1, 11) else glass
        target.box((x, 184.05, 14.0), (1.20, 0.10, 2.7))
        trim.box((x, 183.95, 7.6), (0.13, 0.25, 3.8))
        trim.box((x, 183.95, 14.0), (0.13, 0.25, 3.2))
    # Civic entrance, classical columns and pediment create a close-readable
    # centre instead of relying only on the distant tower silhouette.
    trim.box((0.0, 183.80, 10.5), (9.2, 0.40, 0.55))
    for x in (-18.5, -15.0, 15.0, 18.5):
        trim.cylinder((x, 183.45, 7.0), 0.46, 11.8, 16)
        trim.box((x, 183.45, 1.15), (1.2, 1.0, 0.34))
        trim.box((x, 183.45, 12.85), (1.25, 1.0, 0.30))
    trim.poly([(-10.2, 183.30, 13.0), (10.2, 183.30, 13.0), (0.0, 183.30, 18.2)])
    trim.box((0.0, 183.42, 12.92), (21.0, 0.46, 0.42))
    arch_steps = 16
    for index in range(arch_steps):
        a = math.pi * index / arch_steps
        b = math.pi * (index + 1) / arch_steps
        outer_a = (14.0 * math.cos(a), 8.8 + 5.7 * math.sin(a))
        outer_b = (14.0 * math.cos(b), 8.8 + 5.7 * math.sin(b))
        inner_a = (12.7 * math.cos(a), 8.8 + 4.7 * math.sin(a))
        inner_b = (12.7 * math.cos(b), 8.8 + 4.7 * math.sin(b))
        trim.poly(
            [
                (outer_a[0], 183.20, outer_a[1]),
                (outer_b[0], 183.20, outer_b[1]),
                (inner_b[0], 183.16, inner_b[1]),
                (inner_a[0], 183.16, inner_a[1]),
            ]
        )
    for wing_x in (-24.0, 24.0):
        x0, x1 = wing_x - 10.6, wing_x + 10.6
        y0, y1, z0, rise = 184.2, 201.8, 22.0, 4.8
        slate.poly([(x0, y0, z0), (x1, y0, z0), (wing_x, y0 + 3.0, z0 + rise)])
        slate.poly(
            [
                (x0, y1, z0),
                (x0, y0, z0),
                (wing_x, y0 + 3.0, z0 + rise),
                (wing_x, y1 - 3.0, z0 + rise),
            ]
        )
        slate.poly(
            [
                (x1, y0, z0),
                (x1, y1, z0),
                (wing_x, y1 - 3.0, z0 + rise),
                (wing_x, y0 + 3.0, z0 + rise),
            ]
        )
        slate.poly([(x1, y1, z0), (x0, y1, z0), (wing_x, y1 - 3.0, z0 + rise)])
    # Central clock tower and spire.  Layered silhouettes stay legible against the sky.
    wall.box((0.0, 193.0, 30.0), (12.0, 12.0, 23.0))
    trim.box((0.0, 186.85, 27.4), (12.8, 0.7, 0.65))
    for x in (-3.0, 0.0, 3.0):
        batches["glass"].box((x, 186.80, 32.3), (1.05, 0.12, 3.7))
    # Clock disc, hands, and copper cap face down the street.
    batches["brass"].cylinder((0.0, 186.60, 38.0), 2.30, 0.20, 32)
    # cylinder is Z-aligned, so add a visible faceted clock as concentric front boxes.
    trim.box((0.0, 186.52, 38.0), (4.7, 0.18, 4.7))
    batches["glass"].box((0.0, 186.38, 38.0), (4.0, 0.12, 4.0))
    batches["brass"].box((0.0, 186.25, 38.65), (0.15, 0.12, 1.25))
    batches["brass"].box((0.55, 186.24, 38.0), (1.10, 0.12, 0.13))
    # The roof-prism helper follows X façades. Add a conventional pyramidal cap explicitly.
    cx, cy, base, radius = 0.0, 193.0, 41.5, 7.2
    slate.poly(
        [
            (cx - radius, cy - radius, base),
            (cx + radius, cy - radius, base),
            (cx, cy, base + 8.5),
        ]
    )
    slate.poly(
        [
            (cx + radius, cy - radius, base),
            (cx + radius, cy + radius, base),
            (cx, cy, base + 8.5),
        ]
    )
    slate.poly(
        [
            (cx + radius, cy + radius, base),
            (cx - radius, cy + radius, base),
            (cx, cy, base + 8.5),
        ]
    )
    slate.poly(
        [
            (cx - radius, cy + radius, base),
            (cx - radius, cy - radius, base),
            (cx, cy, base + 8.5),
        ]
    )
    batches["copper"].cylinder((0.0, 193.0, 54.0), 0.48, 8.0, 12)
    batches["brass"].cylinder((0.0, 193.0, 58.6), 0.86, 1.1, 16)


def _shop_signs(prefix, collection, materials, buildings, rng):
    names = (
        ("OLD QUAY", "HARBOUR TEA", "VICTOR & SONS", "THE NORTH STAR", "MERCHANT ROOMS")
        if "market" not in prefix
        else ("PORT MARKET", "FRESH GOODS", "LANTERN HOUSE", "QUAYSIDE", "CAFE MARIN")
    )
    objects = []
    featured = [
        building
        for building in buildings
        if -28 < (building.y0 + building.y1) * 0.5 < 42
    ]
    for index, building in enumerate(featured[: min(10, len(featured))]):
        body = bpy.data.curves.new(prefix + ".sign-text-%02d" % index, "FONT")
        body.body = names[index % len(names)]
        body.align_x = "CENTER"
        body.align_y = "CENTER"
        body.extrude = 0.025
        body.bevel_depth = 0.007
        body.size = 0.58 if len(body.body) < 12 else 0.46
        body.materials.append(materials["brass"])
        obj = bpy.data.objects.new(body.name, body)
        y = (building.y0 + building.y1) * 0.5
        road = -building.side
        obj.location = (building.side * FRONT_X + road * 0.44, y, 3.85)
        if building.side < 0:
            # local X -> world +Y, local Y -> world +Z, normal -> world +X
            basis = Matrix(((0, 0, 1), (1, 0, 0), (0, 1, 0)))
        else:
            # local X -> world -Y, local Y -> world +Z, normal -> world -X
            basis = Matrix(((0, 0, -1), (-1, 0, 0), (0, 1, 0)))
        obj.rotation_euler = basis.to_euler()
        collection.objects.link(obj)
        objects.append(obj)
    return objects


def build(seed=137, variant="harbor"):
    """Add a detailed original harbour district and return its generated assets.

    Parameters
    ----------
    seed:
        Controls footprints, palettes, lit windows and façade decoration.
    variant:
        ``"harbor"`` for tall sandstone blocks or ``"market"`` for a lower,
        brighter commercial district.  Street clearances stay identical.

    The detailed street wall occupies X<=-15 and X>=15.  No generated building
    enters the vehicle or pavement clearance ``abs(X) < 13.3``.  There are no
    front-row buildings over Y=-45..-27 or Y=43..61, leaving two 18 m cross
    streets.  Distant rows remain visible through those openings.
    """
    if variant not in {"harbor", "market"}:
        raise ValueError("variant must be 'harbor' or 'market'")
    rng = Random(int(seed))
    prefix = "HC.%s.%d" % (variant, int(seed))
    collection = bpy.data.collections.new(prefix)
    bpy.context.scene.collection.children.link(collection)
    collection["generator"] = "skills/harbor-city/architecture.py"
    collection["seed"] = int(seed)
    collection["variant"] = variant
    collection["units"] = "metres"
    collection["front_x"] = FRONT_X
    collection["cross_streets"] = str(CROSS_STREETS)

    materials = _materials(prefix, variant)
    batches = _batched(prefix, materials)
    buildings = _front_blocks(rng, variant, materials)
    for building in buildings:
        _detail_building(batches, materials, building, rng)
    _back_rows(batches, materials, rng, variant)
    _landmark(batches, materials, rng)

    objects = [obj for batch in batches.values() if (obj := batch.object(collection))]
    objects.extend(_shop_signs(prefix, collection, materials, buildings, rng))
    for obj in objects:
        obj["generated_by"] = "harbor-city"
        obj["seed"] = int(seed)
        obj["variant"] = variant
        if obj.type == "MESH" and any(
            token in obj.name for token in ("wall-", "trim-", ".wood", ".black")
        ):
            bevel = obj.modifiers.new("Small dressed edge", "BEVEL")
            bevel.width = 0.035 if ".wall-" in obj.name else 0.018
            bevel.segments = 2
            bevel.limit_method = "ANGLE"
            bevel.angle_limit = math.radians(24)

    polygon_count = sum(
        len(obj.data.polygons)
        for obj in objects
        if isinstance(obj.data, bpy.types.Mesh)
    )
    vertex_count = sum(
        len(obj.data.vertices)
        for obj in objects
        if isinstance(obj.data, bpy.types.Mesh)
    )
    collection["front_buildings"] = len(buildings)
    collection["vertices"] = vertex_count
    collection["polygons"] = polygon_count
    return {
        "collection": collection,
        "objects": objects,
        "materials": [
            material
            for value in materials.values()
            for material in (value if isinstance(value, list) else [value])
        ],
        "buildings": buildings,
        "stats": {
            "front_buildings": len(buildings),
            "objects": len(objects),
            "vertices": vertex_count,
            "polygons": polygon_count,
        },
    }
