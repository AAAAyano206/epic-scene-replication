"""CC0 crew-cab pickup adapter for the Switchyard vehicle interface.

Coordinates follow Switchyard: +X is vehicle right, +Y is forward, +Z is up.
The upstream Tevy model faces -Y, so its cloned root is rotated 180 degrees.
"""

from __future__ import annotations

from pathlib import Path
import math

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[3]
SOURCE = Path(__file__).with_name("pickup-legacy.glb" if bpy.app.version < (5, 0, 0) else "pickup.glb")
TARGET_DIMENSIONS_M = (2.17, 5.70, 2.03)
# Measured mesh bounds. The catalogue height excludes a few raised trim parts,
# so the adapter uses the decoded GLB bound for reproducible physical scale.
SOURCE_DIMENSIONS_M = (2.21, 5.30, 1.9796)
WHEELBASE_M = 3.20 * TARGET_DIMENSIONS_M[1] / SOURCE_DIMENSIONS_M[1]
WHEEL_RADIUS_M = 0.39 * TARGET_DIMENSIONS_M[2] / SOURCE_DIMENSIONS_M[2]
CG_LOCAL_M = (0.0, 0.05, 0.84)
TOW_LEFT_LOCAL_M = (-0.67, -2.88, 0.55)
TOW_RIGHT_LOCAL_M = (0.67, -2.88, 0.55)

_template = None


def _load(base):
    global _template
    if _template is not None:
        return _template
    if not SOURCE.is_file():
        raise FileNotFoundError(SOURCE)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(SOURCE), import_pack_images=True, merge_vertices=False)
    imported = [obj for obj in bpy.data.objects if obj not in before]
    root = next((obj for obj in imported if obj.name == "pickup-truck"), None)
    if root is None:
        raise RuntimeError("CC0 pickup source is missing its pickup-truck root")
    descendants = set(root.children_recursive)
    objects = [root] + [obj for obj in imported if obj in descendants]
    base._configure_source_materials(objects)
    repaired = set()
    for obj in objects:
        if obj.type != "MESH":
            continue
        for material in obj.data.materials:
            if not material or material in repaired or "tire" not in material.name.lower():
                continue
            repaired.add(material)
            material.use_nodes = True
            nodes = material.node_tree.nodes
            links = material.node_tree.links
            bsdf = nodes.get("Principled BSDF")
            if bsdf is None:
                continue
            normal = bsdf.inputs["Normal"]
            for link in list(normal.links):
                links.remove(link)
            for node in list(nodes):
                if node.type == "TEX_IMAGE" and node.image and "tire_normal" in node.image.name.lower():
                    nodes.remove(node)
            noise = nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = 82.0
            noise.inputs["Detail"].default_value = 2.0
            noise.inputs["Roughness"].default_value = 0.68
            bump = nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.21
            bump.inputs["Distance"].default_value = 0.025
            links.new(noise.outputs["Fac"], bump.inputs["Height"])
            links.new(bump.outputs["Normal"], normal)
    for obj in imported:
        obj.hide_render = True
        obj.hide_viewport = True
    _template = root, objects, imported
    return _template


def _clone(base, prefix, collection):
    source_root, objects, _ = _load(base)
    mapping = {}
    for source in objects:
        clone = source.copy()
        clone.name = f"{prefix}.{source.name}"
        clone.hide_render = False
        clone.hide_viewport = False
        if source.data is not None:
            clone.data = source.data
        clone["source_part"] = source.name
        collection.objects.link(clone)
        mapping[source] = clone
    for source, clone in mapping.items():
        clone.parent = mapping.get(source.parent)
        clone.matrix_parent_inverse.identity()
        for constraint in clone.constraints:
            if hasattr(constraint, "target") and constraint.target in mapping:
                constraint.target = mapping[constraint.target]
        for modifier in clone.modifiers:
            if hasattr(modifier, "object") and modifier.object in mapping:
                modifier.object = mapping[modifier.object]
    return mapping[source_root], list(mapping.values())


def _repaint(base, obj, color, prefix):
    if obj.type != "MESH":
        return
    slots = [
        index for index, material in enumerate(obj.data.materials)
        if material and material.name.split(".")[0] in {"paint", "paint_body"}
    ]
    if not slots:
        return
    material = base._material(f"{prefix}.paint", color, metal=0.72, rough=0.18)
    for index in slots:
        obj.material_slots[index].link = "OBJECT"
        obj.material_slots[index].material = material


def _automotive_glass(prefix):
    material = bpy.data.materials.new(f"{prefix}.automotive-glass")
    material.diffuse_color = (0.018, 0.032, 0.045, 0.24)
    material.use_nodes = True
    node = material.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value = (0.018, 0.032, 0.045, 1.0)
    node.inputs["Roughness"].default_value = 0.045
    node.inputs["Metallic"].default_value = 0.0
    node.inputs["Transmission Weight"].default_value = 0.76
    node.inputs["IOR"].default_value = 1.47
    node.inputs["Alpha"].default_value = 0.30
    material.surface_render_method = "DITHERED"
    return material


def _cylinder(name, parent, location, radius, depth, material, collection, rotation=(0, 0, 0), vertices=20):
    bpy.ops.mesh.primitive_cylinder_add(vertices=vertices, radius=radius, depth=depth)
    obj = bpy.context.object
    obj.name = name
    obj.parent = parent
    obj.location = location
    obj.rotation_euler = rotation
    obj.data.materials.append(material)
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)
    return obj


def _arch(name, parent, x, y, z, radius, material, collection):
    curve = bpy.data.curves.new(name, "CURVE")
    curve.dimensions = "3D"
    curve.resolution_u = 2
    curve.bevel_depth = 0.036
    curve.bevel_resolution = 3
    spline = curve.splines.new("POLY")
    steps = 18
    spline.points.add(steps)
    for index in range(steps + 1):
        angle = math.radians(12 + index * 156 / steps)
        spline.points[index].co = (x, y + radius * math.cos(angle), z + radius * math.sin(angle), 1)
    obj = bpy.data.objects.new(name, curve)
    collection.objects.link(obj)
    obj.parent = parent
    curve.materials.append(material)
    return obj


def _details(base, motion, wheels, prefix, collection):
    black = base._material(f"{prefix}.widebody-black", (0.004, 0.005, 0.006, 1), metal=0.28, rough=0.34)
    metal = base._material(f"{prefix}.machined", (0.26, 0.29, 0.31, 1), metal=0.88, rough=0.19)
    rubber = base._material(f"{prefix}.tread", (0.003, 0.004, 0.0045, 1), rough=0.69)
    amber = base._material(
        f"{prefix}.amber", (0.23, 0.055, 0.002, 1), rough=0.18,
        emission=(1.0, 0.18, 0.005, 1), strength=2.2,
    )
    white = base._material(
        f"{prefix}.drl", (0.54, 0.72, 0.94, 1), rough=0.12,
        emission=(0.65, 0.82, 1.0, 1), strength=4.0,
    )

    # Layered front face: deep grille, six slats, DRL blades and a lower skid plate.
    base._box(f"{prefix}.grille-depth", motion, (0, 2.865, 0.98), (0.65, 0.035, 0.27), black, collection)
    for row in range(6):
        base._box(
            f"{prefix}.grille-slat-{row}", motion,
            (0, 2.905, 0.78 + row * 0.08), (0.63, 0.022, 0.014), metal, collection,
        )
    for side in (-1, 1):
        base._box(
            f"{prefix}.drl-{side}", motion, (0.76 * side, 2.895, 1.10),
            (0.13, 0.025, 0.024), white, collection,
        )
        base._box(
            f"{prefix}.mirror-indicator-{side}", motion, (1.045 * side, 0.66, 1.38),
            (0.016, 0.14, 0.018), amber, collection,
        )
    base._box(f"{prefix}.skid", motion, (0, 2.76, 0.33), (0.72, 0.18, 0.055), metal, collection)
    for column in (-0.54, 0.54):
        base._box(f"{prefix}.grille-rail-{column}", motion, (column, 2.908, 0.98), (0.015, 0.02, 0.25), black, collection)

    # Wide black arches and exposed fasteners give the generic cab a film-ready silhouette.
    wheel_centres = ((1.00, 1.86), (-1.00, 1.86), (1.00, -1.58), (-1.00, -1.58))
    for arch_index, (x, y) in enumerate(wheel_centres):
        _arch(f"{prefix}.fender-arch-{arch_index}", motion, x, y, 0.42, 0.51, black, collection)
        for step in (2, 6, 10, 14, 18):
            angle = math.radians(12 + step * 156 / 18)
            _cylinder(
                f"{prefix}.fender-bolt-{arch_index}-{step}", motion,
                (x + (0.007 if x > 0 else -0.007), y + 0.51 * math.cos(angle), 0.42 + 0.51 * math.sin(angle)),
                0.006, 0.007, black, collection, rotation=(0, math.pi / 2, 0), vertices=10,
            )

    # Tread blocks, hub centres and six lug nuts rotate with the source wheel mesh.
    for wheel_index, wheel in enumerate(wheels):
        for step in range(18):
            angle = 2 * math.pi * step / 18
            block = base._box(
                f"{prefix}.tread-{wheel_index}-{step}", wheel,
                (0, 1.035 * math.cos(angle), 1.035 * math.sin(angle)),
                (0.72, 0.13, 0.055), rubber, collection,
            )
            block.rotation_euler.x = angle
        _cylinder(
            f"{prefix}.hub-{wheel_index}", wheel, (0, 0, 0), 0.35, 0.18,
            metal, collection, rotation=(0, math.pi / 2, 0), vertices=24,
        )
        for bolt in range(6):
            angle = 2 * math.pi * bolt / 6
            _cylinder(
                f"{prefix}.lug-{wheel_index}-{bolt}", wheel,
                (0, 0.21 * math.cos(angle), 0.21 * math.sin(angle)), 0.035, 0.22,
                black, collection, rotation=(0, math.pi / 2, 0), vertices=10,
            )

    # Door-handle recesses and underbody rails hold up under close side tracking shots.
    for side in (-1, 1):
        for y in (-0.62, 0.60):
            base._box(
                f"{prefix}.handle-{side}-{y}", motion, (1.086 * side, y, 1.18),
                (0.012, 0.15, 0.035), black, collection,
            )
        base._box(
            f"{prefix}.rock-rail-{side}", motion, (0.94 * side, -0.18, 0.34),
            (0.055, 1.83, 0.055), black, collection,
        )


def _pickup(base, kind: str, index: int, with_damage: bool):
    prefix = f"fleet.{kind}.{index:02d}"
    collection = bpy.context.collection
    root = bpy.data.objects.new(prefix, None)
    root.empty_display_type = "ARROWS"
    root.empty_display_size = 0.45
    collection.objects.link(root)
    motion = bpy.data.objects.new(f"{prefix}.motion", None)
    motion.parent = root
    collection.objects.link(motion)
    model, objects = _clone(base, prefix, collection)
    model.parent = motion
    model.rotation_mode = "XYZ"
    model.rotation_euler.z = math.pi
    model.scale = tuple(
        target / source for target, source in zip(TARGET_DIMENSIONS_M, SOURCE_DIMENSIONS_M)
    )

    glass = _automotive_glass(prefix)
    for obj in objects:
        _repaint(base, obj, base.PAINT[kind], prefix)
        for index, material in enumerate(obj.data.materials if obj.type == "MESH" else ()):
            if material and material.name.split(".")[0] == "glass":
                obj.material_slots[index].link = "OBJECT"
                obj.material_slots[index].material = glass
    body = next(obj for obj in objects if obj.get("source_part") == "body")
    damage_keys = base._damage_shapes(body) if with_damage else {}

    wheels = []
    steering = []
    by_source = {obj.get("source_part"): obj for obj in objects}
    for code in ("FL", "FR", "RL", "RR"):
        pivot = by_source[f"wheel_{code}"]
        wheel = by_source[f"wheel_{code}_mesh"]
        wheel.rotation_mode = "XYZ"
        pivot.rotation_mode = "XYZ"
        wheels.append(wheel)
        if code.startswith("F"):
            steering.append(pivot)

    # The source has an actual interior and steering wheel. The driver additions
    # remain separate so each vehicle can later receive an animated occupant rig.
    base._driver(
        motion, prefix, collection,
        head_z=1.49, torso_z=1.09, seat_x=-0.43, seat_y=0.49,
    )
    skin_color = (0.38, 0.18, 0.09, 1) if kind == "gold" else (0.19, 0.075, 0.035, 1)
    jacket_color = (0.24, 0.15, 0.075, 1) if kind == "gold" else (0.015, 0.025, 0.045, 1)
    skin = base._material(f"{prefix}.occupant-skin", skin_color, rough=0.55)
    jacket = base._material(f"{prefix}.occupant-jacket", jacket_color, rough=0.67)
    for obj in motion.children_recursive:
        if ".driver." not in obj.name or obj.type != "MESH":
            continue
        if obj.name.endswith(("head", "neck")):
            obj.data.materials.clear()
            obj.data.materials.append(skin)
        elif "hair" not in obj.name:
            obj.data.materials.clear()
            obj.data.materials.append(jacket)
    cabin_light = bpy.data.lights.new(f"{prefix}.cabin-fill", "POINT")
    cabin_light.energy = 18.0
    cabin_light.color = (1.0, 0.80, 0.63)
    cabin_light.shadow_soft_size = 0.36
    cabin_light_obj = bpy.data.objects.new(f"{prefix}.cabin-fill", cabin_light)
    collection.objects.link(cabin_light_obj)
    cabin_light_obj.parent = motion
    cabin_light_obj.location = (-0.25, 0.26, 1.47)
    base._plates(motion, prefix, collection, 1.0, 2.73, -2.75, 0.55)
    hitch = base._material(
        f"{prefix}.hitch", (0.018, 0.021, 0.023, 1), metal=0.82, rough=0.26,
    )
    # The visible shackles sit just behind the bumper. Two boxed longitudinal
    # rails transfer their load to a rear crossmember at y=-2.55 m.
    base._box(
        f"{prefix}.tow-crossmember", motion, (0.0, -2.55, 0.55),
        (0.82, 0.08, 0.075), hitch, collection,
    )
    for x in (-0.66, 0.66):
        base._box(
            f"{prefix}.tow-rail-{x}", motion, (x, -2.715, 0.55),
            (0.07, 0.245, 0.07), hitch, collection,
        )
        base._box(
            f"{prefix}.tow-{x}", motion, (x, -2.88, 0.55),
            (0.13, 0.10, 0.11), hitch, collection,
        )
    _details(base, motion, wheels, prefix, collection)

    root["fleet_kind"] = kind
    root["fleet_index"] = index
    if kind=="blue" and __import__('os').getenv("SCUFF")=="1":
        primer=base._material(prefix+".abrasion",(.615,.65,.65,1),metal=.43,rough=.68)
        for j in range(2):
            strip=_arch(prefix+".fender-primer-"+str(j),motion,-1.035,1.86,.42,.505+j*.014,primer,collection)
            revised=__import__('os').getenv('RAIL_MARK')=='1'
            strip.data.bevel_depth=.0078 if revised else .0047
            for i,p in enumerate(strip.data.splines[0].points):
                a=math.radians(68+(18+5*j)*i/18+.4*math.sin(i*3.1))
                p.co=(-1.035,1.86+(.505+j*.014)*math.cos(a),.42+(.505+j*.014)*math.sin(a),1.)
                p.radius=.1+.93*math.sin(i*math.pi/18)**.4
                if revised:
                    a=math.radians(64-3*j+(38+4*j)*i/18+.68*math.sin(i*3.1))
                    radius=.496+.026*j+.0013*math.cos(i*2.6+j)
                    p.co=(-1.0365,1.86+radius*math.cos(a),.42+radius*math.sin(a),1.)
                    p.radius*=.94+.17*math.sin(i*1.5)
    root["asset_family"] = "tevy-cc0-crew-cab-pickup-v1"
    root["tow_left_local"] = list(TOW_LEFT_LOCAL_M)
    root["tow_right_local"] = list(TOW_RIGHT_LOCAL_M)
    root["cg_local"] = list(CG_LOCAL_M)
    root["wheelbase_m"] = WHEELBASE_M
    root["detail_objects"] = 145
    bpy.context.view_layer.update()

    inverse = root.matrix_world.inverted()
    wheel_meshes = [wheel for wheel in wheels if wheel.type == "MESH"]
    ground_z = min(
        (inverse @ (mesh.matrix_world @ Vector(vertex.co))).z
        for mesh in wheel_meshes
        for vertex in mesh.data.vertices
    )
    for wheel in wheels:
        axle = (inverse @ wheel.matrix_world).to_3x3() @ Vector((1, 0, 0))
        wheel["travel_sign"] = -1 if axle.x > 0 else 1
    for pivot in steering:
        axes = (inverse @ pivot.matrix_world).to_3x3()
        vertical = [
            ((axes @ Vector(axis)).normalized()).z
            for axis in ((1, 0, 0), (0, 1, 0), (0, 0, 1))
        ]
        pivot["vertical"] = max(range(3), key=lambda axis: abs(vertical[axis]))
        if vertical[pivot["vertical"]] < 0:
            pivot["steer_sign"] = -1
        else:
            pivot["steer_sign"] = 1
    # About 2 mm of static tread compression. The lowest polygon vertex varies
    # slightly with wheel phase, so validation allows the measured tyre surface
    # to sit a few millimetres below the analytic road plane.
    ride_height = -ground_z - 0.002
    return base.Car(
        kind, index, root, motion, model, wheels, steering, body, None,
        WHEEL_RADIUS_M, damage_keys, [], ride_height,
    )


def install(base):
    """Patch an imported Switchyard fleet module and return it."""
    original_make = base.make
    original_pose = base.pose

    def make(kind: str, index: int, with_damage: bool = True):
        if kind in {"gold", "blue"}:
            return _pickup(base, kind, index, with_damage)
        return original_make(kind, index, with_damage=with_damage)

    def pose(car, travel: float, steer: float, t: float, damage: float = 0.0, side: int = 0):
        original_pose(car, travel, steer, t, damage, side)
        if car.root.get("asset_family"):
            for pivot in car.steering:
                axis = pivot["vertical"]
                pivot.rotation_euler[axis] *= pivot.get("steer_sign", 1)

    base.make = make
    base.pose = pose
    return base


__all__ = [
    "CG_LOCAL_M", "SOURCE", "TARGET_DIMENSIONS_M", "TOW_LEFT_LOCAL_M",
    "TOW_RIGHT_LOCAL_M", "WHEELBASE_M", "WHEEL_RADIUS_M", "install",
]
