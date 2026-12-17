"""共享网格的追逐车队。

坐标为 +X 向车身右侧、+Y 向车头、+Z 向上，单位为米。源模型只在第一次
调用 make 时导入，之后车辆共享静态网格。车漆、灯光和车身损伤为独立数据。
"""

from __future__ import annotations

from dataclasses import dataclass, field
import math
import os
from pathlib import Path

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[3]
SOURCES = {
    "g63": (
        "TWINSPAN_G63_SOURCE",
        ROOT / "research/2026-12-17-switchyard/vehicles/assets/g63.glb",
        ROOT / ".runtime/breakline/assets/g63.glb",
        ROOT / ".runtime/breakwater14/2025_mercedes-benz_g-class_amg_g_63.glb",
    ),
    "sedan": ("TWINSPAN_SEDAN_SOURCE", ROOT / "research/2026-12-17-switchyard/vehicles/assets/sedan.glb", ROOT / ".runtime/impact/motors-family-sedan-import-full.glb"),
}
PAINT = {
    "gold": (0.83, 0.31, 0.012, 1.0),
    "blue": (0.008, 0.055, 0.42, 1.0),
    "police": (0.006, 0.008, 0.012, 1.0),
}
_templates = {}
_template_imports = {}
_materials = {}


@dataclass
class Car:
    kind: str
    index: int
    root: bpy.types.Object
    motion: bpy.types.Object
    model: bpy.types.Object
    wheels: list[bpy.types.Object]
    steering: list[bpy.types.Object]
    body: bpy.types.Object
    light_materials: tuple[bpy.types.Material, bpy.types.Material] | None
    wheel_radius: float
    damage_keys: dict[int, bpy.types.ShapeKey]
    crush_parts: list[bpy.types.Object]
    ride_height: float
    damage_levels: dict[int, float] = field(default_factory=lambda: {-1: 0.0, 0: 0.0, 1: 0.0})


def _source_path(role: str) -> Path:
    variable, *fallbacks = SOURCES[role]
    options = ([Path(os.environ[variable])] if os.environ.get(variable) else []) + list(fallbacks)
    for path in options:
        if path.is_file():
            return path.resolve()
    raise FileNotFoundError(f"缺少 {role} GLB。检查 {variable} 或 {options}")


def _material(name, color, *, metal=0.0, rough=0.35, emission=None, strength=0.0):
    key = f"{name}:{color}:{metal}:{rough}:{emission}:{strength}"
    if key in _materials:
        return _materials[key]
    material = bpy.data.materials.new(name)
    material.diffuse_color = color
    material.use_nodes = True
    node = material.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value = color
    node.inputs["Metallic"].default_value = metal
    node.inputs["Roughness"].default_value = rough
    if "Coat Weight" in node.inputs:
        node.inputs["Coat Weight"].default_value = 0.5 if metal else 0.08
        node.inputs["Coat Roughness"].default_value = 0.11
    if emission is not None:
        node.inputs["Emission Color"].default_value = emission
        node.inputs["Emission Strength"].default_value = strength
    _materials[key] = material
    return material


def _configure_source_materials(objects):
    seen = set()
    for obj in objects:
        if obj.type != "MESH":
            continue
        for material in obj.data.materials:
            if not material or material in seen:
                continue
            seen.add(material)
            lower = material.name.lower()
            material.use_nodes = True
            node = material.node_tree.nodes.get("Principled BSDF")
            if node is None:
                continue
            if "glass" in lower or "lens" in lower:
                # 保留轻微汽车玻璃色，不把驾驶舱涂成不透光黑块。
                node.inputs["Base Color"].default_value = (0.045, 0.065, 0.085, 1.0)
                node.inputs["Roughness"].default_value = 0.055
                node.inputs["Transmission Weight"].default_value = 0.78
                node.inputs["IOR"].default_value = 1.47
                material.diffuse_color = (0.055, 0.085, 0.12, 0.42)
                material.surface_render_method = "DITHERED"
            elif "tire" in lower or "rubber" in lower:
                node.inputs["Base Color"].default_value = (0.006, 0.007, 0.008, 1.0)
                node.inputs["Roughness"].default_value = 0.63
            elif "trim_matte" in lower or "panel_gap" in lower:
                node.inputs["Roughness"].default_value = 0.48


def _load_template(role):
    if role in _templates:
        return _templates[role]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(_source_path(role)), import_pack_images=True, merge_vertices=False)
    imported = [obj for obj in bpy.data.objects if obj not in before]
    objects = imported
    roots = [obj for obj in imported if obj.parent is None]
    if role == "g63":
        root = next((obj for obj in roots if obj.name.startswith("Sketchfab_model")), None)
        if root is None:
            raise RuntimeError("G63 源模型缺少 Sketchfab_model 根节点")
        descendants = set(root.children_recursive)
        objects = [root] + [obj for obj in imported if obj in descendants]
    elif len(roots) == 1:
        root = roots[0]
    else:
        raise RuntimeError(f"{role} 源模型根节点数量为 {len(roots)}，预期 1")
    _configure_source_materials(objects)
    # Blender 的父对象 hide_render 不会递归到全部后代。必须隐藏导入的每件
    # 对象，包括主根之外的辅助层，否则会在原点留下空中白条或跨车串件。
    for obj in imported:
        obj.hide_render = True
        obj.hide_viewport = True
    _template_imports[role] = tuple(imported)
    _templates[role] = (root, objects)
    return _templates[role]


def _copy_hierarchy(role, prefix, collection):
    source_root, objects = _load_template(role)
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


def _paint_mesh(obj, color, prefix):
    if obj.type != "MESH" or not obj.data.materials:
        return
    slots = [i for i, mat in enumerate(obj.data.materials) if mat and "paint" in mat.name.lower()]
    if not slots:
        return
    paint = _material(f"{prefix}.paint", color, metal=0.72, rough=0.18)
    for index in slots:
        obj.material_slots[index].link = "OBJECT"
        obj.material_slots[index].material = paint


def _box(name, parent, location, scale, material, collection):
    bpy.ops.mesh.primitive_cube_add(size=1.0)
    obj = bpy.context.object
    obj.name = name
    obj.parent = parent
    obj.location = location
    obj.scale = scale
    obj.data.materials.append(material)
    for owner in list(obj.users_collection):
        owner.objects.unlink(obj)
    collection.objects.link(obj)
    return obj


def _driver(parent, prefix, collection, unit=1.0, head_z=1.39, torso_z=0.98,
            seat_x=0.37, seat_y=-0.32):
    skin = _material(f"{prefix}.skin", (0.31, 0.12, 0.055, 1), rough=0.58)
    jacket = _material(f"{prefix}.jacket", (0.018, 0.025, 0.035, 1), rough=0.68)
    _box(f"{prefix}.driver.torso", parent, (seat_x * unit, seat_y * unit, torso_z * unit),
         (0.22 * unit, 0.26 * unit, 0.32 * unit), jacket, collection)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8)
    head = bpy.context.object
    head.name = f"{prefix}.driver.head"
    head.parent = parent
    head.location = (seat_x * unit, (seat_y - 0.04) * unit, head_z * unit)
    head.scale = (0.125 * unit, 0.12 * unit, 0.155 * unit)
    head.data.materials.append(skin)
    for owner in list(head.users_collection):
        owner.objects.unlink(head)
    collection.objects.link(head)
    # 颈肩轮廓让远景挡风玻璃内仍可辨认为左座驾驶员，而不是悬浮人头。
    _box(f"{prefix}.driver.neck", parent,
         (seat_x * unit, (seat_y - 0.015) * unit, (head_z - 0.16) * unit),
         (0.07 * unit, 0.075 * unit, 0.09 * unit), skin, collection)
    for side in (-1, 1):
        _box(f"{prefix}.driver.shoulder-{side}", parent,
             ((seat_x + side * 0.15) * unit, seat_y * unit, (torso_z + 0.25) * unit),
             (0.14 * unit, 0.23 * unit, 0.10 * unit), jacket, collection)
    bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8)
    hair = bpy.context.object
    hair.name = f"{prefix}.driver.hair"
    hair.parent = parent
    hair.location = (seat_x * unit, (seat_y - 0.04) * unit, (head_z + 0.075) * unit)
    hair.scale = (0.128 * unit, 0.123 * unit, 0.09 * unit)
    hair.data.materials.append(jacket)
    for owner in list(hair.users_collection):
        owner.objects.unlink(hair)
    collection.objects.link(hair)


def _plates(parent, prefix, collection, unit, front_y, rear_y, z):
    plate = _material(f"{prefix}.plate", (0.72, 0.75, 0.72, 1), metal=0.05, rough=0.34)
    ink = _material(f"{prefix}.plate-ink", (0.015, 0.022, 0.032, 1), rough=0.48)
    for label, y in (("front", front_y), ("rear", rear_y)):
        rotation = -math.copysign(math.pi / 2, y)
        _box(f"{prefix}.plate-{label}", parent, (0, y, z),
             (0.27 * unit, 0.014 * unit, 0.075 * unit), plate, collection)
        _text(f"{prefix}.plate-text-{label}", parent, f"TS {17 + int(prefix[-2:]):03d}",
              (0, y + math.copysign(0.017 * unit, y), z), (rotation, 0, 0),
              (0.085 * unit, 0.085 * unit, 0.085 * unit), ink, collection)


def _text(name, parent, body, location, rotation, scale, material, collection):
    curve = bpy.data.curves.new(name, "FONT")
    curve.body = body
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.extrude = 0.004
    curve.bevel_depth = 0.002
    obj = bpy.data.objects.new(name, curve)
    collection.objects.link(obj)
    obj.parent = parent
    obj.location = location
    obj.rotation_euler = rotation
    obj.scale = scale
    obj.data.materials.append(material)
    return obj


def _police_package(parent, prefix, index, collection):
    white = _material(f"{prefix}.white", (0.58, 0.62, 0.65, 1), metal=0.5, rough=0.21)
    dark = _material(f"{prefix}.pushbar", (0.003, 0.004, 0.005, 1), metal=0.58, rough=0.31)
    ink = _material(f"{prefix}.marking", (0.01, 0.035, 0.09, 1), metal=0.15, rough=0.29)
    red = _material(f"{prefix}.red", (0.12, 0.001, 0.001, 1), rough=0.17,
                    emission=(1.0, 0.002, 0.002, 1), strength=0.0).copy()
    blue = _material(f"{prefix}.blue", (0.001, 0.012, 0.14, 1), rough=0.17,
                     emission=(0.002, 0.04, 1.0, 1), strength=0.0).copy()
    for side in (-1, 1):
        # 薄板贴合真实门面，避免原始总成与分件重叠时吞掉黑白涂装。
        _box(f"{prefix}.white-door-{side}", parent, (0.855 * side, -0.38, 0.86),
             (0.016, 0.67, 0.27), white, collection)
        rotation = (math.pi / 2, 0, math.pi / 2 if side > 0 else -math.pi / 2)
        _text(f"{prefix}.police-{side}", parent, "POLICE", (0.875 * side, -0.25, 0.91),
              rotation, (0.17, 0.17, 0.17), ink, collection)
        _text(f"{prefix}.unit-{side}", parent, f"UNIT {index + 21:02d}", (0.876 * side, -0.77, 0.70),
              rotation, (0.09, 0.09, 0.09), ink, collection)
    _box(f"{prefix}.lightbar-base", parent, (0.0, -0.28, 1.54), (0.62, 0.14, 0.045), dark, collection)
    _box(f"{prefix}.lightbar-red", parent, (0.31, -0.28, 1.59), (0.28, 0.13, 0.05), red, collection)
    _box(f"{prefix}.lightbar-blue", parent, (-0.31, -0.28, 1.59), (0.28, 0.13, 0.05), blue, collection)
    for x in (-0.64, 0.64):
        _box(f"{prefix}.pushbar-upright-{x}", parent, (x, 2.47, 0.52),
             (0.035, 0.07, 0.31), dark, collection)
    _box(f"{prefix}.pushbar-cross", parent, (0, 2.51, 0.50), (0.76, 0.055, 0.045), dark, collection)
    return red, blue


def _damage_shapes(body):
    body.data = body.data.copy()
    basis = body.shape_key_add(name="Undamaged", from_mix=False)
    coordinates = [Vector(point.co) for point in basis.data]
    mins = Vector((min(v.x for v in coordinates), min(v.y for v in coordinates), min(v.z for v in coordinates)))
    maxs = Vector((max(v.x for v in coordinates), max(v.y for v in coordinates), max(v.z for v in coordinates)))
    span_x = maxs.x - mins.x
    span_y = maxs.y - mins.y
    span_z = maxs.z - mins.z
    keys = {}
    for side, name in ((0, "FrontCrush"), (-1, "LeftCrush"), (1, "RightCrush")):
        key = body.shape_key_add(name=name, from_mix=False)
        for index, original in enumerate(coordinates):
            value = Vector(original)
            if side == 0:
                zone = span_y * 0.20
                influence = max(0.0, min(1.0, (mins.y + zone - original.y) / zone))
                value.y += span_y * 0.12 * influence
                value.z -= span_z * 0.07 * influence * (0.6 + 0.4 * math.sin(index * 1.73) ** 2)
                value.x *= 1.0 - 0.045 * influence
            elif side == -1:  # 世界左侧对应源模型 +X。
                zone = span_x * 0.18
                influence = max(0.0, min(1.0, (original.x - (maxs.x - zone)) / zone))
                value.x -= span_x * 0.14 * influence
                value.y += span_y * 0.012 * influence * math.sin(original.z * 18.0 + index * 0.17)
            else:
                zone = span_x * 0.18
                influence = max(0.0, min(1.0, ((mins.x + zone) - original.x) / zone))
                value.x += span_x * 0.14 * influence
                value.y += span_y * 0.012 * influence * math.sin(original.z * 18.0 + index * 0.17)
            key.data[index].co = value
        keys[side] = key
    return keys


def make(kind: str, index: int, with_damage: bool = True) -> Car:
    """创建共享静态网格和独立漆面的一辆车。

    ``with_damage=False`` 跳过本模块的镜头级形态键，供统一碰撞求解器接管车损。
    """
    if kind not in {"gold", "blue", "police", "town"}:
        raise ValueError("kind 必须是 'gold'、'blue' 'police' 或 'town'")
    role = "sedan" if kind in {"police","town"} else "g63"
    prefix = f"fleet.{kind}.{index:02d}"
    collection = bpy.context.collection
    root = bpy.data.objects.new(prefix, None)
    root.empty_display_type = "ARROWS"
    root.empty_display_size = 0.45
    collection.objects.link(root)
    motion = bpy.data.objects.new(f"{prefix}.motion", None)
    motion.parent = root
    collection.objects.link(motion)
    model, objects = _copy_hierarchy(role, prefix, collection)
    model.parent = motion
    model.rotation_mode = "XYZ"
    model.rotation_euler.z = math.pi
    if role == "g63":
        # glTF 主根含 X 轴坐标系变换，源局部 Y/Z 分别映射到车身高/长。
        model.scale = (2.10 / 0.0218730718, 2.04 / 0.020161, 5.20 / 0.0489040185)
        wheel_radius = 0.41
    else:
        # 包含后视镜的真实外包围固定为 1.98 × 5.05 m。
        model.scale = (1.98 / 2.102, 5.05 / 4.902, 1.04)
        wheel_radius = 0.334 * 1.04
    if role == "g63":
        painted = [
            obj for obj in objects
            if obj.type == "MESH" and any(mat and "carpaint" in mat.name.lower() for mat in obj.data.materials)
        ]
        body = max(painted, key=lambda obj: len(obj.data.polygons))
    else:
        body = next(obj for obj in objects if obj.get("source_part", "").split(".")[0] == "body")
    tones=((.45,.43,.375,1),(.05,.076,.07,1),(.42,.049,.022,1),(.067,.092,.13,1),(.25,.245,.226,1),(.57,.308,.045,1),(.745,.7,.65,1),(.09,.03,.022,1))
    paint=tones[index % len(tones)] if kind=='town' else PAINT[kind]
    for obj in objects:
        _paint_mesh(obj, paint, prefix)
    if kind == "police":
        for obj in objects:
            part = obj.get("source_part", "").split(".")[0]
            if part == "bonnet_body" or (part.startswith("door_") and part.endswith("_body")):
                _paint_mesh(obj, (0.58, 0.62, 0.65, 1.0), f"{prefix}.white")
    damage_keys = _damage_shapes(body) if with_damage else {}
    wheels = []
    steering = []
    wheel_names = {
        "FL": "3DWheel Front L", "FR": "3DWheel Front R",
        "RL": "3DWheel Rear L", "RR": "3DWheel Rear R",
    }
    for code in ("FL", "FR", "RL", "RR"):
        target = wheel_names[code] if role == "g63" else f"wheel_{code}"
        wheel = next(obj for obj in objects if obj.get("source_part", "").split(".")[0] == target)
        pivot = bpy.data.objects.new(f"{prefix}.steer-{code}", None)
        collection.objects.link(pivot)
        pivot.parent = wheel.parent
        pivot.parent_type = wheel.parent_type
        pivot.parent_bone = wheel.parent_bone
        pivot.location = wheel.location
        pivot.rotation_mode = "XYZ"
        wheel.parent = pivot
        wheel.parent_type = "OBJECT"
        wheel.parent_bone = ""
        wheel.location = (0, 0, 0)
        wheel.rotation_mode = "XYZ"
        wheels.append(wheel)
        if code.startswith("F"):
            steering.append(pivot)
    if role == "g63":
        _driver(motion, prefix, collection, head_z=1.575, torso_z=1.157,
                seat_x=-0.39, seat_y=0.43)
        _plates(motion, prefix, collection, 1.0, 2.49, -2.45, 0.61)
        hitch = _material(f"{prefix}.hitch", (0.018, 0.021, 0.023, 1), metal=0.82, rough=0.26)
        for x in (-0.61, 0.61):
            _box(f"{prefix}.tow-{x}", motion, (x, -2.48, 0.50),
                 (0.12, 0.09, 0.10), hitch, collection)
        root["tow_left_local"] = [-0.62, -2.54, 0.53]
        root["tow_right_local"] = [0.62, -2.54, 0.53]
    else:
        _driver(motion, prefix, collection, head_z=1.16, torso_z=0.80,
                seat_x=-0.37, seat_y=0.32)
        _plates(motion, prefix, collection, 1.0, 2.46, -2.43, 0.55)
    lights = _police_package(motion, prefix, index, collection) if kind == "police" else None
    crush_parts = [
        obj for obj in objects
        if with_damage and obj.get("source_part", "").split(".")[0] == "bonnet"
    ]
    root["fleet_kind"] = kind
    root["fleet_index"] = index
    bpy.context.view_layer.update()
    root_inverse = root.matrix_world.inverted()
    wheel_meshes = [
        obj for wheel in wheels
        for obj in (([wheel] if wheel.type == "MESH" else []) + [
            child for child in wheel.children_recursive if child.type == "MESH"
        ])
    ]
    ground_z = min(
        (root_inverse @ (obj.matrix_world @ Vector(corner))).z
        for obj in wheel_meshes
        for corner in obj.bound_box
    )
    # The left wheel meshes use the mirror of the right axle.  A positive
    # advance therefore requires opposite angles in their two local frames.
    for wheel in wheels:
        axle = (root_inverse @ wheel.matrix_world).to_3x3() @ Vector((1, 0, 0))
        wheel["travel_sign"] = -1 if axle.x > 0 else 1
    for pivot in steering:
        axes = (root_inverse @ pivot.matrix_world).to_3x3()
        vertical = [((axes @ Vector(axis)).normalized()).z for axis in ((1,0,0),(0,1,0),(0,0,1))]
        pivot["vertical"] = max(range(3), key=lambda j: abs(vertical[j]))
        assert vertical[pivot["vertical"]] > .999
    # Slightly compress the tread against Z=0 using actual rolling-vertex tests.
    ride_height = -ground_z - (.006 if role == 'g63' else .004)
    return Car(kind, index, root, motion, model, wheels, steering, body, lights, wheel_radius,
               damage_keys, crush_parts, ride_height)


def pose(car: Car, travel: float, steer: float, t: float, damage: float = 0.0, side: int = 0) -> None:
    """设置逐帧状态。车辆世界位姿由调用方设置 car.root。"""
    if side not in (-1, 0, 1):
        raise ValueError("side 必须是 -1、0 或 1")
    steer = max(-0.62, min(0.62, float(steer)))
    for wheel in car.wheels:
        wheel.rotation_euler.x = wheel["travel_sign"] * float(travel) / car.wheel_radius
    for pivot in car.steering:
        pivot.rotation_euler[pivot["vertical"]] = steer
    car.motion.location.z = car.ride_height
    car.motion.rotation_euler.y = 0.
    car.damage_levels[side] = max(car.damage_levels[side], max(0.0, min(1.0, float(damage))))
    for damage_side, key in car.damage_keys.items():
        key.value = car.damage_levels[damage_side]
    for part in car.crush_parts:
        part.rotation_euler.x = -0.23 * car.damage_levels[0]
        part.scale.y = 1.0 - 0.09 * car.damage_levels[0]
    if car.light_materials:
        phase = int((t * 7.5 + car.index * 0.73) % 2.0)
        for material, enabled in zip(car.light_materials, (phase == 0, phase == 1)):
            node = material.node_tree.nodes.get("Principled BSDF")
            node.inputs["Emission Strength"].default_value = 14.0 if enabled else 0.6


__all__ = ["Car", "make", "pose"]
