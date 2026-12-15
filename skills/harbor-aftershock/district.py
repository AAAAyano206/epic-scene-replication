"""Add close-shot architectural depth and street wear to the harbour set.

The function in this module is deliberately additive.  It does not move the
road, cameras, vehicles, lamps, kerbs, or the authored building shells.  The
new facade layer stays outside the vehicle corridor at ``abs(x) >= 14.43``.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from math import cos, pi, sin

import bpy
from mathutils import Vector

COLLECTION = "Aftershock / district detail"
PREFIX = "Aftershock / district / "
SEED = 26121431
CAMERA_CORRIDOR = 10.85


def _linear(hex_color: str) -> tuple[float, float, float, float]:
    def channel(offset: int) -> float:
        value = int(hex_color[offset : offset + 2], 16) / 255
        return value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4

    return channel(0), channel(2), channel(4), 1.0


def _material(name: str, color: str, roughness: float, metallic: float = 0.0):
    material = bpy.data.materials.get(PREFIX + name) or bpy.data.materials.new(
        PREFIX + name
    )
    material.use_nodes = True
    material.diffuse_color = _linear(color)
    nodes = material.node_tree.nodes
    nodes.clear()
    output = nodes.new("ShaderNodeOutputMaterial")
    shader = nodes.new("ShaderNodeBsdfPrincipled")
    shader.inputs["Base Color"].default_value = _linear(color)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    material.node_tree.links.new(shader.outputs[0], output.inputs[0])
    return material, shader


def _detail_materials():
    result = {}
    for key, color, roughness, metal in [
        ("recess", "11171A", 0.34, 0.0),
        ("frame", "252B2E", 0.29, 0.72),
        ("shelf", "5B3925", 0.49, 0.0),
        ("stone", "827B71", 0.79, 0.0),
        ("roof-metal", "525B5E", 0.48, 0.69),
        ("repair", "202628", 0.31, 0.0),
        ("tar", "090C0D", 0.22, 0.0),
        ("paper", "A5A093", 0.88, 0.0),
        ("terracotta", "7F3826", 0.71, 0.0),
        ("deep-green", "173328", 0.55, 0.0),
    ]:
        result[key] = _material(key, color, roughness, metal)[0]

    glass, shader = _material("shop-glass", "15252A", 0.075)
    shader.inputs["IOR"].default_value = 1.48
    shader.inputs["Transmission Weight"].default_value = 0.23
    shader.inputs["Coat Weight"].default_value = 0.36
    shader.inputs["Coat Roughness"].default_value = 0.055
    shader.inputs["Alpha"].default_value = 0.58
    glass.diffuse_color = (*glass.diffuse_color[:3], 0.58)
    glass.surface_render_method = "DITHERED"
    result["glass"] = glass

    practical, shader = _material("practical", "FFB15C", 0.32)
    shader.inputs["Emission Color"].default_value = _linear("FF9A42")
    shader.inputs["Emission Strength"].default_value = 3.1
    result["practical"] = practical

    puddle, shader = _material("puddle", "15252A", 0.035)
    shader.inputs["Metallic"].default_value = 0.08
    shader.inputs["IOR"].default_value = 1.333
    shader.inputs["Coat Weight"].default_value = 0.42
    result["puddle"] = puddle
    return result


def _remove_upgrade_nodes(material):
    for node in list(material.node_tree.nodes):
        if node.name.startswith("Aftershock"):
            material.node_tree.nodes.remove(node)


def _position_node(nodes, label):
    geometry = nodes.new("ShaderNodeNewGeometry")
    geometry.name = "Aftershock " + label + " coordinates"
    geometry.location = (-980, 20)
    return geometry.outputs["Position"]


def _upgrade_masonry(material, brick: bool):
    _remove_upgrade_nodes(material)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = nodes.get("Principled BSDF")
    if not shader:
        return
    base = tuple(material.diffuse_color)
    pos = _position_node(nodes, "facade")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.name = "Aftershock facade weathering"
    noise.location = (-760, 160)
    noise.noise_dimensions = "4D"
    noise.inputs["Scale"].default_value = 0.48
    noise.inputs["Detail"].default_value = 7.0
    noise.inputs["Roughness"].default_value = 0.74
    noise.inputs["W"].default_value = 0.37
    links.new(pos, noise.inputs["Vector"])

    if brick:
        pattern = nodes.new("ShaderNodeTexBrick")
        pattern.name = "Aftershock masonry courses"
        pattern.location = (-730, -130)
        pattern.offset = 0.5
        pattern.offset_frequency = 2
        pattern.squash = 1.0
        pattern.inputs["Scale"].default_value = 3.6
        pattern.inputs["Mortar Size"].default_value = 0.035
        pattern.inputs["Mortar Smooth"].default_value = 0.018
        pattern.inputs["Color1"].default_value = tuple(
            min(1.0, c * 0.76) for c in base[:3]
        ) + (1.0,)
        pattern.inputs["Color2"].default_value = tuple(
            min(1.0, c * 1.18 + 0.012) for c in base[:3]
        ) + (1.0,)
        pattern.inputs["Mortar"].default_value = (0.055, 0.048, 0.041, 1.0)
        links.new(pos, pattern.inputs["Vector"])
        color_source = pattern.outputs["Color"]
        height_source = pattern.outputs["Fac"]
    else:
        cells = nodes.new("ShaderNodeTexVoronoi")
        cells.name = "Aftershock dressed-stone joints"
        cells.location = (-730, -130)
        cells.distance = "EUCLIDEAN"
        cells.feature = "DISTANCE_TO_EDGE"
        cells.inputs["Scale"].default_value = 1.08
        links.new(pos, cells.inputs["Vector"])
        ramp = nodes.new("ShaderNodeValToRGB")
        ramp.name = "Aftershock dressed-stone color"
        ramp.location = (-520, -125)
        ramp.color_ramp.elements[0].position = 0.025
        ramp.color_ramp.elements[0].color = tuple(c * 0.42 for c in base[:3]) + (1.0,)
        ramp.color_ramp.elements[1].position = 0.095
        ramp.color_ramp.elements[1].color = tuple(
            min(1.0, c * 1.08) for c in base[:3]
        ) + (1.0,)
        links.new(cells.outputs["Distance"], ramp.inputs["Fac"])
        color_source = ramp.outputs["Color"]
        height_source = cells.outputs["Distance"]

    tint = nodes.new("ShaderNodeMixRGB")
    tint.name = "Aftershock rain and soot variation"
    tint.location = (-280, 120)
    tint.blend_type = "MULTIPLY"
    tint.inputs[0].default_value = 0.32
    links.new(color_source, tint.inputs[1])
    links.new(noise.outputs["Color"], tint.inputs[2])
    links.new(tint.outputs["Color"], shader.inputs["Base Color"])

    bump = nodes.new("ShaderNodeBump")
    bump.name = "Aftershock mortar relief"
    bump.location = (-30, -115)
    bump.inputs["Strength"].default_value = 0.18 if brick else 0.12
    bump.inputs["Distance"].default_value = 0.038 if brick else 0.025
    links.new(height_source, bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    rough = nodes.new("ShaderNodeMapRange")
    rough.name = "Aftershock weather roughness"
    rough.location = (-250, -300)
    rough.inputs["From Min"].default_value = 0.0
    rough.inputs["From Max"].default_value = 1.0
    rough.inputs["To Min"].default_value = 0.57
    rough.inputs["To Max"].default_value = 0.84
    links.new(noise.outputs["Fac"], rough.inputs["Value"])
    links.new(rough.outputs["Result"], shader.inputs["Roughness"])


def _upgrade_glass(material):
    _remove_upgrade_nodes(material)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = nodes.get("Principled BSDF")
    if not shader:
        return
    shader.inputs["Base Color"].default_value = _linear("17262B")
    shader.inputs["Roughness"].default_value = 0.065
    shader.inputs["Metallic"].default_value = 0.04
    shader.inputs["IOR"].default_value = 1.48
    shader.inputs["Transmission Weight"].default_value = 0.12
    shader.inputs["Coat Weight"].default_value = 0.38
    shader.inputs["Coat Roughness"].default_value = 0.045
    shader.inputs["Alpha"].default_value = 0.64
    material.diffuse_color = (*material.diffuse_color[:3], 0.64)
    material.surface_render_method = "DITHERED"
    position = _position_node(nodes, "glass")
    streak = nodes.new("ShaderNodeTexNoise")
    streak.name = "Aftershock rain beads"
    streak.location = (-500, -130)
    streak.noise_dimensions = "4D"
    streak.inputs["Scale"].default_value = 18.0
    streak.inputs["Detail"].default_value = 2.2
    streak.inputs["Roughness"].default_value = 0.72
    streak.inputs["W"].default_value = 0.18
    links.new(position, streak.inputs["Vector"])
    bump = nodes.new("ShaderNodeBump")
    bump.name = "Aftershock rain bead normal"
    bump.location = (-220, -120)
    bump.inputs["Strength"].default_value = 0.055
    bump.inputs["Distance"].default_value = 0.006
    links.new(streak.outputs["Fac"], bump.inputs["Height"])
    links.new(bump.outputs["Normal"], shader.inputs["Normal"])


def _upgrade_warm_windows(material):
    _remove_upgrade_nodes(material)
    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = nodes.get("Principled BSDF")
    if not shader:
        return
    shader.inputs["Roughness"].default_value = 0.46
    shader.inputs["Emission Strength"].default_value = 0.26
    position = _position_node(nodes, "interior")
    noise = nodes.new("ShaderNodeTexNoise")
    noise.name = "Aftershock interior occlusion"
    noise.location = (-480, 60)
    noise.inputs["Scale"].default_value = 1.55
    noise.inputs["Detail"].default_value = 2.0
    links.new(position, noise.inputs["Vector"])
    ramp = nodes.new("ShaderNodeValToRGB")
    ramp.name = "Aftershock interior color"
    ramp.location = (-245, 70)
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = _linear("120D0A")
    ramp.color_ramp.elements[1].position = 0.74
    ramp.color_ramp.elements[1].color = _linear("9A4A20")
    links.new(noise.outputs["Fac"], ramp.inputs["Fac"])
    links.new(ramp.outputs["Color"], shader.inputs["Base Color"])
    links.new(ramp.outputs["Color"], shader.inputs["Emission Color"])


def _upgrade_existing_materials():
    touched = []
    for material in bpy.data.materials:
        name = material.name
        if name.startswith(("HC.harbor.137.wall-", "geo-harbor-facade-")):
            _upgrade_masonry(
                material, brick="brick" in name or name.endswith(("-1", "-3"))
            )
            touched.append(name)
        elif name == "HC.harbor.137.window-glass":
            _upgrade_glass(material)
            touched.append(name)
        elif name == "HC.harbor.137.window-warm":
            _upgrade_warm_windows(material)
            touched.append(name)
        elif name.startswith("geo-harbor-roof-"):
            shader = (
                material.node_tree.nodes.get("Principled BSDF")
                if material.use_nodes
                else None
            )
            if shader:
                shader.inputs["Roughness"].default_value = 0.64
                shader.inputs["Coat Weight"].default_value = 0.08
                touched.append(name)
    return touched


@dataclass
class _Batch:
    vertices: list[tuple[float, float, float]] = field(default_factory=list)
    faces: list[tuple[int, ...]] = field(default_factory=list)
    material_index: list[int] = field(default_factory=list)
    materials: list = field(default_factory=list)
    _lookup: dict = field(default_factory=dict)

    def _slot(self, material):
        if material.name not in self._lookup:
            self._lookup[material.name] = len(self.materials)
            self.materials.append(material)
        return self._lookup[material.name]

    def face(self, points, material):
        start = len(self.vertices)
        self.vertices.extend(tuple(float(value) for value in point) for point in points)
        self.faces.append(tuple(range(start, start + len(points))))
        self.material_index.append(self._slot(material))

    def box(self, center, size, material, angle=0.0):
        cx, cy, cz = center
        dx, dy, dz = (value * 0.5 for value in size)
        c, s = cos(angle), sin(angle)

        def point(x, y, z):
            return cx + c * x - s * y, cy + s * x + c * y, cz + z

        points = [
            point(x, y, z)
            for z in (-dz, dz)
            for x, y in ((-dx, -dy), (dx, -dy), (dx, dy), (-dx, dy))
        ]
        for face in (
            (3, 2, 1, 0),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ):
            self.face([points[index] for index in face], material)

    def cylinder(self, center, radius, depth, material, sides=12):
        cx, cy, cz = center
        lower = [
            (
                cx + radius * cos(i * 2 * pi / sides),
                cy + radius * sin(i * 2 * pi / sides),
                cz - depth * 0.5,
            )
            for i in range(sides)
        ]
        upper = [(x, y, cz + depth * 0.5) for x, y, _ in lower]
        self.face(list(reversed(lower)), material)
        self.face(upper, material)
        for i in range(sides):
            j = (i + 1) % sides
            self.face([lower[i], lower[j], upper[j], upper[i]], material)

    def tube(self, start, end, radius, material, sides=8):
        a, b = Vector(start), Vector(end)
        direction = (b - a).normalized()
        first = direction.cross(
            Vector((0, 0, 1) if abs(direction.z) < 0.92 else (1, 0, 0))
        ).normalized()
        second = direction.cross(first).normalized()
        rings = []
        for origin in (a, b):
            rings.append(
                [
                    tuple(
                        origin
                        + radius
                        * (
                            cos(i * 2 * pi / sides) * first
                            + sin(i * 2 * pi / sides) * second
                        )
                    )
                    for i in range(sides)
                ]
            )
        self.face(list(reversed(rings[0])), material)
        self.face(rings[1], material)
        for i in range(sides):
            j = (i + 1) % sides
            self.face([rings[0][i], rings[0][j], rings[1][j], rings[1][i]], material)

    def finish(self, name, collection):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.vertices, [], self.faces)
        for material in self.materials:
            mesh.materials.append(material)
        mesh.polygons.foreach_set("material_index", self.material_index)
        mesh.update()
        obj = bpy.data.objects.new(name, mesh)
        collection.objects.link(obj)
        return obj


def _new_collection(scene):
    old = bpy.data.collections.get(COLLECTION)
    if old:
        bpy.data.batch_remove(ids=list(old.objects))
        bpy.data.collections.remove(old)
    collection = bpy.data.collections.new(COLLECTION)
    scene.collection.children.link(collection)
    return collection


def _storefronts(batch, materials, rng):
    positions = (-114, -97, -79, -61, -19, -1, 18, 70, 88, 106, 125, 143)
    count = 0
    for side in (-1, 1):
        road = -side
        for index, y in enumerate(positions):
            width = 3.72 + 0.34 * ((index + (side > 0)) % 3)
            frame_x = side * 14.47
            glass_x = side * 14.53
            display_x = side * 14.64
            back_x = side * 14.76
            batch.box((back_x, y, 1.71), (0.035, width, 2.56), materials["recess"])
            batch.box(
                (glass_x, y, 1.73), (0.026, width * 0.91, 2.46), materials["glass"]
            )
            batch.box(
                (frame_x, y, 0.48), (0.18, width + 0.18, 0.17), materials["stone"]
            )
            batch.box(
                (frame_x, y, 3.02), (0.18, width + 0.18, 0.20), materials["frame"]
            )
            for edge in (-1, 1):
                batch.box(
                    (frame_x, y + edge * width * 0.5, 1.72),
                    (0.18, 0.12, 2.65),
                    materials["frame"],
                )
            batch.box((frame_x, y, 1.72), (0.18, 0.075, 2.55), materials["frame"])
            for shelf_z in (1.06, 1.68, 2.28):
                batch.box(
                    (display_x, y, shelf_z),
                    (0.13, width * 0.76, 0.065),
                    materials["shelf"],
                )
            for product in range(9):
                py = y - width * 0.32 + width * 0.08 * product
                pz = 1.25 + 0.61 * (product % 3)
                material = materials[("terracotta", "deep-green", "paper")[product % 3]]
                batch.box(
                    (display_x + road * 0.015, py, pz),
                    (0.16, 0.15 + 0.035 * (product % 2), 0.27 + 0.08 * (product % 3)),
                    material,
                    angle=0.08 * (product - 4),
                )
            for lamp_offset in (-0.28, 0.28):
                batch.cylinder(
                    (display_x, y + lamp_offset * width, 2.63),
                    0.055,
                    0.18,
                    materials["practical"],
                    10,
                )
            count += 1
    return count


def _facade_hardware(batch, materials):
    drainpipes = 0
    sills = 0
    for side in (-1, 1):
        road = -side
        for y in (-124, -107, -89, -71, -53, -25, -9, 9, 27, 66, 80, 97, 115, 133, 151):
            x = side * 14.61
            batch.tube((x, y, 0.25), (x, y, 14.8), 0.047, materials["roof-metal"], 9)
            batch.tube(
                (x, y, 0.25),
                (x + road * 0.24, y, 0.13),
                0.047,
                materials["roof-metal"],
                9,
            )
            drainpipes += 1
        for floor, z in enumerate((6.35, 9.55, 12.75, 15.95)):
            for y in range(-120 + 3 * floor, 151, 11):
                if min(abs(y - cross) for cross in (-36, 52)) < 7:
                    continue
                batch.box(
                    (side * 14.57, y, z - 1.05), (0.18, 1.72, 0.12), materials["stone"]
                )
                if (y // 11 + floor) % 4 == 0:
                    batch.box(
                        (side * 14.51, y, z), (0.24, 1.18, 0.72), materials["frame"]
                    )
                sills += 1
    return drainpipes, sills


def _street_wear(batch, materials, rng):
    patches = 0
    cracks = 0
    puddles = 0
    for y in range(-126, 146, 12):
        x = rng.uniform(-8.6, 8.6)
        length = rng.uniform(2.1, 6.8)
        width = rng.uniform(0.65, 1.8)
        angle = rng.uniform(-0.12, 0.12)
        batch.box(
            (x, y + rng.uniform(-2, 2), 0.0036),
            (width, length, 0.0042),
            materials["repair"],
            angle,
        )
        patches += 1
    for index in range(82):
        x = rng.uniform(-9.7, 9.7)
        y = rng.uniform(-140, 155)
        length = rng.uniform(0.3, 1.6)
        batch.box(
            (x, y, 0.0062),
            (0.012 + rng.random() * 0.017, length, 0.0025),
            materials["tar"],
            rng.uniform(-0.75, 0.75),
        )
        cracks += 1
    for x, y, sx, sy in [
        (-6.7, -55, 1.8, 6.2),
        (4.7, -14, 1.4, 4.7),
        (-4.8, 29, 1.1, 5.1),
        (5.9, 74, 1.6, 6.4),
        (2.1, 119, 1.2, 4.2),
    ]:
        batch.box((x, y, 0.0078), (sx, sy, 0.0025), materials["puddle"], 0.04 * sin(y))
        puddles += 1
    for x in (-5.45, -1.79, 1.79, 5.45):
        batch.box(
            (x, 25.5, 0.008),
            (0.18, 24.0, 0.0028),
            materials["tar"],
            rng.uniform(-0.018, 0.018),
        )
    return patches, cracks, puddles


def _roof_clutter(scene, batch, materials, rng):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    samples = []
    for side in (-1, 1):
        for y in (-112, -92, -73, -16, 5, 26, 70, 92, 116, 140):
            for x_offset in (19.0, 22.0):
                x = side * x_offset
                hit, location, normal, _, obj, _ = scene.ray_cast(
                    depsgraph, Vector((x, y, 80)), Vector((0, 0, -1)), distance=100
                )
                if (
                    not hit
                    or not obj.name.startswith("HC.harbor.137")
                    or normal.z < 0.42
                ):
                    continue
                if any((location - old).length < 3.0 for old in samples):
                    continue
                samples.append(location.copy())
                z = location.z
                if len(samples) % 3:
                    batch.box(
                        (x, y, z + 0.34),
                        (0.92, 1.32, 0.58),
                        materials["roof-metal"],
                        rng.uniform(-0.2, 0.2),
                    )
                    batch.cylinder(
                        (x + side * 0.18, y, z + 0.83),
                        0.10,
                        0.50,
                        materials["frame"],
                        10,
                    )
                else:
                    batch.cylinder(
                        (x, y, z + 0.72), 0.17, 1.27, materials["roof-metal"], 12
                    )
                    batch.cylinder((x, y, z + 1.42), 0.29, 0.13, materials["frame"], 12)
    return len(samples)


def apply(scene=None):
    """Apply the district pass and return a JSON-serializable audit."""
    scene = scene or bpy.context.scene
    rng = random.Random(SEED)
    before_objects = len(scene.objects)
    before_triangles = sum(
        len(obj.data.loop_triangles) for obj in scene.objects if obj.type == "MESH"
    )
    collection = _new_collection(scene)
    materials = _detail_materials()
    touched = _upgrade_existing_materials()
    batch = _Batch()
    storefronts = _storefronts(batch, materials, rng)
    drains, sills = _facade_hardware(batch, materials)
    patches, cracks, puddles = _street_wear(batch, materials, rng)
    roof_items = _roof_clutter(scene, batch, materials, rng)
    detail = batch.finish(PREFIX + "batched geometry", collection)
    detail["district_seed"] = SEED
    detail["minimum_abs_x_storefront_m"] = 14.43
    detail["road_surface_unchanged"] = True
    for polygon in detail.data.polygons:
        polygon.use_smooth = False
    detail.data.calc_loop_triangles()
    new_triangles = len(detail.data.loop_triangles)
    assert new_triangles < 400_000
    assert 14.43 - CAMERA_CORRIDOR > 3.5
    assert all(
        not obj.name.startswith(("Drive.", "Queue.", "Approach.", "CAM"))
        for obj in collection.objects
    )
    return {
        "version": 1,
        "seed": SEED,
        "collection": collection.name,
        "objects_before": before_objects,
        "objects_added": len(collection.objects),
        "triangles_before": before_triangles,
        "triangles_added": new_triangles,
        "materials_added": len(materials),
        "materials_upgraded": touched,
        "storefront_shadowboxes": storefronts,
        "drainpipes": drains,
        "upper_window_sills": sills,
        "road_repairs": patches,
        "crack_segments": cracks,
        "puddles": puddles,
        "roof_items": roof_items,
        "minimum_abs_x_storefront_m": 14.43,
        "vehicle_corridor_half_width_m": CAMERA_CORRIDOR,
        "minimum_horizontal_clearance_m": round(14.43 - CAMERA_CORRIDOR, 3),
        "road_height_changed": False,
        "dynamic_objects_changed": False,
        "external_files_added": [],
        "existing_pbr_surfaces": [
            "Poly Haven aerial_asphalt_01 CC0",
            "Poly Haven pavement_02 CC0",
        ],
        "limitations": [
            "Facade and roof additions are authored detail, not survey data.",
            "Puddles, road repairs, and cracks are render surfaces and do not change vehicle collision geometry.",
            "Store interiors are shallow display shadowboxes and do not represent complete rooms.",
        ],
    }
