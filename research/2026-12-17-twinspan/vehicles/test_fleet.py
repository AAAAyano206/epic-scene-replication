"""Blender 内运行的轻量车辆装配检查。"""

from pathlib import Path
import json
import sys

import bpy
from mathutils import Vector


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from vehicles import fleet  # noqa: E402


def local_bounds(objects, owner):
    inverse = owner.matrix_world.inverted()
    points = [
        inverse @ (obj.matrix_world @ Vector(corner))
        for obj in objects if obj.type == "MESH"
        for corner in obj.bound_box
    ]
    minimum = Vector(tuple(min(point[axis] for point in points) for axis in range(3)))
    maximum = Vector(tuple(max(point[axis] for point in points) for axis in range(3)))
    return minimum, maximum


def local_vertex_bounds(objects, owner):
    inverse = owner.matrix_world.inverted()
    points = [
        inverse @ (obj.matrix_world @ vertex.co)
        for obj in objects
        for vertex in obj.data.vertices
    ]
    minimum = Vector(tuple(min(point[axis] for point in points) for axis in range(3)))
    maximum = Vector(tuple(max(point[axis] for point in points) for axis in range(3)))
    return minimum, maximum


bpy.ops.wm.read_factory_settings(use_empty=True)
cars = [
    fleet.make("gold", 0, with_damage=False),
    fleet.make("blue", 1, with_damage=False),
    fleet.make("police", 2),
]
for i, car in enumerate(cars):
    car.root.location = ((i - 1) * 3.2, 0, 0)
    fleet.pose(car, travel=22.0 + i, steer=0.21 - 0.18 * i, t=1.75,
               damage=0.72 if car.kind == "police" else 0.0, side=0)

assert all(len(car.wheels) == 4 for car in cars)
assert all(len(car.steering) == 2 for car in cars)
assert not cars[0].damage_keys and not cars[1].damage_keys
assert abs(cars[2].damage_keys[0].value - 0.72) < 1e-5
bpy.context.view_layer.update()
for car in cars:
    for wheel in car.wheels:
        axis = (car.root.matrix_world.inverted() @ wheel.matrix_world).to_3x3() @ Vector((1,0,0))
        assert axis.normalized().x * wheel.rotation_euler.x < -1.0
    for pivot in car.steering:
        normal = ((car.root.matrix_world.inverted() @ pivot.matrix_world).to_3x3().col[pivot["vertical"]]).normalized()
        assert normal.z > .999
assert abs(cars[0].steering[0].rotation_euler[cars[0].steering[0]["vertical"]] - 0.21) < 1e-5
for car in cars:
    wheel_inverse = car.wheels[0].matrix_world.inverted()
    wheel_points = [
        wheel_inverse @ (child.matrix_world @ Vector(corner))
        for child in car.wheels[0].children_recursive if child.type == "MESH"
        for corner in child.bound_box
    ]
    wheel_dimensions = tuple(
        max(point[axis] for point in wheel_points) - min(point[axis] for point in wheel_points)
        for axis in range(3)
    )
    assert wheel_dimensions[0] < wheel_dimensions[1], (car.kind, wheel_dimensions)
    assert wheel_dimensions[0] < wheel_dimensions[2], (car.kind, wheel_dimensions)
assert cars[2].light_materials[0] is not cars[2].light_materials[1]

# 模板与克隆隔离：源文件中的每件物体都必须隐藏，约束和修改器不得回指源件。
template_objects = {obj for objects in fleet._template_imports.values() for obj in objects}
assert template_objects and all(obj.hide_render and obj.hide_viewport for obj in template_objects)
for car in cars:
    for obj in car.root.children_recursive:
        for constraint in obj.constraints:
            if hasattr(constraint, "target"):
                assert constraint.target not in template_objects
        for modifier in obj.modifiers:
            if hasattr(modifier, "object"):
                assert modifier.object not in template_objects

bpy.context.view_layer.update()
measurements = {}
for car in cars:
    source_meshes = [obj for obj in car.root.children_recursive if obj.get("source_part")]
    minimum, maximum = local_bounds(source_meshes, car.root)
    dimensions = maximum - minimum
    expected = (2.10, 5.20) if car.kind != "police" else (1.98, 5.05)
    assert abs(dimensions.x - expected[0]) < 0.08, (car.kind, dimensions)
    assert abs(dimensions.y - expected[1]) < 0.03, (car.kind, dimensions)
    wheel_meshes = [
        obj for wheel in car.wheels
        for obj in (([wheel] if wheel.type == "MESH" else []) + [
            child for child in wheel.children_recursive if child.type == "MESH"
        ])
    ]
    # 旋转后的轮胎不能用对象 AABB 的八个角测接地，否则矩形包围盒会随相位
    # 虚增约 8 cm；直接测真实网格顶点。
    wheel_minimum, _ = local_vertex_bounds(wheel_meshes, car.root)
    assert -0.009 <= wheel_minimum.z <= 0.001, (
        car.kind, wheel_minimum.z, car.ride_height, car.motion.location.z,
    )
    driver = next(obj for obj in car.root.children_recursive if obj.name.endswith("driver.head"))
    driver_local = car.root.matrix_world.inverted() @ driver.matrix_world.translation
    assert driver_local.x < -0.18, (car.kind, driver_local)
    driver_parts = [obj for obj in car.root.children_recursive if ".driver." in obj.name]
    _, driver_maximum = local_bounds(driver_parts, car.root)
    roof_clearance = maximum.z - driver_maximum.z
    assert roof_clearance > 0.12, (car.kind, roof_clearance)
    plates = [obj for obj in car.root.children_recursive if ".plate-" in obj.name and obj.type == "MESH"]
    for plate in plates:
        plate_local = car.root.matrix_world.inverted() @ plate.matrix_world.translation
        assert abs(plate_local.y) > 2.30 and plate_local.z < 0.85, (car.kind, plate_local)
    measurements[car.kind] = {
        "source_dimensions_m": [round(value, 4) for value in dimensions],
        "wheel_min_z_m": round(wheel_minimum.z, 4),
        "driver_position_m": [round(value, 4) for value in driver_local],
        "driver_roof_clearance_m": round(roof_clearance, 4),
    }

# 低分辨率实拍材质检查。镜头朝向车辆前部，警车前部车损应清楚可见。
bpy.ops.mesh.primitive_plane_add(size=70)
road = bpy.context.object
road.name = "validation.wet-road"
road_material = bpy.data.materials.new("validation.wet-road")
road_material.diffuse_color = (0.07, 0.08, 0.09, 1)
road_material.use_nodes = True
road_node = road_material.node_tree.nodes.get("Principled BSDF")
road_node.inputs["Base Color"].default_value = (0.07, 0.08, 0.09, 1)
road_node.inputs["Metallic"].default_value = 0.05
road_node.inputs["Roughness"].default_value = 0.32
road.data.materials.append(road_material)

bpy.ops.object.light_add(type="AREA", location=(1, 3, 9))
bpy.context.object.data.energy = 2100
bpy.context.object.data.shape = "RECTANGLE"
bpy.context.object.data.size = 7
bpy.ops.object.light_add(type="AREA", location=(-7, 2, 4))
bpy.context.object.data.energy = 1100
bpy.context.object.data.color = (0.74, 0.84, 1.0)
bpy.context.object.data.size = 5
bpy.ops.object.light_add(type="AREA", location=(8, -4, 3))
bpy.context.object.data.energy = 800
bpy.context.object.data.color = (1.0, 0.84, 0.66)
bpy.context.object.data.size = 4
bpy.ops.object.light_add(type="SUN", location=(0, 0, 8))
bpy.context.object.data.energy = 2.2
bpy.context.object.rotation_euler = (0.42, -0.55, -0.35)

bpy.ops.object.camera_add(location=(9.5, 14.5, 3.5))
camera = bpy.context.object
camera.rotation_euler = (Vector((0.0, 0.4, 0.9)) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.lens = 64
bpy.context.scene.camera = camera
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.render.resolution_x = 960
scene.render.resolution_y = 540
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 92
scene.render.film_transparent = False
scene.world = bpy.data.worlds.new("validation.world")
scene.world.use_nodes = True
background = scene.world.node_tree.nodes.get("Background")
background.inputs["Color"].default_value = (0.19, 0.34, 0.62, 1)
background.inputs["Strength"].default_value = 0.72
scene.view_settings.look = "AgX - Medium High Contrast"
views = {
    "front": ((9.5, 14.5, 3.5), (0.0, 0.4, 0.9), 64),
    "rear": ((-9.0, -14.0, 3.3), (0.0, 0.0, 0.9), 64),
}
for label, (position, target, lens) in views.items():
    camera.location = position
    camera.rotation_euler = (Vector(target) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = lens
    scene.render.filepath = str(HERE / f"validation-{label}.jpg")
    bpy.ops.render.render(write_still=True)

# 左舵乘员头顶与车顶检查，隔离蓝车避免另一辆车遮挡。
cars[0].root.hide_render = True
cars[2].root.hide_render = True
camera.location = (-4.3, 3.8, 2.55)
camera.rotation_euler = (Vector((0.0, 0.0, 1.35)) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.lens = 82
scene.render.filepath = str(HERE / "validation-cabin.jpg")
bpy.ops.render.render(write_still=True)
cars[0].root.hide_render = False
cars[2].root.hide_render = False

# 纵向错开放置用于排查原点残留：任何源模型车牌、灯具或车轮都不应留在 y=0。
original_locations = [car.root.location.copy() for car in cars]
for car, y in zip(cars, (0.0, 20.0, 40.0)):
    car.root.location = (0.0, y, 0.0)
camera.location = (18.0, 20.0, 70.0)
camera.rotation_euler = (Vector((0.0, 20.0, 0.8)) - camera.location).to_track_quat("-Z", "Y").to_euler()
camera.data.lens = 28
scene.render.filepath = str(HERE / "validation-spacing.jpg")
bpy.ops.render.render(write_still=True)
for car, location in zip(cars, original_locations):
    car.root.location = location
bpy.context.view_layer.update()

runtime = HERE.parents[2] / ".runtime/twinvehicles"
runtime.mkdir(parents=True, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=str(runtime / "validation.blend"))
(HERE / "validation.json").write_text(json.dumps({
    "cars": [car.kind for car in cars],
    "objects": len(bpy.data.objects),
    "meshes": len(bpy.data.meshes),
    "wheels_per_car": [len(car.wheels) for car in cars],
    "steering_pivots_per_car": [len(car.steering) for car in cars],
    "police_front_damage": cars[2].damage_keys[0].value,
    "wheel_angle_rad": cars[0].wheels[0].rotation_euler.x,
    "measurements": measurements,
    "all_template_objects_hidden": True,
    "clone_references_are_isolated": True,
    "coordinate_convention": "+X right,+Y forward,+Z up; metres",
}, ensure_ascii=False, indent=2) + "\n")
print("fleet validation passed", len(bpy.data.objects), len(bpy.data.meshes))
