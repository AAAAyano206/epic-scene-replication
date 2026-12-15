"""Build a reproducible 96 Hz Blender impact scene.

Metres, +Y forward, +X right, +Z up. First structural contact is t=0.
"""

from __future__ import annotations

import argparse, json, math, random, sys
from pathlib import Path
import bpy
import numpy as np
from mathutils import Quaternion, Vector

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
ASSETS = ROOT / ".runtime/impact"
PHYSICS = ROOT / "research/2026-12-15-breakwater/physics"
RUNTIME = ROOT / ".runtime/breakwater-optics"
FPS, T0, T1 = 96, -1.0, 2.5
COUNT = round((T1 - T0) * FPS) + 1
random.seed(2026121507)
sys.path.insert(0, str(ROOT / "research/2026-12-15-night-run"))
import pursuers


def smooth(x):
    x = min(1.0, max(0.0, float(x)))
    return x * x * (3 - 2 * x)


def new_obj(name, data=None, parent=None):
    value = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(value)
    value.parent = parent
    return value


def mat(name, color, metal=0.0, rough=0.4, coat=0.0, transmission=0.0, emission=0.0):
    value = bpy.data.materials.new(name)
    value.use_nodes = True
    node = value.node_tree.nodes["Principled BSDF"]
    node.inputs["Base Color"].default_value = color
    node.inputs["Metallic"].default_value = metal
    node.inputs["Roughness"].default_value = rough
    node.inputs["Coat Weight"].default_value = coat
    node.inputs["Coat Roughness"].default_value = min(0.09, rough)
    node.inputs["Transmission Weight"].default_value = transmission
    if emission:
        node.inputs["Emission Color"].default_value = color
        node.inputs["Emission Strength"].default_value = emission
    return value


def mesh(name, vertices, faces, material, parent=None):
    data = bpy.data.meshes.new(name + ".mesh")
    data.from_pydata(vertices, [], faces)
    data.materials.append(material)
    data.update()
    return new_obj(name, data, parent)


def box(name, center, size, material, parent=None, bevel=0.0):
    x, y, z = (v * 0.5 for v in size)
    v = [
        (-x, -y, -z),
        (x, -y, -z),
        (x, y, -z),
        (-x, y, -z),
        (-x, -y, z),
        (x, -y, z),
        (x, y, z),
        (-x, y, z),
    ]
    f = [(0, 1, 2, 3), (4, 7, 6, 5), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (4, 0, 3, 7)]
    value = mesh(name, v, f, material, parent)
    value.location = center
    if bevel:
        mod = value.modifiers.new("Edge radius", "BEVEL")
        mod.width = bevel
        mod.segments = 3
    return value


def image_mat(name, diffuse, displacement=None, rough=0.4, coat=0.0):
    value = mat(name, (0.1, 0.1, 0.1, 1), rough=rough, coat=coat)
    nt = value.node_tree
    shader = nt.nodes["Principled BSDF"]
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (0.22, 0.22, 0.22)
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(str(diffuse), check_existing=True)
    nt.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], tex.inputs["Vector"])
    nt.links.new(tex.outputs["Color"], shader.inputs["Base Color"])
    if displacement and displacement.is_file():
        height = nt.nodes.new("ShaderNodeTexImage")
        height.image = bpy.data.images.load(str(displacement), check_existing=True)
        height.image.colorspace_settings.name = "Non-Color"
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = 0.24
        bump.inputs["Distance"].default_value = 0.012
        nt.links.new(mapping.outputs["Vector"], height.inputs["Vector"])
        nt.links.new(height.outputs["Color"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
    return value


def world():
    value = bpy.data.worlds.new("Breakwater dusk")
    value.use_nodes = True
    bpy.context.scene.world = value
    nt = value.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.72
    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = bpy.data.images.load(
        str(ROOT / ".runtime/aftershock/modern_evening_street.hdr"), check_existing=True
    )
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value[2] = math.radians(118)
    coord = nt.nodes.new("ShaderNodeTexCoord")
    grade = nt.nodes.new("ShaderNodeHueSaturation")
    grade.inputs["Saturation"].default_value = 0.32
    grade.inputs["Value"].default_value = 0.88
    nt.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    nt.links.new(env.outputs["Color"], grade.inputs["Color"])
    nt.links.new(grade.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    fill_data = bpy.data.lights.new("Overcast fill.data", "AREA")
    fill_data.energy = 1750
    fill_data.shape = "DISK"
    fill_data.size = 32
    fill_data.color = (0.63, 0.71, 0.78)
    fill = new_obj("Overcast fill", fill_data)
    fill.location = (-3, 4, 18)


def city():
    asphalt = image_mat(
        "Wet asphalt",
        ROOT / ".runtime/aftershock/asphalt_02_diff.jpg",
        ROOT / ".runtime/aftershock/asphalt_02_disp.jpg",
        0.34,
        0.30,
    )
    road = box("Wet carriageway", (0, 22, -0.10), (14.5, 110, 0.20), asphalt)
    pavement = image_mat(
        "Pavement",
        ROOT / ".runtime/harbor-assets/pavement_02_diff_2k.jpg",
        ROOT / ".runtime/harbor-assets/pavement_02_disp_2k.jpg",
        0.44,
        0.12,
    )
    curb = mat("Curb stone", (0.19, 0.20, 0.20, 1), rough=0.53)
    for side in (-1, 1):
        box(f"Pavement {side:+}", (side * 8.3, 22, 0.07), (2, 110, 0.14), pavement)
        box(f"Curb {side:+}", (side * 7.18, 22, 0.13), (0.2, 110, 0.26), curb, bevel=0.025)
    marking = mat("Road markings", (0.55, 0.56, 0.51, 1), rough=0.31, coat=0.3)
    for x in (-3.55, 0, 3.55):
        for y in range(-28, 77, 8):
            box(f"Line {x:.2f} {y}", (x, y, 0.015), (0.11, 4.1, 0.016), marking)
    water = mat(
        "Harbor water", (0.006, 0.025, 0.038, 1), metal=0.12, rough=0.10, coat=0.85, transmission=0.08
    )
    box("Harbor", (-18.5, 22, -0.45), (18, 120, 0.18), water)
    steel = mat("Breakwater steel", (0.03, 0.04, 0.047, 1), metal=0.84, rough=0.23)
    for y in np.arange(-32, 79, 2.4):
        box(f"Rail post {y:.1f}", (-9.2, float(y), 0.68), (0.08, 0.08, 1.35), steel)
    box("Rail top", (-9.2, 22, 1.32), (0.1, 112, 0.1), steel)
    box("Rail middle", (-9.2, 22, 0.72), (0.07, 112, 0.07), steel)
    brick = image_mat(
        "Industrial brick",
        ROOT / ".runtime/aftershock/dark_brick_wall_diff.jpg",
        ROOT / ".runtime/aftershock/dark_brick_wall_disp.jpg",
        0.48,
    )
    concrete = mat("Aged concrete", (0.15, 0.16, 0.17, 1), rough=0.63)
    glazing = mat("Glazing", (0.02, 0.045, 0.065, 1), rough=0.07, coat=0.25, transmission=0.72)
    warm = mat("Warm offices", (0.82, 0.38, 0.16, 1), rough=0.26, emission=0.55)
    for index, y in enumerate(range(-38, 85, 13)):
        h = 8 + (index % 4) * 2.6
        d = 9 + (index % 3) * 3
        box(
            f"Warehouse {index:02}",
            (14.5 + d * 0.5, y, h * 0.5),
            (d, 11, h),
            brick if index % 3 else concrete,
            bevel=0.07,
        )
        for row in range(2, int(h // 2.4)):
            for col in range(3):
                box(
                    f"Window {index}.{row}.{col}",
                    (9.98, y - 3.5 + col * 3.5, 1.25 + row * 2.05),
                    (0.035, 1.75, 1.12),
                    warm if (index * 7 + row * 3 + col) % 5 == 0 else glazing,
                    bevel=0.025,
                )
    pole = mat("Lamp poles", (0.022, 0.026, 0.03, 1), metal=0.88, rough=0.22)
    # Lamps stay on the building side; waterfront-side poles crossed the
    # side-tracking camera and hid the first-contact frames.
    for side in (1,):
        for y in range(-28, 77, 15):
            x = side * 7.75
            box(f"Pole {side:+} {y}", (x, y, 3.5), (0.09, 0.09, 7), pole)
            data = bpy.data.lights.new(f"Street lamp {side:+} {y}.data", "AREA")
            data.energy = 180
            data.color = (1, 0.64, 0.42)
            data.shape = "DISK"
            data.size = 0.65
            lamp = new_obj(f"Street lamp {side:+} {y}", data)
            lamp.location = (x, y, 6.75)
    # Deep silhouettes stop the street reading as a tabletop miniature.
    for i in range(18):
        # Keep the tracking corridor on the waterfront side unobstructed.
        x = random.uniform(22, 34)
        y = random.uniform(-45, 90)
        h = random.uniform(10, 36)
        box(
            f"Skyline {i}",
            (x, y, h * 0.5),
            (random.uniform(8, 18), random.uniform(8, 18), h),
            mat(f"Skyline material {i}", (0.014, 0.020, 0.026, 1), rough=0.7),
        )
    return road


def tune_vehicle_materials():
    for value in bpy.data.materials:
        shader = value.node_tree.nodes.get("Principled BSDF") if value.use_nodes else None
        if not shader:
            continue
        role = value.get("vehicle_role")
        if role == "paint":
            noise = value.node_tree.nodes.new("ShaderNodeTexNoise")
            noise.inputs["Scale"].default_value = 410
            noise.inputs["Detail"].default_value = 3
            bump = value.node_tree.nodes.new("ShaderNodeBump")
            bump.inputs["Strength"].default_value = 0.04
            bump.inputs["Distance"].default_value = 0.00016
            value.node_tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
            value.node_tree.links.new(bump.outputs["Normal"], shader.inputs["Normal"])
            shader.inputs["Metallic"].default_value = 0.82
            shader.inputs["Roughness"].default_value = 0.12
            shader.inputs["Coat Weight"].default_value = 1
            shader.inputs["Coat Roughness"].default_value = 0.055
        elif role == "glass":
            shader.inputs["Base Color"].default_value = (0.018, 0.026, 0.032, 1)
            shader.inputs["Roughness"].default_value = 0.035
            shader.inputs["IOR"].default_value = 1.51
            shader.inputs["Transmission Weight"].default_value = 0.92
            shader.inputs["Coat Weight"].default_value = 0.2
        elif role in {"brake-emitter", "indicator-emitter", "headlight-emitter"}:
            strength = shader.inputs.get("Emission Strength")
            if strength is not None:
                strength.default_value = {
                    "brake-emitter": 0.24,
                    "indicator-emitter": 0.18,
                    "headlight-emitter": 0.55,
                }[role]
            shader.inputs["Roughness"].default_value = 0.22


def to_object_delta(value, root, delta):
    world = root.matrix_world.to_3x3() @ Vector(delta)
    return value.matrix_world.inverted().to_3x3() @ world


def crush_key(value, root, tag):
    if value.type != "MESH" or len(value.data.vertices) < 20:
        return None
    value.data = value.data.copy()
    value.shape_key_add(name="Undamaged")
    key = value.shape_key_add(name="Permanent crush")
    inv = root.matrix_world.inverted()
    for vertex, target in zip(value.data.vertices, key.data):
        p = inv @ (value.matrix_world @ vertex.co)
        if tag == "black":
            weight = smooth((p.x - 1.10) / 1.25) * smooth((-p.y - 0.05) / 0.98)
            delta = (-0.22 * weight, 0.07 * weight, (0.025 + 0.012 * math.sin(p.z * 14)) * weight)
        else:
            weight = smooth((-p.x - 0.92) / 1.28) * smooth((p.y + 0.05) / 0.95)
            delta = (
                0.22 * weight,
                -0.10 * weight,
                (0.03 + 0.018 * math.sin(p.z * 13 + p.y * 8)) * weight,
            )
        target.co += to_object_delta(value, root, delta)
    key.value = 0
    return key


def tire_keys(wheel, root, hub, radius):
    wheel.data = wheel.data.copy()
    basis = wheel.shape_key_add(name="Tire rest")
    loaded = wheel.shape_key_add(name="Tire loaded")
    impact = wheel.shape_key_add(name="Tire impact")
    indices = set()
    for polygon in wheel.data.polygons:
        material_value = wheel.data.materials[polygon.material_index]
        if material_value and material_value.get("vehicle_role") == "tire-rubber":
            indices.update(polygon.vertices)
    inv = root.matrix_world.inverted()
    center = inv @ hub.matrix_world.translation
    for index in indices:
        p = inv @ (wheel.matrix_world @ basis.data[index].co)
        bottom = smooth((-(p.z - center.z) / radius - 0.45) / 0.55)
        sign = -1 if p.y < center.y else 1
        loaded.data[index].co += to_object_delta(wheel, root, (0, sign * 0.018 * bottom, 0.028 * bottom))
        impact.data[index].co += to_object_delta(wheel, root, (0, sign * 0.05 * bottom, 0.074 * bottom))
    return loaded, impact


def structure(name, parent, tag):
    steel = mat(name + " steel", (0.07, 0.08, 0.085, 1), metal=0.8, rough=0.3)
    cavity = mat(name + " cavity", (0.006, 0.007, 0.008, 1), rough=0.82)
    root = new_obj(name + " structure", parent=parent)
    if tag == "black":
        for x in (0.9, 1.3, 1.7, 2.05):
            box(f"{name} front rail {x}", (x, -0.49, 0.48), (0.44, 0.075, 0.11), steel, root, 0.018)
        box(name + " radiator", (1.84, 0, 0.66), (0.18, 1.15, 0.62), cavity, root, 0.025)
    else:
        for x in (-2, -1.62, -1.24, -0.88):
            box(f"{name} rear rail {x}", (x, 0.54, 0.47), (0.42, 0.075, 0.1), steel, root, 0.015)
        box(name + " boot cavity", (-1.65, 0.22, 0.69), (0.8, 0.75, 0.42), cavity, root, 0.04)
    return root


def load_physics():
    path = PHYSICS / "impact-96.npz"
    if not path.is_file():
        return None, None
    data = np.load(path, allow_pickle=False)
    required = {
        "time",
        "vehicle_position",
        "vehicle_quaternion_wxyz",
        "wheel_center",
        "wheel_quaternion_wxyz",
        "tire_scale",
        "suspension_compression",
        "nodes_rest",
        "nodes_vehicle",
        "nodes_xyz",
        "member_pairs",
        "member_vehicle",
        "member_damage",
        "member_broken",
        "part_name",
        "part_vehicle",
        "part_position",
        "part_quaternion_wxyz",
        "part_detached",
        "fragment_position",
        "fragment_quaternion_wxyz",
        "fragment_active",
        "fragment_kind",
    }
    missing = required - set(data.files)
    if missing:
        raise KeyError(f"physics contract missing keys: {sorted(missing)}")
    if data["vehicle_position"].shape[:2] != (COUNT, 2):
        raise ValueError(f"expected {(COUNT, 2)}, got {data['vehicle_position'].shape[:2]}")
    return path, data


def quat_yaw(q):
    w, x, y, z = (float(v) for v in q)
    return math.atan2(2 * (w * z + x * y), 1 - 2 * (y * y + z * z))


def fallback(t):
    if t <= 0:
        silver = np.array((0, 11 * t, 0.56, 0.0))
        black = np.array((-1.35, -4.77 + 20 * t, 0.73, 0.0))
    else:
        k = 1 - math.exp(-5.6 * t)
        silver = np.array((-0.60 * k, 13.2 * t, 0.56, -0.21 * k))
        black = np.array((-1.35 + 0.28 * k, -4.77 + 13 * t, 0.73, 0.08 * k))
    return black, silver, smooth(t / 0.2)


def state(data, index, t):
    if data is None:
        return fallback(t)
    positions = data["vehicle_position"][index]
    quats = data["vehicle_quaternion_wxyz"][index]
    damage = float(np.max(data["member_damage"][index]))
    black = np.r_[positions[0], quat_yaw(quats[0])]
    silver = np.r_[positions[1], quat_yaw(quats[1])]
    return black, silver, min(1, max(0, damage))


def structure_members(data):
    if data is None:
        return []
    steel = (
        mat("SUV structural steel", (0.075, 0.09, 0.10, 1), metal=0.82, rough=0.31),
        mat("Sedan structural steel", (0.105, 0.115, 0.12, 1), metal=0.78, rough=0.34),
    )
    members = []
    for index, (a, b) in enumerate(data["member_pairs"]):
        bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=1, depth=2)
        value = bpy.context.object
        value.name = f"Solved member {index:02}"
        value.data.materials.append(steel[int(data["member_vehicle"][index])])
        value["member_index"] = index
        members.append(value)
        for frame in range(1, COUNT + 1):
            start = Vector(data["nodes_xyz"][frame - 1, a])
            end = Vector(data["nodes_xyz"][frame - 1, b])
            axis = end - start
            length = axis.length
            value.location = (start + end) * 0.5
            value.rotation_mode = "QUATERNION"
            value.rotation_quaternion = axis.to_track_quat("Z", "Y")
            damage = float(data["member_damage"][frame - 1, index])
            radius = 0.028 * (1 - 0.35 * damage)
            value.scale = (radius, radius, max(0.001, length * 0.5))
            value.hide_render = bool(data["member_broken"][frame - 1, index])
            value.keyframe_insert("location", frame=frame)
            value.keyframe_insert("rotation_quaternion", frame=frame)
            value.keyframe_insert("scale", frame=frame)
            value.keyframe_insert("hide_render", frame=frame)
    return members


def wheel_mesh(controls, label):
    for value in controls["root"].children_recursive:
        if value.type == "EMPTY" and value.get("vehicle_wheel") and value.get("wheel_label") == label:
            meshes = [child for child in value.children_recursive if child.type == "MESH"]
            if len(meshes) != 1:
                raise RuntimeError(f"wheel {label} expected one mesh, got {meshes}")
            return meshes[0]
    raise KeyError(label)


def animate(vehicles, data):
    damage_keys = []
    tires = {}
    for tag, controls in vehicles.items():
        controls["root"].rotation_euler.z = math.pi / 2
        bpy.context.view_layer.update()
        for panel in controls["panels"]:
            key = crush_key(panel, controls["root"], tag)
            if key:
                damage_keys.append(key)
        for label, hub in controls["hubs"].items():
            tires[tag, label] = tire_keys(
                wheel_mesh(controls, label), controls["root"], hub, float(hub["wheel_radius"])
            )
    for frame in range(1, COUNT + 1):
        t = T0 + (frame - 1) / FPS
        black, silver, damage = state(data, frame - 1, t)
        for tag, pose in (("black", black), ("silver", silver)):
            controls = vehicles[tag]
            root = controls["root"]
            vehicle_index = 0 if tag == "black" else 1
            com_height = 0.73 if tag == "black" else 0.56
            # Physics positions are centres of mass. Vehicle roots sit on the road.
            root.location = (pose[0], pose[1], pose[2] - com_height)
            root.keyframe_insert("location", frame=frame)
            if data is None:
                root.rotation_mode = "XYZ"
                root.rotation_euler = (0, 0, math.pi / 2 + pose[3])
                root.keyframe_insert("rotation_euler", frame=frame)
            else:
                root.rotation_mode = "QUATERNION"
                root.rotation_quaternion = Quaternion(
                    data["vehicle_quaternion_wxyz"][frame - 1, vehicle_index]
                ) @ Quaternion((0, 0, 1), math.pi / 2)
                root.keyframe_insert("rotation_quaternion", frame=frame)
            speed = (20 if tag == "black" else 11) if t < 0 else (13 if tag == "black" else 13.2)
            for label, pivot in controls["spins"].items():
                wheel_index = ("FL", "FR", "RL", "RR").index(label)
                spin = (
                    float(data["wheel_spin_radians"][frame - 1, vehicle_index, wheel_index])
                    if data is not None
                    else speed * (t - T0) / (0.370 if tag == "black" else 0.335)
                )
                pivot.rotation_euler[1] = spin
                pivot.keyframe_insert("rotation_euler", frame=frame)
                loaded, impact = tires[tag, label]
                loaded.value = 0.46
                contact = "FR" if tag == "black" else "RL"
                if data is None:
                    impact.value = damage * (0.92 if label == contact else 0.18)
                else:
                    scale = data["tire_scale"][frame - 1, vehicle_index, wheel_index]
                    impact.value = min(1, max(0, float(1 - scale[2]) * 5.5))
                    hub = controls["hubs"][label]
                    bpy.context.view_layer.update()
                    hub.location = root.matrix_world.inverted() @ Vector(
                        data["wheel_center"][frame - 1, vehicle_index, wheel_index]
                    )
                    hub.keyframe_insert("location", frame=frame)
                loaded.keyframe_insert("value", frame=frame)
                impact.keyframe_insert("value", frame=frame)
        for key in damage_keys:
            key.value = damage
            key.keyframe_insert("value", frame=frame)
    for action in bpy.data.actions:
        for curve in action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = "LINEAR"


def fragment_geometry(data):
    if data is None:
        return []
    metal = mat("Torn sheet metal", (0.12, 0.14, 0.15, 1), metal=0.74, rough=0.31)
    glass = mat("Tempered glass", (0.18, 0.31, 0.37, 1), rough=0.07, transmission=0.82, coat=0.2)
    result = []
    kinds = data["fragment_kind"]
    for index, kind in enumerate(kinds):
        name = kind.decode() if isinstance(kind, bytes) else str(kind)
        rng = random.Random(7000 + index)
        size = rng.uniform(0.018, 0.08)
        value = mesh(
            f"Fragment {index:03} {name}",
            [(-size, -size * 0.5, 0), (size, -size * 0.2, 0), (rng.uniform(-size, size), size, 0)],
            [(0, 1, 2)],
            glass if "glass" in name.lower() else metal,
        )
        for frame in range(1, COUNT + 1):
            active = bool(data["fragment_active"][frame - 1, index])
            value.hide_render = not active
            value.keyframe_insert("hide_render", frame=frame)
            if active:
                value.location = data["fragment_position"][frame - 1, index]
                value.rotation_mode = "QUATERNION"
                value.rotation_quaternion = data["fragment_quaternion_wxyz"][frame - 1, index]
                value.keyframe_insert("location", frame=frame)
                value.keyframe_insert("rotation_quaternion", frame=frame)
        result.append(value)
    return result


def aim(camera, target):
    camera.rotation_euler = (Vector(target) - camera.location).to_track_quat("-Z", "Y").to_euler()


def make_cameras(data):
    specs = {
        "main": ((-8.45, 0, 1.45), 32, 5.6),
        "wheel": ((-4.1, -0.4, 0.52), 76, 4.0),
        "structure": ((-5.8, -0.4, 1.15), 82, 5.6),
        "overhead": ((-9, -7, 11), 48, 2.4),
    }
    focus = new_obj("Camera focus")
    values = {}
    for name, (_, lens, fstop) in specs.items():
        camera_data = bpy.data.cameras.new("CAM " + name + ".data")
        camera_data.lens = lens
        camera_data.sensor_width = 36
        camera_data.dof.use_dof = True
        camera_data.dof.focus_object = focus
        camera_data.dof.aperture_fstop = fstop
        camera_data.dof.aperture_blades = 9
        values[name] = new_obj("CAM " + name, camera_data)
    for frame in range(1, COUNT + 1):
        t = T0 + (frame - 1) / FPS
        black, silver, _ = state(data, frame - 1, t)
        center = (black[:3] + silver[:3]) * 0.5
        focus.location = center + (0, 0.15, 0.65)
        focus.keyframe_insert("location", frame=frame)
        for name, (offset, _, _) in specs.items():
            camera = values[name]
            if name == "main":
                separation = abs(float(silver[1] - black[1]))
                camera.location = center + np.asarray((-8.45, 0, 1.45))
                camera.data.lens = min(42, max(20, 36 * 8.45 / (separation + 5.2)))
                camera.data.keyframe_insert("lens", frame=frame)
                target = center + (0, 0.10, 0.68)
            elif name == "wheel":
                camera.location = silver[:3] + np.asarray(offset)
                target = silver[:3] + (-0.78, -1.12, 0.32)
            elif name == "overhead":
                camera.location = center + np.asarray(offset)
                target = center + (0, 1.3, 0)
            else:
                camera.location = center + np.asarray(offset)
                target = center + (-0.15, 0.1, 0.54)
            aim(camera, target)
            camera.keyframe_insert("location", frame=frame)
            camera.keyframe_insert("rotation_euler", frame=frame)
    return values


def configure():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.frame_start = 1
    scene.frame_end = COUNT
    scene.render.fps = FPS
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 800
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGB"
    scene.render.image_settings.color_depth = "16"
    scene.render.use_motion_blur = True
    scene.render.motion_blur_shutter = 0.42
    scene.view_settings.view_transform = "AgX"
    scene.view_settings.look = "AgX - Medium Low Contrast"
    scene.view_settings.exposure = 0.75
    world()
    city()
    vehicles = {tag: pursuers.make(tag, ASSETS) for tag in ("black", "silver")}
    tune_vehicle_materials()
    physics_path, data = load_physics()
    animate(vehicles, data)
    structure_members(data)
    fragment_geometry(data)
    camera_values = make_cameras(data)
    scene.camera = camera_values["main"]
    scene["coordinate_contract"] = "+Y forward, +X right, +Z up"
    scene["first_contact_time_s"] = 0.0
    scene["physics_source"] = (
        str(physics_path.relative_to(ROOT)) if physics_path else "fallback-visualization"
    )
    scene["asset_quality"] = "Tevy CC0 LOD0: 44,605 and 149,996 source triangles"
    scene.frame_set(1)
    return physics_path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=HERE / "impact-optics.blend")
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else [])
    RUNTIME.mkdir(parents=True, exist_ok=True)
    physics_path = configure()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()))
    report = {
        "scene": str(args.output),
        "frames": COUNT,
        "fps": FPS,
        "time_s": [T0, T1],
        "physics": str(physics_path) if physics_path else None,
        "coordinate_contract": "+Y forward, +X right, +Z up",
        "cameras": ["main", "wheel", "structure", "overhead"],
        "source_assets": {
            "black_suv": str(ASSETS / "motors-suv-import-full.glb"),
            "silver_sedan": str(ASSETS / "motors-family-sedan-import-full.glb"),
            "environment": str(ROOT / ".runtime/aftershock/modern_evening_street.hdr"),
        },
    }
    (HERE / "build.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2).replace(str(ROOT) + "/", "") + "\n"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
