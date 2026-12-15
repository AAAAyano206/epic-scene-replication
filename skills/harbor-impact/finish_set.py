"""Secondary surfaces revealed by rollover, road mist and small contact lights."""

import bpy
import street
from sequence import SIM, screen


def underside(root):
    b = street.Batch()
    m = street.mat("Casing", "494849", 0.37, 0.62)
    tube = street.mat("Exhaust", "908775", 0.27, 0.76)
    alloy = street.mat("Annealed", "ACA594", 0.32, 0.62)
    dark = street.mat("Undertray", "232626", 0.53, 0.28)
    rib = street.mat("Seam seal", "101318", 0.69, 0.09)
    zinc = street.mat("Fasteners", "938D86", 0.26, 0.73)
    for side in [-1, 1]:
        x = side * 0.595
        b.box((x, 0, 0.215), (0.13, 2.57, 0.094), m)
        b.box((x, -0.08, 0.181), (0.087, 2.19, 0.024), dark)
        for y in [-0.94, -0.72, 0.65, 0.91]:
            b.tube((x, y, 0.15), (x, y, 0.235), 0.018, zinc, 6)
        for j in range(4):
            b.tube(
                (side * (0.225 + 0.034 * j), -0.86, 0.181),
                (side * (0.225 + 0.034 * j), 0.76, 0.18),
                0.011,
                rib,
                8,
            )
        for y in [-1.435, 1.46]:
            x = side * 0.657
            for p in (-1, 1):
                b.tube(
                    (side * 0.29, y + p * 0.28, 0.165), (x, y, 0.293), 0.045, dark, 10
                )
                b.tube(
                    (side * 0.27, y + p * 0.27, 0.151),
                    (side * 0.36, y + p * 0.26, 0.159),
                    0.066,
                    m,
                    10,
                )
            b.tube((0, y, 0.236), (side * 0.735, y, 0.324), 0.054, m, 14)
            for j in range(5):
                b.tube(
                    (side * (0.51 + j * 0.025), y, 0.309),
                    (side * (0.527 + j * 0.025), y, 0.309),
                    0.083,
                    rib,
                    12,
                )
        b.box((side * 0.35, -0.57, 0.197), (0.41, 0.72, 0.114), dark)
        b.box((side * 0.35, -0.57, 0.139), (0.32, 0.61, 0.023), m)
        for j in range(2):
            b.box((side * 0.35, -0.36 - j * 0.4, 0.117), (0.383, 0.039, 0.021), zinc)
        for j in range(10):
            b.box((side * 0.381, -0.019 + j * 0.093, 0.169), (0.38, 0.038, 0.024), m)
    for y in [-1.65, -1.18, 0.98, 1.68]:
        b.box((0, y, 0.203), (1.11, 0.086, 0.082), dark)
        for x in [-0.38, -0.21, 0.21, 0.38]:
            b.tube((x, y, 0.15), (x, y, 0.195), 0.022, zinc, 6)
    b.box((0, 1.51, 0.192), (0.75, 0.713, 0.132), m)
    for j in range(9):
        b.box((0, 1.24 + j * 0.066, 0.121), (0.61, 0.021, 0.024), alloy)
    b.orb((0, -1.45, 0.23), (0.23, 0.19, 0.12), m, 18, 10)
    b.tube((0, -1.24, 0.16), (0, 1.32, 0.16), 0.052, dark, 16)
    for i in range(15):
        b.box((-0.112, -0.94 + i * 0.128, 0.172), (0.196, 0.117, 0.031), alloy)
    path = [
        (0.21, 1.73, 0.17),
        (0.15, 1.01, 0.13),
        (-0.13, 0.56, 0.118),
        (-0.13, -0.54, 0.11),
        (-0.22, -1.27, 0.122),
        (-0.25, -1.69, 0.15),
        (0.17, -1.902, 0.15),
    ]
    for a, c in zip(path, path[1:]):
        b.tube(a, c, 0.035, tube, 16)
    b.tube((-0.123, 0.43, 0.128), (-0.123, -0.12, 0.123), 0.086, alloy, 16)
    b.tube((-0.46, -1.899, 0.178), (0.45, -1.899, 0.178), 0.12, tube, 18)
    for x in (-0.401, 0.401):
        b.tube((x, -1.88, 0.185), (x, -2.27, 0.205), 0.047, alloy, 16)
        b.tube((x, -2.15, 0.201), (x, -2.275, 0.205), 0.039, rib, 16)
    under = b.finish("Black / subframes, heat shields, transaxle and exhaust", 0.007)
    under.parent = root
    return under


def keylights(roots):
    for name in ("black", "silver", "red", "amber"):
        root = roots[name]
        light = bpy.data.lights.new(name + " / reflected skylight", "AREA")
        light.energy = 120 if name == "black" else 55
        light.color = (0.65, 0.79, 1.0)
        light.shape = "RECTANGLE"
        light.size = 5.9
        light.size_y = 1.4
        obj = bpy.data.objects.new(light.name, light)
        bpy.context.collection.objects.link(obj)
        obj.location = (-3.4, 0.1, 4.2)
        obj.rotation_euler = (0, -0.62, 0)
        obj.parent = root
        if name != "red":
            f = 137 if name != "amber" else 185
            light.keyframe_insert("energy", frame=f)
            light.energy = 0
            light.keyframe_insert("energy", frame=f + 5)
    for index in [0, 2, 5, 7, 10]:
        e = SIM["events"][index]
        o = street.point(
            "Floor • contact glow",
            tuple(e["point"][:2]) + (0.18,),
            0,
            (1, 0.26, 0.034),
            0.38,
        )
        for delta, value in [
            (-1, 0),
            (0, 5),
            (2, 58 if index >= 5 else 23),
            (5, 24),
            (10, 0),
        ]:
            o.data.energy = value
            o.data.keyframe_insert("energy", frame=screen(e["at"]) * 24 + 1 + delta)


def spray(roots):
    from incident import _volume_material

    fog = _volume_material("Suspended / atomised road water", (0.53, 0.59, 0.65, 1))
    for node in fog.node_tree.nodes:
        if node.type == "MATH":
            node.inputs[1].default_value = 1.15
        if node.type == "VALTORGB":
            node.color_ramp.elements[0].position = 0.34
            node.color_ramp.elements[1].position = 0.63
        if node.type == "TEX_NOISE":
            node.inputs["Scale"].default_value = 6.2
    for name in ("red", "amber", "black"):
        for side in (-1, 1):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1)
            o = bpy.context.object
            o.name = "Spray / " + name
            o.parent = roots[name]
            o.data.materials.append(fog)
            o.location = (side * 0.81, -2.83, 0.207)
            o.rotation_euler = (0.093, 0, side * 0.1)
            o.scale = (0.32, 1.35, 0.262)
            if name != "red":
                o.keyframe_insert("scale", frame=137 if name == "black" else 185)
                o.scale = (0.0001,) * 3
                o.keyframe_insert("scale", frame=143 if name == "black" else 193)


def dress(roots):
    underside(roots["black"])
    keylights(roots)
    spray(roots)
    # Kill headlamps after the front fascia collapses.
    for name in ("silver", "black"):
        for attr in ["headlight", "taillight"]:
            m = bpy.data.materials.get("Drive." + name + "." + attr)
            if not m:
                continue
            soc = m.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
            for i, v in [
                (1, 1.28),
                (92, 1.28),
                (100, 5.6),
                (136, 5.6),
                (144, 1.6),
                (153, 0.23),
                (189, 0.17),
            ]:
                soc.default_value = (
                    v if attr == "taillight" else (4.75 if i <= 136 else 0.02)
                )
                soc.keyframe_insert("default_value", frame=i)


def cabin(roots):
    coat = street.mat("Driver / wool", "252B32", 0.74, 0.015)
    skin = street.mat("Driver / face", "916243", 0.6, 0)
    hair = street.mat("Driver / hair", "201D1B", 0.55, 0)
    for car, x, y, z in [
        ("black", -0.4, 0.32, 1.369),
        ("silver", -0.37, 0.33, 1.125),
        ("bus", -0.67, 4.47, 1.86),
        ("red", -0.365, 0.0, 0.98),
        ("amber", -0.365, 0.0, 0.98),
    ]:
        mesh = street.Batch()
        mesh.orb((x, y - 0.055, z - 0.36), (0.208, 0.17, 0.285), coat, 14, 9)
        mesh.tube((x, y - 0.02, z - 0.21), (x, y + 0.022, z - 0.045), 0.068, skin)
        mesh.orb((x, y + 0.026, z), (0.092, 0.118, 0.129), skin, 18, 12)
        mesh.orb((x, y, z + 0.047), (0.102, 0.123, 0.105), hair, 18, 12)
        mesh.orb((x, y + 0.135, z - 0.009), (0.019, 0.033, 0.032), skin)
        for s in (-1, 1):
            elbow = (x + s * 0.218, y + 0.112, z - 0.425)
            mesh.tube((x + s * 0.138, y, z - 0.245), elbow, 0.062, coat, 10)
            mesh.tube(
                elbow, (x + s * 0.134, y + 0.376, z - 0.291), 0.055, coat, 10, 0.044
            )
            mesh.orb((x + s * 0.134, y + 0.404, z - 0.289), (0.046, 0.06, 0.05), skin)
        body = mesh.finish("Driver • " + car)
        body.parent = roots[car]
