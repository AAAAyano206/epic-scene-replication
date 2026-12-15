"""Roadside wheel insert, camera travels with chassis. Focus on outer sidewall."""

import bpy
from mathutils import Vector

s = bpy.context.scene
o = bpy.data.objects
root = o["Pursuer.black"]
cam = o["CAM wheel"]
cam.animation_data_clear()
cam.data.lens = 42
cam.data.dof.focus_object = None
cam.data.dof.focus_distance = 1.80
cam.data.dof.aperture_fstop = 5.6
for frame in range(1, 338):
    s.frame_set(frame)
    M = root.matrix_world
    cam.location = M @ Vector((0.94, 2.72, 0.33))
    target = M @ Vector((1.62, 0.84, 0.333))
    cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()
    cam.keyframe_insert("location", frame=frame)
    cam.keyframe_insert("rotation_euler", frame=frame)
s.frame_set(1)
