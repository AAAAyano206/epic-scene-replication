"""Viewport-independent mill district and practical side lighting for the 96 Hz plate."""

import bpy, random
from mathutils import Vector

s = bpy.context.scene
random.seed(318)
for o in bpy.data.objects:
    if o.name.startswith(("Pole -", "Street lamp -", "Window ", "Warehouse ", "Skyline ")):
        o.hide_render = True


def mat(name, rgb, metal=0, rough=0.45, light=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = m.node_tree.nodes.get("Principled BSDF")
    n.inputs["Base Color"].default_value = (*rgb, 1)
    n.inputs["Roughness"].default_value = rough
    n.inputs["Metallic"].default_value = metal
    if light:
        n.inputs["Emission Color"].default_value = (*rgb, 1)
        n.inputs["Emission Strength"].default_value = light
    return m


brick = bpy.data.materials["Industrial brick"]
for name in ("Industrial brick", "Wet asphalt", "Pavement"):
    m = bpy.data.materials.get(name)
    if not m:
        continue
    for n in m.node_tree.nodes:
        if n.type == "TEX_IMAGE":
            n.projection = "BOX"
            n.projection_blend = 0.08
        if n.type == "MAPPING":
            n.inputs["Scale"].default_value = {
                "Wet asphalt": (4.5, 32, 0.25),
                "Pavement": (1, 44, 0.2),
                "Industrial brick": (3, 7.4, 6.6),
            }[name]
    if name == "Wet asphalt":
        n = m.node_tree.nodes["Principled BSDF"]
        n.inputs["Roughness"].default_value = 0.28
        n.inputs["Coat Weight"].default_value = 0.45
        n.inputs["Coat Roughness"].default_value = 0.18
stone = mat("Warm lintel", (0.22, 0.17, 0.12), 0, 0.7)
soot = mat("Cast iron", (0.032, 0.031, 0.03), 0.58, 0.37)
old = mat("Oxide", (0.085, 0.04, 0.021), 0.5, 0.38)
wood = mat("Shutter", (0.041, 0.054, 0.042), 0.1, 0.48)
dark = mat("Soot", (0.005, 0.007, 0.008))
panes = [
    mat("Water glass " + str(i), rgb, 0.46, 0.14)
    for i, rgb in enumerate([(0.068, 0.098, 0.135), (0.028, 0.039, 0.056), (0.105, 0.123, 0.139)])
]
amber = mat("Sodium light", (1, 0.457, 0.124), 0, 0.36, 3)
glow = mat("Factory light", (0.82, 0.395, 0.149), 0.2, 0.24, 1.05)
batches = {}


def block(m, x, y, z, w, l, h):
    v, f = batches.setdefault(m, ([], []))
    i = len(v)
    v.extend(
        (x + dx * w / 2, y + dy * l / 2, z + dz * h / 2)
        for dx, dy, dz in (
            (-1, -1, -1),
            (1, -1, -1),
            (1, 1, -1),
            (-1, 1, -1),
            (-1, -1, 1),
            (1, -1, 1),
            (1, 1, 1),
            (-1, 1, 1),
        )
    )
    f.extend(
        tuple(i + k for k in face)
        for face in ((0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7))
    )


for j, y in enumerate(range(-50, 105, 13)):
    x = 10.4 + random.random() * 0.8
    h = random.choice([7, 9, 11])
    # A distinct facade per building keeps box projection at masonry scale.
    block(brick.copy(), x + 4.5, y, h / 2, 9, 12.85, h)
    block(stone, x - 0.08, y, 0.5, 0.32, 12.8, 0.74)
    block(stone, x - 0.08, y, 4.4, 0.4, 12.88, 0.17)
    for a in (-6.2, -2.07, 2.07, 6.2):
        block(old, x - 0.19, y + a, 2.65, 0.27, 0.11, 5.3)
        block(stone, x - 0.2, y + a, 0.63, 0.4, 0.5, 1.18)
    for col in range(3):
        cy = y - 4.13 + col * 4.13
        for row in range(3):
            z = 2.49 + row * 2.88
            block(stone, x - 0.12, cy, z + 1.16, 0.23, 3.1, 0.18)
            block(stone, x - 0.24, cy, z - 1.14, 0.53, 3.04, 0.18)
            block(dark, x - 0.16, cy, z, 0.11, 2.91, 2.24)
            if row == 0 and (j + col) % 3 == 0:
                block(wood, x - 0.21, cy, 2, 0.1, 3.27, 3.83)
                for i in range(17):
                    block(soot, x - 0.28, cy, 0.25 + i * 0.211, 0.062, 3.26, 0.024)
                block(amber, x - 0.39, cy, 4.12, 0.22, 0.68, 0.082)
                continue
            pane = glow if random.random() < 0.22 else random.choice(panes)
            for r in range(4):
                for l in range(5):
                    block(
                        pane if random.random() < 0.9 else random.choice(panes),
                        x - 0.235,
                        cy + (l - 2) * 0.551,
                        z + (r - 1.5) * 0.518,
                        0.05,
                        0.51,
                        0.477,
                    )
    for side in (-1, 1):
        block(soot, x - 0.48, y + side * 6.08, 3.12, 0.14, 0.14, 6.24)
    for i in range(9):
        block(soot, 8.12, y + (i - 4) * 1.45, 0.6, 0.056, 0.056, 1.2)
    block(soot, 8.12, y, 1.14, 0.083, 12.94, 0.085)
    block(soot, 8.12, y, 0.4, 0.05, 12.94, 0.04)
for m, (v, f) in batches.items():
    me = bpy.data.meshes.new(m.name + " geometry")
    me.from_pydata(v, [], f)
    me.materials.append(m)
    me.update()
    ob = bpy.data.objects.new("Docks " + m.name, me)
    s.collection.objects.link(ob)
# A late, raking key light with a neutral, diffuse sky.
sun = bpy.data.lights.new("Low sun", "SUN")
sun.energy = 3.1
sun.color = (1, 0.695, 0.42)
sun.angle = 0.082
lamp = bpy.data.objects.new("Low sun", sun)
s.collection.objects.link(lamp)
lamp.rotation_euler = Vector((0.64, -0.81, -0.32)).to_track_quat("-Z", "Y").to_euler()
s.view_settings.look = "AgX - Medium High Contrast"
cam = bpy.data.objects["CAM main"]
cam.data.dof.aperture_fstop = 2.5
cam.data.shift_y = -0.028
s.render.fps = 96
# Break up the uniform highlight around the tyre sidewall and satin arch trim.
for m in bpy.data.materials:
    if m.get("vehicle_role") != "tire-rubber" or not m.use_nodes:
        continue
    nt = m.node_tree
    b = nt.nodes.get("Principled BSDF")
    if b is None:
        continue
    b.inputs["Base Color"].default_value = (0.012, 0.014, 0.017, 1)
    b.inputs["Roughness"].default_value = 0.44
    b.inputs["Coat Weight"].default_value = 0.13
    b.inputs["Coat Roughness"].default_value = 0.27
    tex = nt.nodes.new("ShaderNodeTexNoise")
    tex.inputs["Scale"].default_value = 195
    tex.inputs["Detail"].default_value = 2.5
    b1 = nt.nodes.new("ShaderNodeBump")
    b1.inputs["Strength"].default_value = 0.27
    b1.inputs["Distance"].default_value = 0.002
    nt.links.new(tex.outputs["Fac"], b1.inputs["Height"])
    nt.links.new(b1.outputs["Normal"], b.inputs["Normal"])
