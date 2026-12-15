"""Translate ALL roots equally at every time sample to keep the car near the Cycles origin."""

import bpy

s = bpy.context.scene
roots = [ob for ob in s.objects if ob.parent is None]
rig = bpy.data.objects.new("Travelling origin", None)
s.collection.objects.link(rig)
for f in range(0, 483):
    s.frame_set(f)
    rig.location.x = -s.objects["Suspended body"].location.x
    rig.keyframe_insert("location", index=0, frame=f)
for fc in rig.animation_data.action.fcurves:
    for k in fc.keyframe_points:
        k.interpolation = "LINEAR"
for ob in roots:
    ob.parent = rig
s.frame_set(1)
# The travelling origin removes the longitudinal travel of the coachwork during exposure.
# Sample it at shutter centre. Leave in-shutter motion on wheels, road and camera.
for part in s.objects["Suspended body"].children_recursive:
    part.cycles.use_motion_blur = False
s.render.filepath = "//frames/"
bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath("//rolling.blend"), compress=True)
