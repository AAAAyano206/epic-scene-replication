"""Static night-city layer for the original double-hairpin chase circuit.

The caller owns the road, vehicles, camera, world and render settings.  This
module only adds buildings, guard rails, practical lighting and distant city
depth.  Nearly all geometry is merged into a handful of meshes so a moving
Cycles camera does not pay for thousands of static objects.

``make(asset_dir)`` expects the sibling :mod:`route` module to expose
``frame(s, d) -> (x, y, yaw)`` in metres and radians.
"""

from __future__ import annotations

import math
import random
from pathlib import Path

import bpy
from mathutils import Vector

import route


PREFIX = "Night circuit / "
COLLECTION_NAME = "Night circuit • static city"
SEED = 20261215
ROAD_EDGE = 7.0
RAIL_DEPTH = 0.28
# Two millimetres compensate for the chord error of the merged curved rail.
# At the mesh surface the measured inner edge remains at 7.000 m or farther.
RAIL_OFFSET = ROAD_EDGE + RAIL_DEPTH * 0.5 + 0.002
MIN_OVERHEAD = 6.2
ROUTE_LENGTH = 2.0 * (210.0 + 56.0 * math.pi)


def _linear(hex_color: str) -> tuple[float, float, float, float]:
    values = []
    for index in (0, 2, 4):
        value = int(hex_color[index : index + 2], 16) / 255.0
        values.append(
            value / 12.92
            if value <= 0.04045
            else ((value + 0.055) / 1.055) ** 2.4
        )
    return (*values, 1.0)


def _collection() -> bpy.types.Collection:
    collection = bpy.data.collections.get(COLLECTION_NAME)
    if collection is None:
        collection = bpy.data.collections.new(COLLECTION_NAME)
        bpy.context.scene.collection.children.link(collection)
    return collection


def _material(
    name: str,
    color: str,
    roughness: float,
    metallic: float = 0.0,
    emission: float = 0.0,
) -> bpy.types.Material:
    full_name = PREFIX + name
    material = bpy.data.materials.get(full_name) or bpy.data.materials.new(full_name)
    material.use_nodes = True
    material.diffuse_color = _linear(color)
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = _linear(color)
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Coat Weight"].default_value = 0.08 if metallic < 0.3 else 0.22
    shader.inputs["Coat Roughness"].default_value = min(roughness, 0.28)
    shader.inputs["Emission Color"].default_value = _linear(color)
    shader.inputs["Emission Strength"].default_value = emission
    return material


def _textured_material(
    name: str,
    asset_dir: Path,
    diffuse_name: str,
    tint: str,
    roughness: float,
    scale: float,
    displacement_name: str | None = None,
) -> bpy.types.Material:
    material = _material(name, tint, roughness)
    path = asset_dir / diffuse_name
    if not path.is_file():
        return material

    nodes = material.node_tree.nodes
    links = material.node_tree.links
    shader = nodes.get("Principled BSDF")
    geometry = nodes.new("ShaderNodeNewGeometry")
    geometry.location = (-900, 40)
    mapping = nodes.new("ShaderNodeVectorMath")
    mapping.operation = "SCALE"
    mapping.inputs["Scale"].default_value = scale
    mapping.location = (-700, 40)
    texture = nodes.new("ShaderNodeTexImage")
    texture.image = bpy.data.images.load(str(path), check_existing=True)
    texture.projection = "BOX"
    texture.projection_blend = 0.22
    texture.extension = "REPEAT"
    texture.location = (-450, 100)
    tint_node = nodes.new("ShaderNodeMixRGB")
    tint_node.blend_type = "MULTIPLY"
    tint_node.inputs[0].default_value = 0.76
    tint_node.inputs[2].default_value = _linear(tint)
    tint_node.location = (-200, 120)
    links.new(geometry.outputs["Position"], mapping.inputs[0])
    links.new(mapping.outputs[0], texture.inputs["Vector"])
    links.new(texture.outputs["Color"], tint_node.inputs[1])
    links.new(tint_node.outputs[0], shader.inputs["Base Color"])

    displacement_path = asset_dir / displacement_name if displacement_name else None
    if displacement_path and displacement_path.is_file():
        height = nodes.new("ShaderNodeTexImage")
        height.image = bpy.data.images.load(str(displacement_path), check_existing=True)
        height.image.colorspace_settings.name = "Non-Color"
        height.projection = "BOX"
        height.projection_blend = 0.22
        height.extension = "REPEAT"
        height.location = (-450, -200)
        bump = nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.28
        bump.inputs["Distance"].default_value = 0.035
        bump.location = (-160, -180)
        links.new(mapping.outputs[0], height.inputs["Vector"])
        links.new(height.outputs["Color"], bump.inputs["Height"])
        links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return material


def _materials(asset_dir: Path) -> dict[str, bpy.types.Material]:
    return {
        "dark-brick": _textured_material(
            "charcoal brick",
            asset_dir,
            "dark_brick_wall_diff.jpg",
            "59616A",
            0.70,
            0.43,
            "dark_brick_wall_disp.jpg",
        ),
        "factory-brick": _textured_material(
            "weathered factory brick",
            asset_dir,
            "factory_brick_diff.jpg",
            "79554D",
            0.76,
            0.38,
        ),
        "sandstone": _textured_material(
            "large sandstone",
            asset_dir,
            "large_sandstone_blocks_diff.jpg",
            "9A8973",
            0.74,
            0.30,
        ),
        "paving": _textured_material(
            "wet pavement",
            asset_dir,
            "pavement_02_diff_2k.jpg",
            "555B5E",
            0.40,
            0.28,
        ),
        "concrete": _material("rain-dark concrete", "4A5054", 0.71),
        "concrete-light": _material("aged pale concrete", "858786", 0.67),
        "metal": _material("galvanised guard steel", "899296", 0.31, 0.78),
        "black-metal": _material("black architectural metal", "11181D", 0.28, 0.82),
        "glass": _material("cold office glass", "172831", 0.12, 0.18),
        "glass-dark": _material("unlit smoked glass", "0B1117", 0.17, 0.15),
        "roof": _material("tar and graphite roof", "171A1D", 0.79, 0.06),
        "container-red": _material("oxide freight red", "6F2522", 0.62, 0.15),
        "container-blue": _material("marine freight blue", "173D51", 0.60, 0.15),
        "container-ochre": _material("port equipment ochre", "8A5A20", 0.58, 0.18),
        "window-warm": _material("occupied office warm", "F4A457", 0.16, 0.04, 0.90),
        "window-cool": _material("occupied office cool", "80B9D9", 0.14, 0.05, 0.68),
        "window-neutral": _material("occupied office neutral", "D9E5E2", 0.16, 0.03, 0.48),
        "lamp-warm": _material("sodium practical", "FF9A45", 0.18, 0.02, 9.0),
        "lamp-cool": _material("led practical", "A7CFFF", 0.16, 0.02, 8.0),
        "neon-cyan": _material("cyan commercial glow", "31D6E4", 0.12, 0.03, 8.5),
        "neon-magenta": _material("magenta commercial glow", "F0499D", 0.12, 0.03, 9.0),
        "neon-amber": _material("amber commercial glow", "F5A34A", 0.14, 0.03, 8.0),
        "neon-white": _material("white commercial glow", "DCECF2", 0.13, 0.02, 6.5),
        "signal-red": _material("traffic signal red", "F02518", 0.18, 0.02, 12.0),
        "signal-amber": _material("traffic signal amber", "FF9A21", 0.18, 0.02, 8.0),
        "signal-green": _material("traffic signal green", "29D98B", 0.18, 0.02, 7.0),
        "shop-red": _material("shopfront vermilion", "7A241D", 0.48, 0.08),
        "shop-blue": _material("shopfront petrol blue", "163B50", 0.43, 0.09),
        "shop-cream": _material("shopfront aged cream", "A79A7D", 0.59, 0.03),
        "silhouette": _material("industrial distance silhouette", "080C10", 0.82, 0.12),
    }


class _Batch:
    """Small from-pydata builder with per-face materials."""

    def __init__(self, collection: bpy.types.Collection):
        self.collection = collection
        self.vertices: list[tuple[float, float, float]] = []
        self.faces: list[tuple[int, ...]] = []
        self.material_indices: list[int] = []
        self.smooth: list[bool] = []
        self.materials: dict[bpy.types.Material, int] = {}

    def _face(self, indices, material, smooth=False):
        self.faces.append(tuple(indices))
        self.material_indices.append(
            self.materials.setdefault(material, len(self.materials))
        )
        self.smooth.append(smooth)

    def box(self, center, dimensions, material, angle=0.0):
        index = len(self.vertices)
        x, y, z = center
        half_x, half_y, half_z = (value * 0.5 for value in dimensions)
        cosine, sine = math.cos(angle), math.sin(angle)
        for zz in (-half_z, half_z):
            for xx, yy in (
                (-half_x, -half_y),
                (half_x, -half_y),
                (half_x, half_y),
                (-half_x, half_y),
            ):
                self.vertices.append(
                    (x + cosine * xx - sine * yy, y + sine * xx + cosine * yy, z + zz)
                )
        for face in (
            (3, 2, 1, 0),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ):
            self._face((index + item for item in face), material)

    def tube(self, start, end, radius, material, sides=8, end_radius=None):
        start_vector = Vector(start)
        end_vector = Vector(end)
        direction = (end_vector - start_vector).normalized()
        reference = Vector((0.0, 0.0, 1.0) if abs(direction.z) < 0.92 else (1.0, 0.0, 0.0))
        axis_x = direction.cross(reference).normalized()
        axis_y = direction.cross(axis_x)
        index = len(self.vertices)
        for point, ring_radius in (
            (start_vector, radius),
            (end_vector, radius if end_radius is None else end_radius),
        ):
            for section in range(sides):
                angle = section * math.tau / sides
                position = point + ring_radius * (
                    math.cos(angle) * axis_x + math.sin(angle) * axis_y
                )
                self.vertices.append(tuple(position))
        for section in range(sides):
            next_section = (section + 1) % sides
            self._face(
                (
                    index + section,
                    index + next_section,
                    index + sides + next_section,
                    index + sides + section,
                ),
                material,
                True,
            )
        self._face(range(index + sides - 1, index - 1, -1), material)
        self._face(range(index + sides, index + 2 * sides), material)

    def finish(self, name: str, bevel=0.0) -> bpy.types.Object | None:
        if not self.faces:
            return None
        mesh = bpy.data.meshes.new(PREFIX + name)
        mesh.from_pydata(self.vertices, [], self.faces)
        for material in self.materials:
            mesh.materials.append(material)
        mesh.polygons.foreach_set("material_index", self.material_indices)
        mesh.polygons.foreach_set("use_smooth", self.smooth)
        mesh.update()
        obj = bpy.data.objects.new(PREFIX + name, mesh)
        self.collection.objects.link(obj)
        if bevel:
            modifier = obj.modifiers.new("Night edge highlights", "BEVEL")
            modifier.width = bevel
            modifier.segments = 2
            modifier.limit_method = "ANGLE"
        obj["static_city_batch"] = True
        return obj


def _route_box(batch, s, d, z, length, width, height, material):
    x, y, yaw = route.frame(s, d)
    batch.box((x, y, z), (length, width, height), material, yaw)


def _route_tube(batch, start_s, start_d, start_z, end_s, end_d, end_z, radius, material, sides=8):
    start_x, start_y, _ = route.frame(start_s, start_d)
    end_x, end_y, _ = route.frame(end_s, end_d)
    batch.tube(
        (start_x, start_y, start_z),
        (end_x, end_y, end_z),
        radius,
        material,
        sides,
    )


def _guardrails(batch, materials):
    segment = 0.55
    count = math.ceil(ROUTE_LENGTH / segment)
    for index in range(count):
        start = index * ROUTE_LENGTH / count
        end = (index + 1) * ROUTE_LENGTH / count
        centre = (start + end) * 0.5
        for side in (-1, 1):
            for z in (0.54, 0.91):
                _route_box(
                    batch,
                    centre,
                    side * RAIL_OFFSET,
                    z,
                    end - start + 0.06,
                    RAIL_DEPTH,
                    0.17,
                    materials["metal"],
                )
    for s in [index * 4.5 for index in range(math.ceil(ROUTE_LENGTH / 4.5))]:
        for side in (-1, 1):
            _route_box(
                batch,
                s,
                side * (ROAD_EDGE + 0.24),
                0.51,
                0.14,
                0.16,
                1.02,
                materials["black-metal"],
            )


def _sidewalks(batch, materials):
    # Narrow service aprons remain entirely outside the guard-rail line.
    segment = 5.0
    count = math.ceil(ROUTE_LENGTH / segment)
    for index in range(count):
        start = index * ROUTE_LENGTH / count
        end = (index + 1) * ROUTE_LENGTH / count
        centre = (start + end) * 0.5
        for side in (-1, 1):
            _route_box(
                batch,
                centre,
                side * 8.85,
                0.045,
                end - start + 0.08,
                3.3,
                0.09,
                materials["paving"],
            )


def _district_ground(batch, materials):
    """Ground every building and close the black gaps beyond the pavements."""
    segment = 7.0
    count = math.ceil(ROUTE_LENGTH / segment)
    for index in range(count):
        start = index * ROUTE_LENGTH / count
        end = (index + 1) * ROUTE_LENGTH / count
        centre = (start + end) * 0.5
        if centre < 210.0:
            inner_material = materials["concrete"]
            outer_material = materials["silhouette"]
        elif centre < 386.0:
            inner_material = materials["paving"]
            outer_material = materials["concrete"]
        elif centre < 596.0:
            inner_material = materials["concrete"]
            outer_material = materials["silhouette"]
        else:
            inner_material = materials["paving"]
            outer_material = materials["concrete"]
        for side in (-1, 1):
            _route_box(
                batch,
                centre,
                side * 31.8,
                -0.08,
                end - start + 0.10,
                42.4,
                0.16,
                inner_material,
            )
            _route_box(
                batch,
                centre,
                side * 77.0,
                -0.16,
                end - start + 0.10,
                48.0,
                0.24,
                outer_material,
            )
        # Unequal curb blocks add a readable foreground-to-building transition.
        for side in (-1, 1):
            _route_box(
                batch,
                centre,
                side * 10.62,
                0.13,
                end - start + 0.05,
                0.28,
                0.26,
                materials["concrete-light"],
            )


def _truss_span(batch, materials, start_s, end_s, d, lower_z, upper_z):
    """A route-following steel lattice used by bridges and port pipe racks."""
    steps = max(2, math.ceil((end_s - start_s) / 8.0))
    points = [start_s + (end_s - start_s) * index / steps for index in range(steps + 1)]
    for first, second in zip(points, points[1:]):
        _route_tube(batch, first, d, lower_z, second, d, lower_z, 0.10, materials["black-metal"], 7)
        _route_tube(batch, first, d, upper_z, second, d, upper_z, 0.10, materials["black-metal"], 7)
        _route_tube(batch, first, d, lower_z, second, d, upper_z, 0.075, materials["black-metal"], 6)
    for s in points:
        _route_tube(batch, s, d, lower_z, s, d, upper_z, 0.09, materials["black-metal"], 7)


def _continuous_streetwall(batch, details, windows, materials, rng, start, end, zone):
    """Fill inter-building holes with varied low and mid-rise urban fabric."""
    s = start + 5.0
    index = 0
    while s < end - 4.0:
        length = rng.uniform(8.0, 15.0)
        for side in (-1, 1):
            offset = rng.uniform(15.0, 19.5)
            depth = rng.uniform(8.5, 12.5)
            height = rng.uniform(7.0, 15.0) if zone == "port" else rng.uniform(10.0, 24.0)
            facade_name = (
                "factory-brick"
                if zone == "port" and (index + side) % 3
                else "dark-brick"
                if (index + side) % 4
                else "sandstone"
            )
            _route_box(
                batch,
                s,
                side * offset,
                height * 0.5,
                length,
                depth,
                height,
                materials[facade_name],
            )
            inner_d = side * (offset - depth * 0.5 - 0.035)
            bay_count = max(2, int(length / 2.8))
            for bay in range(bay_count):
                local_s = (bay + 0.5 - bay_count * 0.5) * length / bay_count
                style = index * 7 + bay * 3 + (1 if side > 0 else 0)
                # Shop widths, heights and colours intentionally do not repeat.
                panel = (materials["shop-red"], materials["shop-blue"], materials["shop-cream"])[style % 3]
                _route_box(details, s + local_s, inner_d, 3.25, length / bay_count * 0.76, 0.10, 0.52, panel)
                _route_box(
                    windows,
                    s + local_s,
                    inner_d,
                    1.75,
                    length / bay_count * (0.52 if style % 2 else 0.68),
                    0.06,
                    2.25,
                    materials["glass-dark" if style % 5 else "window-warm"],
                )
                if height > 10.0:
                    for floor_z in range(6, int(height - 1), 3):
                        if (style + floor_z) % 7 == 0:
                            continue
                        _route_box(
                            windows,
                            s + local_s,
                            inner_d,
                            float(floor_z),
                            length / bay_count * 0.48,
                            0.055,
                            1.35,
                            materials["window-cool" if style % 3 else "window-warm"],
                        )
            # Unequal parapets and rooftop services break the continuous top line.
            _route_box(
                details,
                s + length * 0.13,
                side * offset,
                height + 0.45,
                length * 0.47,
                depth * 0.60,
                0.9,
                materials["roof"],
            )
        s += length * 0.82
        index += 1


def _building(
    batch,
    windows,
    materials,
    rng,
    s,
    side,
    offset,
    length,
    depth,
    height,
    facade,
    window_style="mixed",
    base=0.0,
):
    if offset - depth * 0.5 < 10.5:
        raise ValueError("building intrudes into the protected road corridor")
    _route_box(batch, s, side * offset, base + height * 0.5, length, depth, height, facade)
    # A setback crown, parapet and service core break the regular box silhouette.
    if height > 18.0:
        crown_length = length * rng.uniform(0.48, 0.78)
        crown_depth = depth * rng.uniform(0.55, 0.78)
        crown_height = rng.uniform(2.2, 5.8)
        _route_box(
            batch,
            s + rng.uniform(-length * 0.10, length * 0.10),
            side * (offset + rng.uniform(-depth * 0.08, depth * 0.08)),
            base + height + crown_height * 0.5,
            crown_length,
            crown_depth,
            crown_height,
            materials["roof"],
        )
    inner_d = side * (offset - depth * 0.5 - 0.035)
    floor_height = 3.15 if height < 34 else 3.35
    floor_count = max(1, int((height - 3.0) / floor_height))
    bay_width = 2.35 if length < 22 else 2.75
    bay_count = max(2, int((length - 1.2) / bay_width))
    actual_bay = (length - 1.1) / bay_count
    curtain_wall = window_style == "cool" and height > 30.0
    if curtain_wall:
        # Long vertical bays, alternating shadowed and occupied strips, prevent
        # glass towers from reading as a wall of identical square lamps.
        for bay in range(bay_count):
            code = bay * 11 + int(s) + (5 if side < 0 else 0)
            local_s = (bay + 0.5 - bay_count * 0.5) * actual_bay
            material = (
                materials["glass-dark"]
                if code % 5 in (0, 1)
                else materials["window-cool"]
                if code % 5 in (2, 3)
                else materials["window-neutral"]
            )
            _route_box(
                windows,
                s + local_s,
                inner_d,
                base + height * 0.52,
                actual_bay * 0.72,
                0.055,
                height - 4.3,
                material,
            )
            _route_box(
                windows,
                s + local_s + actual_bay * 0.39,
                inner_d - side * 0.06,
                base + height * 0.52,
                0.09,
                0.11,
                height - 3.9,
                materials["black-metal"],
            )
        for floor in range(1, floor_count):
            z = base + 2.6 + floor * floor_height
            _route_box(
                windows,
                s,
                inner_d - side * 0.045,
                z,
                length * 0.94,
                0.08,
                0.075 if floor % 3 else 0.16,
                materials["black-metal"],
            )
    for floor in range(0 if curtain_wall else floor_count):
        z = base + 2.6 + floor * floor_height
        if z + 0.9 > base + height:
            break
        for bay in range(bay_count):
            code = floor * 17 + bay * 11 + int(s) + (5 if side < 0 else 0)
            if code % 9 in (0, 1):
                continue
            local_s = (bay + 0.5 - bay_count * 0.5) * actual_bay
            pane_length = actual_bay * (0.62 if code % 5 else 0.78)
            pane_height = min(1.75, floor_height * 0.55)
            if window_style == "warm":
                material = materials["window-warm"] if code % 6 else materials["glass-dark"]
            elif window_style == "cool":
                material = materials["window-cool"] if code % 5 else materials["glass-dark"]
            else:
                material = (
                    materials["window-warm"]
                    if code % 8 in (2, 3)
                    else materials["window-cool"]
                    if code % 8 in (4, 5)
                    else materials["window-neutral"]
                    if code % 8 == 6
                    else materials["glass-dark"]
                )
            _route_box(windows, s + local_s, inner_d, z, pane_length, 0.06, pane_height, material)
            # Mullions and slab edges establish real floor scale at tracking height.
            if code % 4 == 0:
                _route_box(
                    windows,
                    s + local_s,
                    inner_d - side * 0.045,
                    z,
                    0.045,
                    0.07,
                    pane_height,
                    materials["black-metal"],
                )
        if floor and floor % 3 == 0:
            _route_box(
                windows,
                s,
                inner_d - side * 0.06,
                z - floor_height * 0.54,
                length * 0.94,
                0.09,
                0.11,
                materials["black-metal"],
            )
    # Continuous piers and a recessed lower facade keep the lit windows from
    # reading as a texture grid on a plain cuboid.
    for pier in range(1, max(2, bay_count // 3)):
        local_s = (pier / max(2, bay_count // 3) - 0.5) * length * 0.86
        _route_box(
            windows,
            s + local_s,
            inner_d - side * 0.075,
            base + height * 0.48,
            0.16,
            0.11,
            height * 0.87,
            materials["black-metal"],
        )
    _route_box(
        windows,
        s,
        inner_d - side * 0.10,
        base + min(3.7, height * 0.18),
        length * 0.91,
        0.16,
        0.18,
        materials["concrete-light"],
    )


def _port_district(batch, details, windows, materials, rng):
    warehouses = [
        (24, 1, 16.0, 34.0, 9.0, 10.5, "factory-brick"),
        (66, -1, 15.5, 46.0, 10.0, 12.0, "dark-brick"),
        (112, 1, 17.5, 38.0, 11.0, 14.0, "factory-brick"),
        (162, -1, 16.5, 44.0, 10.5, 11.5, "sandstone"),
        (196, 1, 18.0, 23.0, 12.0, 16.0, "dark-brick"),
    ]
    for s, side, offset, length, depth, height, material in warehouses:
        _building(
            batch,
            windows,
            materials,
            rng,
            s,
            side,
            offset,
            length,
            depth,
            height,
            materials[material],
            "warm",
        )
        # Deep loading canopies are road-side but stay beyond the protected edge.
        _route_box(
            details,
            s,
            side * 10.85,
            4.15,
            length * 0.52,
            1.6,
            0.28,
            materials["black-metal"],
        )

    container_materials = (
        materials["container-red"],
        materials["container-blue"],
        materials["container-ochre"],
    )
    for index, s in enumerate(range(12, 205, 13)):
        side = 1 if index % 4 != 1 else -1
        d = side * (25.0 + 3.0 * (index % 3))
        levels = 1 + int(index % 5 == 0)
        for level in range(levels):
            _route_box(
                details,
                s + (level % 2) * 1.2,
                d,
                1.45 + level * 2.9,
                11.8,
                2.45,
                2.75,
                container_materials[(index + level) % len(container_materials)],
            )

    # Two silhouetted dock cranes create a recognisable waterfront horizon.
    for s in (52.0, 148.0):
        side = 1
        d = 37.0
        _route_tube(details, s, d, 0.0, s, d, 24.0, 0.42, materials["container-ochre"], 8)
        _route_tube(details, s, d, 23.5, s + 17.0, d - 2.0, 28.0, 0.32, materials["container-ochre"], 8)
        _route_tube(details, s, d, 22.0, s - 4.0, d, 0.0, 0.24, materials["black-metal"], 7)
        _route_tube(details, s, d, 15.0, s + 12.0, d - 1.4, 0.0, 0.20, materials["black-metal"], 7)

    # Dense pipe racks, tanks and stacks close the port horizon behind the
    # containers.  Their open frames retain depth instead of becoming another
    # row of cuboid warehouses.
    for rack_start in (8.0, 84.0, 164.0):
        for side in (-1, 1):
            d = side * 32.0
            _truss_span(details, materials, rack_start, min(208.0, rack_start + 44.0), d, 6.5, 10.0)
            for s in (rack_start, rack_start + 22.0, min(208.0, rack_start + 44.0)):
                for lateral in (-2.2, 2.2):
                    _route_tube(
                        details,
                        s,
                        d + lateral,
                        0.0,
                        s,
                        d + lateral,
                        10.0,
                        0.15,
                        materials["black-metal"],
                        7,
                    )
    for index, s in enumerate((18.0, 42.0, 92.0, 128.0, 178.0, 202.0)):
        side = -1 if index % 3 == 0 else 1
        d = side * (44.0 + 5.0 * (index % 2))
        radius = 2.2 + 0.45 * (index % 3)
        height = 5.0 + 1.4 * (index % 3)
        x, y, _ = route.frame(s, d)
        details.tube((x, y, 0.0), (x, y, height), radius, materials["concrete-light"], 16)
        details.tube((x, y, height), (x, y, height + 0.9), radius * 0.72, materials["metal"], 16, 0.10)
    for index, s in enumerate((30.0, 70.0, 116.0, 156.0, 198.0)):
        d = (-1 if index % 2 else 1) * 61.0
        height = 24.0 + 6.0 * (index % 3)
        _route_tube(details, s, d, 0.0, s, d, height, 0.62, materials["silhouette"], 10,)
        for z in (height * 0.38, height * 0.68):
            _route_tube(details, s - 3.2, d, z, s + 3.2, d, z, 0.10, materials["black-metal"], 7)
    _continuous_streetwall(batch, details, windows, materials, rng, 2.0, 208.0, "port")


def _elevated_district(batch, details, windows, materials, rng):
    specs = [
        (224, -1, 17, 19, 10, 27, "dark-brick", "mixed"),
        (247, 1, 19, 27, 13, 42, "sandstone", "warm"),
        (277, -1, 18, 24, 11, 35, "concrete", "cool"),
        (308, 1, 17, 31, 12, 51, "dark-brick", "mixed"),
        (341, -1, 20, 29, 15, 44, "sandstone", "warm"),
        (372, 1, 18, 25, 12, 32, "concrete-light", "cool"),
    ]
    for spec in specs:
        s, side, offset, length, depth, height, facade, window_style = spec
        _building(
            batch,
            windows,
            materials,
            rng,
            s,
            side,
            offset,
            length,
            depth,
            height,
            materials[facade],
            window_style,
        )
    # Elevated transit viaduct.  Piers stay outside ±7 m; crossheads clear 6.2 m.
    for s in (236.0, 276.0, 316.0, 356.0):
        for side in (-1, 1):
            _route_box(details, s, side * 8.2, 3.1, 1.25, 1.1, 6.2, materials["concrete"])
        _route_box(details, s, 0.0, 7.25, 1.4, 19.0, 1.45, materials["concrete-light"])
    for s in (256.0, 296.0, 336.0):
        _route_box(details, s, 0.0, 8.1, 38.0, 17.5, 0.60, materials["concrete"])
    # Side trusses and repeated diagonal webs turn the slab into a legible
    # metropolitan bridge with foreground, middle and skyline layers.
    for d in (-8.35, 8.35):
        _truss_span(details, materials, 214.0, 382.0, d, 8.45, 11.45)
    for s in range(218, 383, 12):
        _route_tube(details, float(s), -8.35, 11.45, float(s), 8.35, 11.45, 0.09, materials["black-metal"], 7)
    # Irregular service blocks under and behind the elevated line hide the
    # empty gaps between the primary towers.
    _continuous_streetwall(batch, details, windows, materials, rng, 214.0, 382.0, "city")


def _gallery(batch, details, windows, materials, rng):
    # Side walls and roof form alternating enclosed and open bays.  All inner
    # faces align with ±7 m and every overhead underside is above 6.2 m.
    for bay, start in enumerate(range(386, 596, 14)):
        # Stop the final wall a few centimetres before the straight-to-curve
        # transition so its tangent box cannot shave the protected corridor.
        end = min(595.90, start + 14.0)
        length = end - start
        centre = (start + end) * 0.5
        closed = bay % 3 != 1
        if closed:
            for side in (-1, 1):
                wall_material = materials["dark-brick"] if bay % 2 else materials["concrete"]
                _route_box(
                    batch,
                    centre,
                    side * 7.32,
                    3.05,
                    length + 0.12,
                    0.64,
                    6.10,
                    wall_material,
                )
                # Recessed service windows break the tunnel-wall flatness.
                for local in (-4.0, 0.0, 4.0):
                    if abs(local) < length * 0.45:
                        _route_box(
                            windows,
                            centre + local,
                            side * 7.001,
                            3.35,
                            2.1,
                            0.002,
                            1.15,
                            materials["glass-dark"] if (bay + int(local)) % 3 else materials["window-warm"],
                        )
        _route_box(
            details,
            centre,
            0.0,
            6.78,
            length + 0.18,
            15.0,
            0.34,
            materials["black-metal"] if bay % 2 else materials["concrete"],
        )
        for side in (-1, 1):
            _route_box(
                details,
                centre,
                side * 5.0,
                6.57,
                length * 0.80,
                0.16,
                0.08,
                materials["lamp-cool" if bay % 2 else "lamp-warm"],
            )
    for s in (400.0, 442.0, 484.0, 526.0, 568.0):
        for side in (-1, 1):
            _route_box(details, s, side * 8.05, 3.15, 1.1, 1.0, 6.3, materials["concrete"])
        _route_box(details, s, 0.0, 6.58, 1.0, 16.6, 0.44, materials["concrete-light"])
    _continuous_streetwall(batch, details, windows, materials, rng, 390.0, 593.0, "port")
    for d in (-9.2, 9.2):
        _truss_span(details, materials, 390.0, 593.0, d, 6.9, 8.0)


def _downtown(batch, details, windows, materials, rng):
    # The main photographed side is negative d.  Buildings there sit closer
    # and carry large, readable facade divisions without entering the road.
    specs = [
        (606, -1, 17.0, 18.0, 12.0, 31.0, "sandstone", "warm"),
        (626, 1, 20.0, 28.0, 15.0, 55.0, "glass", "cool"),
        (650, -1, 18.0, 25.0, 14.0, 43.0, "dark-brick", "mixed"),
        (678, 1, 17.5, 22.0, 12.0, 38.0, "sandstone", "warm"),
        (703, -1, 18.5, 31.0, 15.0, 58.0, "glass", "cool"),
        (733, 1, 19.0, 27.0, 14.0, 46.0, "dark-brick", "mixed"),
        (758, -1, 17.0, 20.0, 11.0, 34.0, "concrete-light", "warm"),
    ]
    for spec in specs:
        s, side, offset, length, depth, height, facade, window_style = spec
        _building(
            batch,
            windows,
            materials,
            rng,
            s,
            side,
            offset,
            length,
            depth,
            height,
            materials[facade],
            window_style,
        )
        # Ground-level shop bays supply reflected colour near the wet road.
        inner_d = side * (offset - depth * 0.5 - 0.07)
        for local in (-length * 0.27, 0.0, length * 0.27):
            sign_material = (
                materials["neon-cyan"]
                if int(s + local) % 3 == 0
                else materials["neon-magenta"]
                if int(s + local) % 3 == 1
                else materials["neon-amber"]
            )
            _route_box(details, s + local, inner_d, 4.15, min(5.0, length * 0.23), 0.12, 0.72, sign_material)
            _route_box(windows, s + local, inner_d, 2.15, min(4.6, length * 0.22), 0.08, 2.65, materials["glass-dark"])
        # A projected rain canopy and unequal fins create real storefront
        # depth on the negative-d tracking side without approaching ±7 m.
        canopy_d = side * (offset - depth * 0.5 - 0.72)
        _route_box(
            details,
            s + length * 0.04,
            canopy_d,
            3.55,
            length * 0.68,
            1.30,
            0.16,
            materials["black-metal"],
        )
        for local in (-length * 0.32, length * 0.34):
            _route_box(
                details,
                s + local,
                side * (offset - depth * 0.5 - 0.18),
                3.1,
                0.22,
                0.34,
                5.9,
                materials["sandstone" if int(s) % 2 else "black-metal"],
            )
    _continuous_streetwall(batch, details, windows, materials, rng, 599.0, 769.0, "city")

    # Fire escapes and a glazed pedestrian bridge provide overlapping steel
    # silhouettes at the principal negative-d tracking side.
    for s, facade_d in ((648.0, -10.7), (702.0, -10.95), (756.0, -10.65)):
        for level in (7.0, 12.0, 17.0):
            _route_box(details, s, facade_d + 0.48, level, 4.8, 0.82, 0.12, materials["black-metal"])
            for offset in (-2.1, 0.0, 2.1):
                _route_tube(details, s + offset, facade_d + 0.10, level, s + offset, facade_d + 0.88, level + 1.0, 0.035, materials["black-metal"], 6)
        _route_tube(details, s - 2.0, facade_d + 0.75, 7.0, s + 2.0, facade_d + 0.75, 12.0, 0.055, materials["black-metal"], 6)
    bridge_s = 688.0
    _route_box(details, bridge_s, 0.0, 14.2, 4.2, 24.0, 1.8, materials["glass-dark"])
    for d in (-11.8, -5.9, 0.0, 5.9, 11.8):
        _route_tube(details, bridge_s - 2.0, d, 13.25, bridge_s + 2.0, d, 15.15, 0.07, materials["black-metal"], 7)
    for s_edge in (bridge_s - 2.1, bridge_s + 2.1):
        _route_tube(details, s_edge, -12.0, 13.25, s_edge, 12.0, 13.25, 0.10, materials["black-metal"], 7)
        _route_tube(details, s_edge, -12.0, 15.15, s_edge, 12.0, 15.15, 0.10, materials["black-metal"], 7)


def _distant_skyline(batch, windows, materials, rng):
    # Sparse, varied masses behind every district provide parallax depth.  The
    # large offsets keep silhouettes visible without crowding the route.
    skyline_count = 86
    for index in range(skyline_count):
        s = 4.0 + index * ROUTE_LENGTH / skyline_count + rng.uniform(-2.8, 2.8)
        side = -1 if index % 2 else 1
        offset = rng.uniform(43.0, 84.0)
        length = rng.uniform(12.0, 29.0)
        depth = rng.uniform(10.0, 20.0)
        height = rng.uniform(18.0, 76.0)
        material = materials[
            "glass-dark" if index % 5 in (0, 1) else "concrete" if index % 5 in (2, 3) else "dark-brick"
        ]
        _route_box(batch, s, side * offset, height * 0.5, length, depth, height, material)
        if index % 3 == 0:
            annex_height = height * rng.uniform(0.24, 0.54)
            _route_box(
                batch,
                s + length * rng.choice((-0.42, 0.40)),
                side * (offset - depth * 0.18),
                annex_height * 0.5,
                length * rng.uniform(0.35, 0.62),
                depth * rng.uniform(0.68, 0.96),
                annex_height,
                materials["silhouette" if index % 2 else "dark-brick"],
            )
        # Lit floor bands are irregular and coarse at this distance.
        inner_d = side * (offset - depth * 0.5 - 0.04)
        floor_count = max(2, int(height / 8.5))
        for floor in range(1, floor_count):
            if (floor * 7 + index * 3) % 5 == 0:
                continue
            _route_box(
                windows,
                s + rng.uniform(-length * 0.12, length * 0.12),
                inner_d,
                floor * height / floor_count,
                length * rng.uniform(0.35, 0.75),
                0.06,
                0.18,
                materials["window-warm" if (index + floor) % 4 == 0 else "window-cool"],
            )
        if index % 4 == 0:
            mast_height = height + rng.uniform(5.0, 12.0)
            _route_tube(
                batch,
                s,
                side * offset,
                height,
                s,
                side * offset,
                mast_height,
                0.10,
                materials["black-metal"],
                7,
            )
        if index % 9 == 0:
            # Water towers and service gantries read as industry rather than a
            # second regular office skyline.
            tower_d = side * (offset + depth * 0.20)
            for local_s in (-2.3, 2.3):
                _route_tube(batch, s + local_s, tower_d, height, s + local_s, tower_d, height + 5.4, 0.10, materials["silhouette"], 7)
            _route_box(batch, s, tower_d, height + 5.2, 5.5, 4.2, 2.8, materials["silhouette"])


def _point_light(collection, name, s, d, z, power, color, radius=0.65):
    x, y, _ = route.frame(s, d)
    data = bpy.data.lights.new(PREFIX + name, "POINT")
    data.energy = power
    data.color = color
    data.shadow_soft_size = radius
    obj = bpy.data.objects.new(PREFIX + name, data)
    collection.objects.link(obj)
    obj.location = (x, y, z)
    obj["city_practical"] = True
    return obj


def _spot_light(collection, name, s, d, z, power, color, radius=0.48):
    x, y, yaw = route.frame(s, d)
    data = bpy.data.lights.new(PREFIX + name, "SPOT")
    data.energy = power
    data.color = color
    data.shadow_soft_size = radius
    data.spot_size = math.radians(104.0)
    data.spot_blend = 0.58
    obj = bpy.data.objects.new(PREFIX + name, data)
    collection.objects.link(obj)
    obj.location = (x, y, z)
    obj.rotation_euler = (0.0, 0.0, yaw)
    obj["city_practical"] = True
    return obj


def _area_light(collection, name, s, d, z, power, color, size, yaw_adjust=0.0):
    x, y, yaw = route.frame(s, d)
    data = bpy.data.lights.new(PREFIX + name, "AREA")
    data.energy = power
    data.color = color
    data.shape = "RECTANGLE"
    data.size = size
    data.size_y = size * 0.38
    obj = bpy.data.objects.new(PREFIX + name, data)
    collection.objects.link(obj)
    obj.location = (x, y, z)
    obj.rotation_euler = (0.0, 0.0, yaw + yaw_adjust)
    # Local -Z points down after no X/Y rotation, which is the desired road wash.
    obj["city_practical"] = True
    return obj


def _streetlights(batch, collection, materials):
    light_count = 0
    samples = []
    s = 8.0
    while s < ROUTE_LENGTH:
        if not 386.0 <= s < 596.0:
            samples.append(s)
        s += 18.0
    for index, s in enumerate(samples):
        side = -1 if index % 2 else 1
        pole_d = side * 8.15
        head_d = side * 5.95
        _route_tube(batch, s, pole_d, 0.0, s, pole_d, 6.85, 0.075, materials["black-metal"], 9,)
        _route_tube(batch, s, pole_d, 6.85, s, head_d, 6.85, 0.065, materials["black-metal"], 9,)
        _route_box(batch, s, head_d, 6.72, 0.62, 0.34, 0.16, materials["lamp-warm" if s < 386 else "lamp-cool"])
        warm = s < 210.0 or 596.0 <= s < 675.0
        _spot_light(
            collection,
            f"street practical {index:02d}",
            s,
            head_d,
            6.52,
            1080.0 if warm else 1180.0,
            (1.0, 0.46, 0.20) if warm else (0.49, 0.69, 1.0),
            0.62,
        )
        light_count += 1
    # Alternating ceiling pools produce the gallery's light/dark rhythm.
    for index, s in enumerate(range(394, 596, 14)):
        warm = index % 2 == 0
        _area_light(
            collection,
            f"gallery wash {index:02d}",
            float(s),
            0.0,
            6.48,
            820.0 if warm else 960.0,
            (1.0, 0.40, 0.16) if warm else (0.44, 0.63, 1.0),
            6.5,
        )
        light_count += 1
    return light_count


def _street_furniture(batch, collection, materials):
    """Signals, shelters, bollards and irregular low street practicals."""
    added_lights = 0
    for signal_index, s in enumerate((202.0, 382.0, 592.0, 768.0)):
        for side in (-1, 1):
            pole_d = side * 7.78
            head_d = side * 7.40
            _route_tube(batch, s, pole_d, 0.0, s, pole_d, 4.8, 0.065, materials["black-metal"], 8)
            _route_tube(batch, s, pole_d, 4.65, s, head_d, 4.65, 0.055, materials["black-metal"], 8)
            _route_box(batch, s, head_d, 4.05, 0.46, 0.22, 1.46, materials["black-metal"])
            active = (signal_index + (1 if side > 0 else 0)) % 3
            for lamp_index, z in enumerate((4.47, 4.05, 3.63)):
                material = (
                    materials["signal-red"]
                    if lamp_index == 0 and active == 0
                    else materials["signal-amber"]
                    if lamp_index == 1 and active == 1
                    else materials["signal-green"]
                    if lamp_index == 2 and active == 2
                    else materials["glass-dark"]
                )
                _route_box(batch, s - 0.245, head_d, z, 0.055, 0.24, 0.24, material)

    practical_positions = (18.0, 57.0, 94.0, 137.0, 180.0, 231.0, 274.0, 323.0, 363.0, 610.0, 637.0, 669.0, 699.0, 728.0, 756.0)
    for index, s in enumerate(practical_positions):
        side = -1 if index % 3 else 1
        pole_d = side * (7.65 + 0.18 * (index % 2))
        _route_tube(batch, s, pole_d, 0.0, s, pole_d, 3.55, 0.045, materials["black-metal"], 8)
        _route_box(batch, s, side * 7.34, 3.48, 0.34, 0.24, 0.20, materials["lamp-warm" if index % 4 else "lamp-cool"])
        _point_light(
            collection,
            f"low street practical {index:02d}",
            s,
            side * 7.38,
            3.35,
            165.0 if index % 4 else 205.0,
            (1.0, 0.38, 0.16) if index % 4 else (0.34, 0.58, 1.0),
            0.42,
        )
        added_lights += 1

    for shelter_index, (s, side) in enumerate(((78.0, -1), (258.0, 1), (622.0, -1), (724.0, 1))):
        d = side * 8.65
        _route_box(batch, s, d, 1.38, 4.8, 0.08, 2.65, materials["glass-dark"])
        _route_box(batch, s, side * 8.08, 2.78, 5.2, 1.35, 0.14, materials["black-metal"])
        for local in (-2.3, 2.3):
            _route_tube(batch, s + local, side * 8.62, 0.0, s + local, side * 8.62, 2.80, 0.045, materials["black-metal"], 8)
        _route_box(batch, s + 1.1, side * 8.55, 1.45, 1.20, 0.12, 1.55, materials["neon-cyan" if shelter_index % 2 else "neon-amber"])

    for s in range(6, 770, 12):
        side = -1 if (s // 12) % 2 else 1
        _route_box(batch, float(s), side * 7.48, 0.34, 0.16, 0.16, 0.68, materials["black-metal"])
    return added_lights


def _sign_text(collection, materials, text, s, side, d, z, size, material_name):
    x, y, yaw = route.frame(s, side * d)
    curve = bpy.data.curves.new(PREFIX + "sign " + text, "FONT")
    curve.body = text
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = size
    curve.extrude = 0.015
    curve.bevel_depth = 0.006
    curve.resolution_u = 2
    curve.bevel_resolution = 1
    curve.materials.append(materials[material_name])
    obj = bpy.data.objects.new(PREFIX + "sign " + text, curve)
    collection.objects.link(obj)
    obj.location = (x, y, z)
    # Built-in Bfont lies in local XY.  This puts it on a vertical facade and
    # faces it toward the road on either side without loading a system font.
    obj.rotation_euler = (
        math.pi * 0.5,
        0.0,
        yaw if side > 0 else yaw + math.pi,
    )
    obj["uses_builtin_bfont"] = True
    return obj


def _commercial_signs(batch, collection, materials):
    signs = [
        (28.0, 1, 10.95, 5.70, "DOCK 8", 0.60, "neon-amber"),
        (104.0, -1, 10.95, 6.35, "NIGHT FREIGHT", 0.42, "neon-white"),
        (238.0, -1, 10.95, 5.85, "ARCADE", 0.58, "neon-magenta"),
        (332.0, 1, 10.95, 7.30, "METRO EAST", 0.48, "neon-cyan"),
        (614.0, -1, 10.95, 6.15, "NORTH QUAY", 0.54, "neon-cyan"),
        (641.0, 1, 10.95, 9.30, "METRO", 0.72, "neon-magenta"),
        (664.0, -1, 10.95, 5.70, "NIGHT MARKET", 0.48, "neon-amber"),
        (693.0, 1, 10.95, 8.10, "RIVERLINE", 0.55, "neon-white"),
        (719.0, -1, 10.95, 7.25, "HOTEL", 0.82, "neon-magenta"),
        (744.0, 1, 10.95, 5.65, "GARAGE", 0.64, "neon-cyan"),
        (760.0, -1, 10.95, 10.20, "24H DINER", 0.50, "neon-amber"),
    ]
    for sign_index, (s, side, d, z, text, size, material_name) in enumerate(signs):
        panel_length = max(5.8, len(text) * size * 0.72)
        _route_box(
            batch,
            s,
            side * (d + 0.08),
            z,
            panel_length,
            0.18,
            size * 1.75,
            materials["black-metal"],
        )
        _sign_text(collection, materials, text, s, side, d - 0.025, z, size, material_name)
        # Simple raised identity marks remain real geometry when the caller
        # replaces the panel shader or interior texture.
        icon_s = s - panel_length * 0.38
        icon_d = side * (d - 0.11)
        icon_material = materials[material_name]
        if sign_index % 3 == 0:
            _route_box(batch, icon_s, icon_d, z, 0.18, 0.10, size * 0.92, icon_material)
            _route_box(batch, icon_s + size * 0.34, icon_d, z, 0.18, 0.10, size * 0.62, icon_material)
        elif sign_index % 3 == 1:
            _route_tube(batch, icon_s - size * 0.28, icon_d, z - size * 0.34, icon_s + size * 0.28, icon_d, z + size * 0.34, 0.055, icon_material, 7)
            _route_tube(batch, icon_s - size * 0.28, icon_d, z + size * 0.34, icon_s + size * 0.28, icon_d, z - size * 0.34, 0.055, icon_material, 7)
        else:
            for stripe in (-1, 0, 1):
                _route_box(batch, icon_s + stripe * size * 0.24, icon_d, z, 0.10, 0.10, size * (0.62 + 0.16 * abs(stripe)), icon_material)
    # A few low-power colour sources put the sign hues into wet-road reflections.
    for index, (s, side, color) in enumerate(
        (
            (614.0, -1, (0.05, 0.58, 0.75)),
            (664.0, -1, (1.0, 0.30, 0.10)),
            (719.0, -1, (0.95, 0.08, 0.40)),
            (744.0, 1, (0.05, 0.58, 0.75)),
        )
    ):
        _point_light(
            collection,
            f"sign bounce {index:02d}",
            s,
            side * 9.4,
            4.3,
            320.0,
            color,
            1.15,
        )
    # Storefront fill is deliberately weak; it exposes facade depth while the
    # street and sign units remain the visible motivation.
    for index, s in enumerate((606.0, 631.0, 656.0, 683.0, 711.0, 740.0)):
        side = -1 if index % 3 != 1 else 1
        _point_light(
            collection,
            f"shop spill {index:02d}",
            s,
            side * 9.6,
            3.0,
            480.0,
            (1.0, 0.30, 0.12) if index % 2 == 0 else (0.18, 0.40, 1.0),
            1.15,
        )
    return len(signs), 10


def make(asset_dir: Path):
    """Build the complete static night city and return lightweight statistics.

    The function is intentionally idempotent for a fresh production scene.  If
    a collection with the same name already exists, new data is added to it;
    callers rebuilding a scene should delete the old collection first.
    """
    asset_dir = Path(asset_dir)
    collection = _collection()
    materials = _materials(asset_dir)
    rng = random.Random(SEED)

    shell = _Batch(collection)
    details = _Batch(collection)
    windows = _Batch(collection)
    street = _Batch(collection)

    _district_ground(street, materials)
    _sidewalks(street, materials)
    _guardrails(street, materials)
    _port_district(shell, details, windows, materials, rng)
    _elevated_district(shell, details, windows, materials, rng)
    _gallery(shell, details, windows, materials, rng)
    _downtown(shell, details, windows, materials, rng)
    _distant_skyline(shell, windows, materials, rng)
    light_count = _streetlights(street, collection, materials)
    light_count += _street_furniture(details, collection, materials)
    sign_count, sign_light_count = _commercial_signs(details, collection, materials)

    objects = [
        street.finish("guard rails, paving and lamp hardware", 0.018),
        shell.finish("architectural shells", 0.045),
        details.finish("architectural detail and signs", 0.018),
        windows.finish("window and practical surfaces", 0.004),
    ]
    objects = [obj for obj in objects if obj is not None]
    face_count = sum(len(obj.data.polygons) for obj in objects)
    vertex_count = sum(len(obj.data.vertices) for obj in objects)
    for obj in objects:
        obj["road_inner_clearance_m"] = ROAD_EDGE
        obj["minimum_overhead_m"] = MIN_OVERHEAD
    collection["road_inner_clearance_m"] = ROAD_EDGE
    collection["minimum_overhead_m"] = MIN_OVERHEAD
    collection["route_length_m"] = ROUTE_LENGTH
    collection["city_seed"] = SEED
    return {
        "collection": collection.name,
        "mesh_objects": len(objects),
        "font_objects": sign_count,
        "lights": light_count + sign_light_count,
        "faces": face_count,
        "vertices": vertex_count,
        "road_inner_clearance_m": ROAD_EDGE,
        "minimum_overhead_m": MIN_OVERHEAD,
    }

