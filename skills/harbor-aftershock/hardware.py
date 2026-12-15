"""Exterior details, event-driven brake lamps, and optical smoothing of curved windows."""

import bpy, bmesh
from mathutils import Vector
from math import pi
from core import LOG, read
from sequence import screen
from coachwork import solid, shader
from street import Batch


def plate(root, text, location, front, white, black, blue, alloy):
    pl = bpy.data.objects.new("Registration • " + text, None)
    bpy.context.collection.objects.link(pl)
    pl.parent = root
    pl.location = location
    if front:
        pl.rotation_euler.z = pi
    b = Batch()
    b.box((0, 0, 0), (0.532, 0.012, 0.126), black)
    b.box((0, -0.008, 0), (0.52, 0.007, 0.112), white)
    b.box((-0.242, -0.014, 0), (0.033, 0.005, 0.109), blue)
    for x in [-0.208, 0.221]:
        b.orb((x, -0.017, 0), (0.004, 0.003, 0.004), alloy, 8, 4)
    o = b.finish("Pressed number plate", 0.002)
    o.parent = pl
    t = bpy.data.curves.new("Registration", type="FONT")
    t.body = text
    t.align_x = "CENTER"
    t.align_y = "CENTER"
    t.size = 0.087
    t.space_character = 1.025
    t.extrude = 0.0008
    t.materials.append(black)
    txt = bpy.data.objects.new("Emboss • " + text, t)
    bpy.context.collection.objects.link(txt)
    txt.parent = pl
    txt.location = (0.014, -0.016, 0)
    txt.rotation_euler.x = pi / 2
    return pl


def trim():
    r = bpy.data.objects["Drive.black"]
    charcoal = solid("Intake honeycomb", (0.006, 0.007, 0.008), 0.32, 0.38)
    steel = solid("Edge trim", (0.23, 0.247, 0.274), 0.22, 0.86)
    dark = solid("Powder coat", (0.025, 0.029, 0.035), 0.35, 0.7)
    metal = solid("Bright metal", (0.55, 0.575, 0.602), 0.19, 0.93)
    clear = solid("Sky cold LED", (0.69, 0.85, 1), 0.084, 0.22, 0.9, 14.5)
    blue = solid("Plate marking", (0.012, 0.042, 0.23), 0.41)
    back = solid("Reflective amber", (0.70, 0.395, 0.034), 0.29, 0.17, 0.5)
    ivory = solid("Reflective silver", (0.71, 0.738, 0.70), 0.29, 0.14)
    b = Batch()
    for z in [0.648, 0.698, 0.748, 0.798, 0.848, 0.898]:
        for i in range(-8, 8):
            a = i * 0.05
            x = (i + 1) * 0.05
            b.tube(
                (a, 2.448 - 0.114 * a * a, z),
                (x, 2.448 - 0.114 * x * x, z),
                0.0075,
                steel if z in [0.648, 0.898] else dark,
                8,
            )
    for j in range(-15, 16):
        x = j * 0.024
        b.box((x, 2.444 - 0.114 * x * x, 0.778), (0.009, 0.014, 0.236), charcoal)
    b.box((0, 2.461, 0.79), (0.116, 0.017, 0.05), metal)
    b.box((0, 2.471, 0.79), (0.099, 0.008, 0.039), charcoal)
    for side in [1, -1]:
        for i in range(16):
            x = side * (0.468 + 0.019 * i)
            y = 2.42 - 0.081 * (i / 15) ** 1.75
            z = 0.922 + 0.025 * (i / 15) ** 1.25
            b.box((x, y + 0.012, z), (0.016, 0.016, 0.014), clear)
        for j in [0, 1]:
            x = side * (0.545 + 0.109 * j)
            y = 2.411 - 0.014 * j
            b.tube((x, y - 0.029, 0.885), (x, y + 0.017, 0.885), 0.042, dark, 18)
            b.tube((x, y + 0.018, 0.885), (x, y + 0.019, 0.885), 0.03, metal, 18)
            b.orb((x, y + 0.02, 0.885), (0.022, 0.01, 0.022), clear, 14, 6)
        for j in range(3):
            b.box((side * 0.625, 2.401, 0.4 + j * 0.026), (0.194, 0.021, 0.010), steel)
    # Split lower grille with transverse ribs and a recessed plate plinth.
    for i in range(-16, 16):
        a = i * 0.032
        c = (i + 1) * 0.032
        for j in range(5):
            z = 0.38 + j * 0.026
            y = 2.429 + 0.023 * min(1, j / 2)
            b.tube(
                (a, y - 0.098 * a * a, z), (c, y - 0.098 * c * c, z), 0.015, charcoal, 8
            )
            b.tube(
                (a, y + 0.013 - 0.098 * a * a, z),
                (c, y + 0.013 - 0.098 * c * c, z),
                0.0034,
                dark if j else steel,
                6,
            )
    o = b.finish("Grille / bi-xenon reflectors")
    o.parent = r
    front = plate(r, "NE 17 BKR", (0, 2.461, 0.581), True, ivory, charcoal, blue, steel)
    front.parent = o
    for child in front.children:
        child.hide_render = False
        child.keyframe_insert("hide_render", frame=138)
        child.hide_render = True
        child.keyframe_insert("hide_render", frame=139)
    # Damaged plastic fascia moves back and down into its cavity.
    for k, y, z in [
        (0, 0, 0),
        (136, 0, 0),
        (138, -0.13, 0.00),
        (141, -0.41, -0.025),
        (146, -0.58, -0.06),
    ]:
        o.location = (0, y, z)
        o.keyframe_insert("location", frame=k + 1)
    lamp = shader(clear)[1].inputs["Emission Strength"]
    for k, v in [(1, 14.5), (137, 14.5), (140, 0.05)]:
        lamp.default_value = v
        lamp.keyframe_insert("default_value", frame=k)
    # Remove the front light assembly when torn off.
    o.hide_render = False
    o.keyframe_insert("hide_render", frame=138)
    o.hide_render = True
    o.keyframe_insert("hide_render", frame=139)
    p = plate(r, "NE 17 BKR", (0, -2.45, 0.738), False, back, charcoal, blue, steel)
    rail = Batch()
    rail.box((0, -2.441, 0.927), (0.70, 0.023, 0.014), steel)
    rail.box((0, -2.433, 0.992), (0.146, 0.024, 0.028), dark)
    for i in range(-3, 4):
        rail.box((i * 0.062, -2.435, 1.036), (0.025, 0.008, 0.013), metal)
    bar = rail.finish("Rear trim")
    bar.parent = r
    for ob in [p, bar]:
        first = ob.location.copy()
        for k, d in [
            (1, 0),
            (137, 0),
            (143, 0.022),
            (184, 0.022),
            (187, 0.022),
            (191, 0.022),
            (213, 0.022),
            (220, 0.028),
            (232, 0.076),
        ]:
            ob.location = first + Vector((0, d, d * 0.16))
            ob.rotation_euler.y = -d * 0.54
            ob.keyframe_insert("location", frame=k)
            ob.keyframe_insert("rotation_euler", frame=k)
    b = Batch()
    for side in [-1, 1]:
        for i in range(-8, 8):
            a = i * 0.114
            c = (i + 1) * 0.114
            b.tube(
                (side * (0.899 - a * a * 0.006), a, 0.365),
                (side * (0.899 - c * c * 0.006), c, 0.365),
                0.012,
                steel,
                8,
            )
    skirts = b.finish("Sill / polished rub strip")
    skirts.parent = r
    for o in [
        x
        for x in bpy.data.objects
        if x.name.startswith("Targa / glass") or x.name.startswith("Targa / body")
    ]:
        bm = bmesh.new()
        bm.from_mesh(o.data)
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.00008)
        for f in bm.faces:
            f.smooth = True
        for edge in bm.edges:
            if len(edge.link_faces) == 2 and edge.calc_face_angle(0) > 0.68:
                edge.smooth = False
        bm.to_mesh(o.data)
        bm.free()
        o.data.update()
        if o.data.has_custom_normals:
            o.data.normals_split_custom_set([(0, 0, 0)] * len(o.data.loops))
    # Rear plate and front splitter on the convertible.
    red = bpy.data.objects["Drive.red"]
    plate(red, "RJ 08 VEL", (0, -2.262, 0.518), False, back, charcoal, blue, steel)
    b = Batch()
    for side in (-1, 1):
        for i in range(10):
            x = 0.20 + i * 0.045
            for k in range(2):
                b.box(
                    (x * side, 2.26 - 0.30 * x * x, 0.265 + 0.034 * k),
                    (0.035, 0.018, 0.007),
                    dark,
                )
    lip = b.finish("Intake / ventilation blades")
    lip.parent = red


def lamps():
    motion = read(LOG / "traffic-motion.json")
    cnt = 0
    for name, rows in motion["state"].items():
        if name.startswith("Queue"):
            continue
        r = bpy.data.objects[name]
        t = r.get("aftershock_reaction_s", -1)
        if t < 0:
            continue
        f = screen(t) * 24 + 1
        turn = None
        for obj in r.children_recursive:
            if obj.type != "MESH":
                continue
            for slot in obj.material_slots:
                m = slot.material
                if not m or m.get("vehicle_role") != "taillight":
                    continue
                if turn is None:
                    turn = m.copy()
                    turn.name = "Stop • " + name
                    nt, b = shader(turn)
                    nt.animation_data_clear()
                    e = b.inputs["Emission Strength"]
                    b.inputs["Emission Color"].default_value = (1, 0.002, 0.0005, 1)
                    for i, v in [
                        (1, 0.14),
                        (f - 0.8, 0.14),
                        (f + 0.4, 8),
                        (f + 7, 6.2),
                        (f + 23, 5.6),
                        (f + 44, 4.5),
                    ]:
                        e.default_value = v
                        e.keyframe_insert("default_value", frame=i)
                slot.link = "OBJECT"
                slot.material = turn
        if turn:
            cnt += 1
    return cnt


def apply(scene):
    trim()
    return {"brake_systems": lamps()}
