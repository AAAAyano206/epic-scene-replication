"""Render and measure the CC0 pickup adapter inside Blender."""

from pathlib import Path
import hashlib
import json
import sys

import bpy
from mathutils import Vector


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
UPSTREAM = ROOT / "research/2026-12-17-switchyard"
sys.path.insert(0, str(UPSTREAM))
sys.path.insert(0, str(HERE))
from vehicles import fleet  # noqa: E402
import pickup  # noqa: E402


bpy.ops.wm.read_factory_settings(use_empty=True)
pickup.install(fleet)
source_hash = hashlib.sha256(pickup.SOURCE.read_bytes()).hexdigest()
assert source_hash == "aad5d59ed3c8dc914a42957f7b40d031b04d69cf33921e41c7f24b6381024d89"
gold = fleet.make("gold", 0, with_damage=False)
blue = fleet.make("blue", 1, with_damage=False)
gold.root.location = (-1.25, 0.0, 0.0)
blue.root.location = (1.25, -0.2, 0.0)
fleet.pose(gold, travel=31.0, steer=0.21, t=1.2)
fleet.pose(blue, travel=28.0, steer=-0.13, t=1.2)
bpy.context.view_layer.update()

for car in (gold, blue):
    assert len(car.wheels) == 4
    assert len(car.steering) == 2
    assert car.root.get("asset_family") == "tevy-cc0-crew-cab-pickup-v1"
    assert car.root.get("detail_objects") >= 140
    assert list(car.root["tow_left_local"]) == list(pickup.TOW_LEFT_LOCAL_M)
    assert abs(car.wheel_radius - pickup.WHEEL_RADIUS_M) < 1e-8
    head = next(obj for obj in car.root.children_recursive if obj.name.endswith("driver.head"))
    local_head = car.root.matrix_world.inverted() @ head.matrix_world.translation
    assert local_head.x < -0.25
    wheel_minimum = min(
        (car.root.matrix_world.inverted() @ (wheel.matrix_world @ Vector(vertex.co))).z
        for wheel in car.wheels
        for vertex in wheel.data.vertices
    )
    print("GROUND", car.kind, wheel_minimum, car.ride_height, wheel_minimum + car.ride_height)
    assert -0.012 <= wheel_minimum + car.ride_height <= 0.002
    source_meshes = [
        obj for obj in car.root.children_recursive
        if obj.type == "MESH" and obj.get("source_part")
    ]
    inverse = car.root.matrix_world.inverted()
    points = [
        inverse @ (obj.matrix_world @ Vector(corner))
        for obj in source_meshes for corner in obj.bound_box
    ]
    dimensions = tuple(
        max(point[axis] for point in points) - min(point[axis] for point in points)
        for axis in range(3)
    )
    print("BOUNDS", car.kind, tuple(round(min(p[a] for p in points), 4) for a in range(3)), tuple(round(max(p[a] for p in points), 4) for a in range(3)))
    for measured, expected in zip(dimensions, pickup.TARGET_DIMENSIONS_M):
        assert abs(measured - expected) < 0.04, (measured, expected, dimensions)

assert gold.body.material_slots[0].material != blue.body.material_slots[0].material

bpy.ops.mesh.primitive_plane_add(size=60)
road = bpy.context.object
material = bpy.data.materials.new("test.wet-road")
material.use_nodes = True
node = material.node_tree.nodes.get("Principled BSDF")
node.inputs["Base Color"].default_value = (0.025, 0.03, 0.035, 1)
node.inputs["Roughness"].default_value = 0.22
road.data.materials.append(material)
for location, energy, size in (((-7, 6, 9), 1800, 7), ((8, -4, 4), 1000, 5)):
    bpy.ops.object.light_add(type="AREA", location=location)
    bpy.context.object.data.energy = energy
    bpy.context.object.data.shape = "RECTANGLE"
    bpy.context.object.data.size = size
bpy.ops.object.light_add(type="SUN", location=(0, 0, 8))
bpy.context.object.data.energy = 2.5
bpy.context.object.rotation_euler = (0.45, -0.42, -0.75)

bpy.ops.object.camera_add()
camera = bpy.context.object
scene = bpy.context.scene
scene.camera = camera
scene.render.engine = "BLENDER_EEVEE"
scene.render.resolution_x = 960
scene.render.resolution_y = 540
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 94
scene.world = bpy.data.worlds.new("test.world")
scene.world.color = (0.08, 0.12, 0.18)
scene.view_settings.look = "AgX - Medium High Contrast"

views = {
    "front": ((7.8, 12.8, 3.1), (0, 0.5, 0.9), 62),
    "rear": ((-7.5, -12.4, 3.0), (0, -0.3, 0.9), 62),
    "cabin": ((-4.2, 2.0, 2.25), (0.82, 0.49, 1.38), 94),
}
for name, (position, target, lens) in views.items():
    for obj in [gold.root, *gold.root.children_recursive]:
        obj.hide_render = name == "cabin"
    camera.location = position
    camera.rotation_euler = (Vector(target) - camera.location).to_track_quat("-Z", "Y").to_euler()
    camera.data.lens = lens
    scene.render.filepath = str(HERE / f"validation-{name}.jpg")
    bpy.ops.render.render(write_still=True)
for obj in [gold.root, *gold.root.children_recursive]:
    obj.hide_render = False

payload = {
    "source_sha256": source_hash,
    "dimensions_m": pickup.TARGET_DIMENSIONS_M,
    "wheelbase_m": pickup.WHEELBASE_M,
    "wheel_radius_m": pickup.WHEEL_RADIUS_M,
    "cg_local_m": pickup.CG_LOCAL_M,
    "tow_left_local_m": pickup.TOW_LEFT_LOCAL_M,
    "tow_right_local_m": pickup.TOW_RIGHT_LOCAL_M,
    "cars": [gold.kind, blue.kind],
    "wheels_per_car": [len(gold.wheels), len(blue.wheels)],
    "steering_per_car": [len(gold.steering), len(blue.steering)],
    "procedural_detail_objects_per_car": gold.root["detail_objects"],
}
(HERE / "validation.json").write_text(json.dumps(payload, indent=2) + "\n")
print(json.dumps(payload, indent=2))
