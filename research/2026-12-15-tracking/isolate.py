import os

import bpy

s = bpy.context.scene
m = os.getenv("MODE")
if m == "nomotion":
    s.render.use_motion_blur = False
if m == "noshadow":
    for ob in s.objects:
        if ob.parent is None and ob.type == "MESH" and "Street" not in ob.name:
            ob.hide_render = True
if m == "nodof":
    s.camera.data.dof.use_dof = False
if m == "noshader":
    for ob in s.objects:
        if ob.name == "body":
            x = bpy.data.materials.new("Plain")
            x.use_nodes = True
            x.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (
                0.55,
                0.01,
                0.03,
                1,
            )
            ob.data.materials[0] = x
if m == "nostreet":
    for ob in s.objects:
        if ob.parent is None and ob.type == "MESH" and "Street" in ob.name:
            ob.hide_render = True
if m == "nogrid":
    for ob in s.objects:
        if ob.name.startswith("Fence") or ob.name.startswith("Truss"):
            ob.hide_render = True
exec(open("render.py").read())
