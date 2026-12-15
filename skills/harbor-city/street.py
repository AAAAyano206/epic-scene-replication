"""Harbor road, physical surfaces, street lamps, signal heads and street furniture."""

import random
from math import cos, pi, sin, sqrt
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / ".runtime/harbor-assets"
Z = (0, 0, 1)


def rgb(s):
    return tuple((int(s[i : i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)) + (1.0,)


def mat(label, color, rough=0.47, metal=0.0, emit=0.0):
    m = bpy.data.materials.new("Quay / " + label)
    m.use_nodes = True
    m.diffuse_color = rgb(color)
    bs = m.node_tree.nodes.get("Principled BSDF")
    for k, v in [
        ("Base Color", rgb(color)),
        ("Roughness", rough),
        ("Metallic", metal),
        ("Emission Color", rgb(color)),
        ("Emission Strength", float(emit)),
    ]:
        bs.inputs[k].default_value = v
    return m


def surface(name, sidewalk=False, paint=False):
    m = mat(name, "484747")
    nt = m.node_tree
    nodes = nt.nodes
    b = nodes.get("Principled BSDF")

    def node(kind, x, y):
        a = nodes.new("ShaderNode" + kind)
        a.location = (x, y)
        return a

    def plug(o, i):
        nt.links.new(o, i)

    coord = node("TexCoord", -1280, 0)
    scale = node("VectorMath", -1060, 270)
    scale.operation = "SCALE"
    scale.inputs["Scale"].default_value = 1 / 3.6 if sidewalk else 1 / 10.6
    plug(coord.outputs["Object"], scale.inputs[0])

    def tex(suffix, y):
        a = node("TexImage", -820, y)
        src = (
            ("pavement_02" if sidewalk else "aerial_asphalt_01")
            + "_"
            + suffix
            + "_2k.jpg"
        )
        a.image = bpy.data.images.load(str(DATA / src), check_existing=True)
        if suffix != "diff":
            a.image.colorspace_settings.name = "Non-Color"
        plug(scale.outputs[0], a.inputs["Vector"])
        return a.outputs[0]

    cloud = node("TexNoise", -820, -440)
    cloud.inputs["Scale"].default_value = 0.41
    cloud.inputs["Detail"].default_value = 5
    cloud.inputs["Roughness"].default_value = 0.71
    plug(coord.outputs["Object"], cloud.inputs[0])
    ramp = node("ValToRGB", -520, -420)
    e = ramp.color_ramp.elements
    e[0].position = 0.355
    e[0].color = (0.035, 0.035, 0.035, 1)
    e[1].position = 0.54
    e[1].color = (0.52, 0.52, 0.52, 1)
    plug(cloud.outputs[0], ramp.inputs[0])
    mix = node("MixRGB", -260, 450)
    mix.blend_type = "MULTIPLY"
    if paint:
        mix.inputs[1].default_value = rgb("E5DDC6" if name == "Chalk" else "EEAF40")
        mix.inputs[2].default_value = (0.32, 0.33, 0.34, 1)
        plug(cloud.outputs[0], mix.inputs[0])
    else:
        plug(tex("diff", 430), mix.inputs[1])
        mix.inputs[0].default_value = 1
        mix.inputs[2].default_value = (
            (0.71, 0.70, 0.68, 1) if sidewalk else (0.48, 0.50, 0.53, 1)
        )
    plug(mix.outputs[0], b.inputs["Base Color"])
    wet = node("MixRGB", -170, -190)
    wet.name = "Rain control"
    wet.label = "Wetness • one for rain"
    wet.inputs[0].default_value = 1
    wet.inputs[1].default_value = (0.67, 0.67, 0.67, 1)
    if not sidewalk and not paint:
        rough = node("MixRGB", -470, -100)
        rough.blend_type = "MULTIPLY"
        rough.inputs[0].default_value = 0.31
        plug(ramp.outputs[0], rough.inputs[1])
        plug(tex("rough", 50), rough.inputs[2])
        plug(rough.outputs[0], wet.inputs[2])
    else:
        plug(ramp.outputs[0], wet.inputs[2])
    plug(wet.outputs[0], b.inputs["Roughness"])
    b.inputs["IOR"].default_value = 1.48
    height = tex("disp", -820)
    bump = node("Bump", -170, -650)
    bump.inputs["Distance"].default_value = 0.018 if sidewalk else 0.007
    strength = node("Math", -430, -640)
    strength.operation = "MULTIPLY_ADD"
    strength.inputs[1].default_value = 0.72
    strength.inputs[2].default_value = 0.055
    plug(wet.outputs[0], strength.inputs[0])
    plug(strength.outputs[0], bump.inputs["Strength"])
    plug(height, bump.inputs["Height"])
    plug(bump.outputs["Normal"], b.inputs["Normal"])
    return m


class Batch:
    def __init__(self):
        self.v = []
        self.f = []
        self.mi = []
        self.mats = {}
        self.smooth = []

    def face(self, I, m, s=False):
        self.f.append(I)
        self.mi.append(self.mats.setdefault(m, len(self.mats)))
        self.smooth.append(s)

    def box(self, c, d, m, angle=0):
        i = len(self.v)
        x, y, z = c
        dx, dy, dz = [u / 2 for u in d]
        a, u = cos(angle), sin(angle)
        self.v.extend(
            (x + a * xx - u * yy, y + u * xx + a * yy, z + zz)
            for zz in (-dz, dz)
            for xx, yy in [(-dx, -dy), (dx, -dy), (dx, dy), (-dx, dy)]
        )
        for I in (
            (3, 2, 1, 0),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ):
            self.face(tuple(i + j for j in I), m)

    def tube(self, start, end, r, m, N=9, r2=None):
        a = Vector(start)
        b = Vector(end)
        direction = (b - a).normalized()
        x = direction.cross(
            Vector(Z if abs(direction.z) < 0.92 else (1, 0, 0))
        ).normalized()
        y = direction.cross(x)
        i = len(self.v)
        for p, rad in ((a, r), (b, r if r2 is None else r2)):
            self.v.extend(
                tuple(p + rad * (cos(j * 2 * pi / N) * x + sin(j * 2 * pi / N) * y))
                for j in range(N)
            )
        for j in range(N):
            k = (j + 1) % N
            self.face((i + j, i + k, i + N + k, i + N + j), m, True)
        self.face(tuple(range(i + N - 1, i - 1, -1)), m)
        self.face(tuple(range(i + N, i + 2 * N)), m)

    def orb(self, c, d, m, n=9, rings=6):
        i = len(self.v)
        for k in range(rings + 1):
            theta = pi * (k / rings - 0.5) * 0.999
            for j in range(n):
                a = 2 * pi * j / n
                self.v.append(
                    (
                        c[0] + d[0] * cos(a) * cos(theta),
                        c[1] + d[1] * sin(a) * cos(theta),
                        c[2] + d[2] * sin(theta),
                    )
                )
        for k in range(rings):
            for j in range(n):
                ix = i + k * n
                nx = (j + 1) % n
                self.face((ix + j, ix + nx, ix + n + nx, ix + n + j), m, True)

    def finish(self, name, bevel=0):
        mesh = bpy.data.meshes.new(name)
        mesh.from_pydata(self.v, [], self.f)
        for m in self.mats:
            mesh.materials.append(m)
        mesh.polygons.foreach_set("material_index", self.mi)
        mesh.polygons.foreach_set("use_smooth", self.smooth)
        mesh.update()
        ob = bpy.data.objects.new(name, mesh)
        bpy.context.collection.objects.link(ob)
        if bevel:
            mod = ob.modifiers.new("Edge glints", "BEVEL")
            mod.width = bevel
            mod.segments = 2
            mod.limit_method = "ANGLE"
        return ob


def letters(text, pos, size, m, rot=(0, 0, 0), scale=(1, 1, 1)):
    f = bpy.data.curves.new("Lettering", "FONT")
    f.align_x = "CENTER"
    f.align_y = "CENTER"
    f.body = text
    f.size = size
    f.extrude = 0.001
    f.resolution_u = 3
    f.materials.append(m)
    ob = bpy.data.objects.new("Quay • " + text, f)
    bpy.context.collection.objects.link(ob)
    ob.location = pos
    ob.rotation_euler = rot
    ob.scale = scale
    return ob


def point(name, loc, power, color, rad=1.0):
    l = bpy.data.lights.new(name, "POINT")
    l.energy = power
    l.color = color
    l.shadow_soft_size = rad
    o = bpy.data.objects.new(name, l)
    bpy.context.collection.objects.link(o)
    o.location = loc
    return o


def build(seed=137, variant="harbor"):
    rand = random.Random(seed)
    road = surface("Wet aggregate")
    pave = surface("Stone setts", True)
    white = surface("Chalk", paint=True)
    ochre = surface("Bus paint", paint=True)
    cast = mat("Pewter iron", "263439", 0.32, 0.76)
    black = mat("Rubber", "151E24", 0.54)
    brass = mat("Brass", "C39352", 0.29, 0.8)
    pearl = mat("Porcelain", "D8D5C8", 0.37)
    glow = mat("Lantern", "FFCD83", 0.24, 0, 2.2)
    rail = mat("Aluminium", "8F9693", 0.38, 0.63)
    stop = mat("Stop", "AE281F")
    blue = mat("Route", "113D50")
    green = mat("Signal green", "45F9C2", 0.36, 0, 4)
    mat("Signal red", "FD3B14", 0.36, 0, 3)
    curb = [
        mat("Flamed granite %d" % i, c, 0.71)
        for i, c in enumerate(["908980", "A09B91", "938D8A", "706D68"])
    ]
    ground = Batch()
    ground.box((0, 0, -0.12), (1450, 1450, 0.22), mat("City base", "484948", 0.78))
    ground.box((0, 0, -0.019), (22.1, 410, 0.038), road)
    for y in [-36, 52]:
        for side in [-1, 1]:
            ground.box((side * 48.05, y, -0.02), (74, 15, 0.04), road)
    for side in (-1, 1):
        for a, b in [(-170, -43.5), (-28.5, 44.5), (59.5, 184)]:
            ground.box((side * 13.49, (a + b) / 2, 0.059), (5.1, b - a, 0.18), pave)
    ground.finish("01 • Asphalt and cobble paving")
    edge = Batch()
    detail = Batch()
    paint = Batch()
    for side in (-1, 1):
        for a, b in [(-150, -43.5), (-28.5, 44.5), (59.5, 162)]:
            n = round((b - a) / 1.25)
            dy = (b - a) / n
            for j in range(n):
                cy = a + dy * (j + 0.5)
                edge.box(
                    (side * 10.84, cy, 0.073),
                    (0.25, dy - 0.012, 0.154),
                    rand.choice(curb),
                )
                if j % 8 == 1:
                    detail.box((side * 10.47, cy, 0.002), (0.34, 0.64, 0.004), black)
                    for k in range(10):
                        detail.box(
                            (side * 10.47, cy - 0.29 + 0.064 * k, 0.006),
                            (0.36, 0.018, 0.01),
                            rail,
                        )
            for xx in [10.39, 10.55]:
                paint.box(
                    (side * xx, (a + b) / 2, 0.0012), (0.067, b - a, 0.002), ochre
                )
            for xx in [0.106]:
                paint.box((side * xx, (a + b) / 2, 0.0012), (0.11, b - a, 0.002), white)
            for k in range(int((b - a - 3) / 6) + 1):
                paint.box(
                    (side * 3.6, a + 1.6 + k * 6, 0.0012), (0.122, 2.76, 0.002), white
                )
            for j in range(int((b - a) / 2)):
                paint.box(
                    (side * 7.22, a + 0.56 + j * 2, 0.0012),
                    (0.087, 1.06, 0.002),
                    ochre if side > 0 else white,
                )
        for cy in (-36, 52):
            for off in (-1, 1):
                y = cy + off * 8.85
                for j in range(13):
                    paint.box(
                        (side * (0.54 + 0.8 * j), y, 0.0012), (0.4, 2.28, 0.002), white
                    )
                for j in range(15):
                    paint.box(
                        (side * 12.9, cy - 0.4 * 14 + j * 0.8, 0.0012),
                        (2.5, 0.39, 0.002),
                        white,
                    )
            paint.box(
                (side * 3.6, cy - side * 10.82, 0.0012), (6.92, 0.31, 0.002), white
            )
    for y in [-58, 7, 31, 82]:
        detail.tube((0.84, y, 0.001), (0.84, y, 0.005), 0.367, cast, 32)
        detail.tube((0.84, y, 0.005), (0.84, y, 0.008), 0.321, black, 32)
        for k in range(-6, 7):
            w = sqrt(0.30**2 - (k * 0.044) ** 2) * 2
            detail.box((0.84, y + k * 0.044, 0.009), (w, 0.011, 0.006), cast)
    for y in [-13, 4, 68]:
        letters("BUS", (8.96, y, 0.003), 0.97, ochre, scale=(1.0, 2.8, 1.0))
    edge.finish("02 • Cut granite kerbs", 0.012)
    paint.finish("03 • Thermoplastic lane lines")
    detail.finish("04 • Drainage")
    lamps = Batch()
    posts = Batch()
    for side in (-1, 1):
        for y in (-117, -93, -69, -45.7, -25, -5, 15, 35, 61, 83, 105, 127, 149):
            x = side * 11.27

            def stem(z0, z1, r, r2, m=cast):
                lamps.tube((x, y, z0), (x, y, z1), r, m, 12, r2)

            for v in [
                (0, 0.3, 0.22, 0.21),
                (0.3, 0.36, 0.24, 0.22),
                (0.36, 1.12, 0.17, 0.139),
                (1.1, 1.32, 0.17, 0.102),
                (1.32, 5.42, 0.088, 0.064),
                (5.42, 5.67, 0.13, 0.045),
            ]:
                stem(*v)
            for z in [0.34, 1.08, 1.27, 4.75, 5.28]:
                stem(
                    z,
                    z + 0.047,
                    0.125 if z > 2 else 0.183,
                    0.13 if z > 2 else 0.18,
                    brass,
                )
            prev = Vector((x, y, 5.36))
            for n in range(1, 11):
                u = n / 10
                p = Vector(
                    (x - side * 1.68 * u, y, 5.36 + 0.36 * sin(u * pi) - 0.08 * u)
                )
                lamps.tube(prev, p, 0.039, cast, 8)
                prev = p
            lamps.tube((x, y, 4.84), (x - side * 0.91, y, 5.66), 0.025, cast, 7)
            xp = x - side * 1.68
            lamps.tube((xp, y, 5.3), (xp, y, 5.04), 0.074, cast, 12, 0.365)
            lamps.tube((xp, y, 5.04), (xp, y, 4.985), 0.378, brass, 16, 0.37)
            lamps.orb((xp, y, 4.99), (0.32, 0.32, 0.235), glow, 14)
            if -73 < y < 100:
                point("Wharf lantern", (xp, y, 4.69), 50, (1, 0.54, 0.23), 0.34)
            for j in [-1, 1]:
                v = y + 2.28 * j
                if any(abs(v - it) < 7.55 for it in (-36, 52)):
                    continue
                posts.tube((x, v, 0.13), (x, v, 1.024), 0.071, cast, 10, 0.061)
                posts.tube((x, v, 0.872), (x, v, 0.924), 0.069, pearl)
                posts.orb((x, v, 1.024), (0.071, 0.071, 0.062), cast)
        for y in (-45.6, -26.4, 42.4, 61.6):
            x = side * 10.98
            posts.tube((x, y, 0.1), (x, y, 3.92), 0.059, cast)
            posts.box((x, y, 3.45), (0.46, 0.25, 1.12), black)
            for idx in range(3):
                z = 3.80 - idx * 0.345
                posts.tube(
                    (x, y - side * 0.11, z),
                    (x, y - side * 0.141, z),
                    0.137,
                    green if idx == 2 else cast,
                    16,
                )
                posts.box(
                    (x, y - side * 0.207, z + 0.139), (0.305, 0.231, 0.035), black
                )
            posts.box((x, y, 2.12), (0.20, 0.22, 0.42), ochre)
    lamps.finish("05 • Cast iron streetlights")
    posts.finish("06 • Signals and bollards")
    shelter = Batch()
    glass = mat("Shelter glazing", "9EC7CC", 0.07, 0.0)
    bs = glass.node_tree.nodes.get("Principled BSDF")
    bs.inputs["Transmission Weight"].default_value = 0.86
    for y in (-2, 84):
        x = 12.23
        for j in [-1, 0, 1]:
            shelter.box((x + 0.71, y + j * 2.1, 1.47), (0.072, 0.088, 2.65), cast)
        for j in [-1, 1]:
            shelter.box((x - 0.72, y + j * 2.1, 1.47), (0.069, 0.088, 2.65), cast)
        shelter.box((x + 0.71, y, 1.47), (0.016, 4.16, 2.36), glass)
        shelter.box((x, y, 2.83), (1.84, 4.63, 0.146), blue)
        shelter.box((x - 0.92, y, 2.841), (0.014, 4.54, 0.038), glow)
        shelter.box((x + 0.22, y, 0.59), (0.52, 3.67, 0.099), brass)
        for off in (-1.45, 1.45):
            shelter.box((x + 0.22, y + off, 0.36), (0.2, 0.14, 0.46), cast)
        shelter.box((x, y - 2.09, 1.5), (1.31, 0.09, 2.28), blue)
        shelter.box((x, y - 2.151, 1.63), (1.19, 0.028, 1.73), pearl)
        letters("QUAY", (x, y - 2.179, 2.14), 0.265, blue, (pi / 2, 0, 0))
        letters("07", (x, y - 2.179, 1.55), 0.63, stop, (pi / 2, 0, 0))
        letters("CITY LINE", (x, y - 2.179, 1.04), 0.164, blue, (pi / 2, 0, 0))
    shelter.finish("07 • Transit shelters", 0.01)
    for s in (-1, 1):
        for y in (-45, 43):
            sign = Batch()
            x = s * 11.67
            sign.tube((x, y, 0.14), (x, y, 3.48), 0.048, cast)
            sign.box((x, y, 3.24), (1.76, 0.09, 0.42), pearl)
            sign.box((x, y, 3.24), (1.72, 0.106, 0.38), blue)
            letters(
                "WEST PIER" if variant == "harbor" else "MARKT",
                (x, y - 0.059, 3.24),
                0.218,
                pearl,
                (pi / 2, 0, 0),
            )
            sign.finish("Wayfinding")
