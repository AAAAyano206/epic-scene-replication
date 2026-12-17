"""Create a quick local street preview without changing production lighting."""

import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parent))
from street import build


def point_at(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


build()
scene = bpy.context.scene
scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.render.resolution_x = 960
scene.render.resolution_y = 540
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = "PNG"
scene.render.filepath = str(Path(__file__).with_name("preview.png"))
scene.render.film_transparent = False
scene.view_settings.look = "AgX - Medium High Contrast"
scene.world.use_nodes = True
scene.world.node_tree.nodes["Background"].inputs["Color"].default_value = (.19, .23, .29, 1)
scene.world.node_tree.nodes["Background"].inputs["Strength"].default_value = .38
bpy.ops.object.camera_add(location=(8.4, 555, 6.2))
camera = bpy.context.object
camera.data.lens = 30
camera.data.sensor_width = 36
point_at(camera, (0, 665, 3.2))
scene.camera = camera
for location, energy, size in (((-17, 535, 22), 1700, 22), ((20, 630, 17), 1050, 28)):
    bpy.ops.object.light_add(type="AREA", location=location)
    light = bpy.context.object
    light.data.energy = energy
    light.data.shape = "DISK"
    light.data.size = size
    point_at(light, (0, 625, 0))
bpy.ops.object.light_add(type="SUN", location=(-10, 560, 55))
sun = bpy.context.object
sun.data.energy = 2.1
sun.data.angle = math.radians(12)
sun.rotation_euler = (math.radians(28), math.radians(-18), math.radians(-38))
bpy.ops.render.render(write_still=True)
