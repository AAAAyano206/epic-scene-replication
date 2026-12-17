"""Render one route-scale view of the city grid."""
import math,sys
from pathlib import Path
import bpy
from mathutils import Vector
sys.path.insert(0,str(Path(__file__).resolve().parent))
from street import build
def point_at(obj,point):obj.rotation_euler=(Vector(point)-obj.location).to_track_quat("-Z","Y").to_euler()
build();scene=bpy.context.scene;scene.render.engine="BLENDER_EEVEE_NEXT";scene.render.resolution_x=1280;scene.render.resolution_y=720
scene.render.resolution_percentage=100;scene.render.image_settings.file_format="PNG";scene.render.filepath=str(Path(__file__).with_name("preview.png"))
scene.view_settings.look="AgX - Medium High Contrast";scene.world.use_nodes=True;scene.world.node_tree.nodes["Background"].inputs["Color"].default_value=(.13,.17,.20,1)
bpy.ops.object.camera_add(location=(-35,245,42));camera=bpy.context.object;camera.data.lens=31;point_at(camera,(95,335,3.2));scene.camera=camera
bpy.ops.object.light_add(type="SUN",location=(-20,250,80));sun=bpy.context.object;sun.data.energy=2.2;sun.data.angle=math.radians(13);sun.rotation_euler=(math.radians(29),math.radians(-15),math.radians(-38))
bpy.ops.render.render(write_still=True)
