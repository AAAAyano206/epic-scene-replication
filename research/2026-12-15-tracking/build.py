"""Create the self-contained tracking test in Blender 4.5.3, metres, +X forward."""

import math
import os
import random
import sys
from math import atan2, cos, pi, sin
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Vector

P = Path(__file__).resolve().parent
sys.path.insert(0, str(P))
from dynamics import Sim

D = Path(os.environ.get("TRACK_ASSETS", P))
OUT = Path(os.environ.get("TRACK_OUT", P))
OUT.mkdir(exist_ok=True, parents=True)
random.seed(318)
sim = Sim(wheelbase=2.65, radius=0.358)
N = 480
bpy.ops.wm.read_factory_settings(use_empty=True)
s = bpy.context.scene
s.render.engine = "CYCLES"
s.frame_start = 1
s.frame_end = N
s.render.fps = 120
s.render.fps_base = 1
s.render.resolution_x = 1920
s.render.resolution_y = 960
s.render.resolution_percentage = 100
s.render.use_motion_blur = True
s.render.motion_blur_shutter = 0.69
s.view_settings.view_transform = "AgX"
s.view_settings.look = "AgX - Medium High Contrast"
s.view_settings.exposure = 0.32
s.cycles.max_bounces = 5
s.cycles.diffuse_bounces = 2
s.cycles.glossy_bounces = 3
s.cycles.transmission_bounces = 4
s.cycles.sample_clamp_indirect = 5
s.cycles.samples = 32
s.cycles.use_denoising = True
s.render.image_settings.file_format = "PNG"
s.render.image_settings.color_mode = "RGB"
s.render.image_settings.compression = 12
s.render.use_persistent_data = True


def obj(name, data=None, loc=(0, 0, 0), parent=None):
    o = bpy.data.objects.new(name, data)
    s.collection.objects.link(o)
    o.parent = parent
    o.location = loc
    return o


def geo(name, v, f, m, par=None, loc=(0, 0, 0), smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(v, [], f)
    me.update()
    me.materials.append(m)
    o = obj(name, me, loc, par)
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), dtype=bool))
    return o


def box(name, pos, dims, m, par=None, bev=0, rotz=0):
    a, b, c = [i * 0.5 for i in dims]
    v = [(x, y, z) for z in [-c, c] for x, y in [(-a, -b), (a, -b), (a, b), (-a, b)]]
    o = geo(
        name,
        v,
        [
            (3, 2, 1, 0),
            (4, 5, 6, 7),
            (0, 1, 5, 4),
            (1, 2, 6, 5),
            (2, 3, 7, 6),
            (3, 0, 4, 7),
        ],
        m,
        par,
        pos,
    )
    o.rotation_euler.z = rotz
    if bev:
        be = o.modifiers.new("Machined edge", "BEVEL")
        be.width = bev
        be.segments = 3
        be.harden_normals = True
        o.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return o


def val(nt, node, k, x):
    if isinstance(x, bpy.types.NodeSocket):
        nt.links.new(x, node.inputs[k])
    else:
        node.inputs[k].default_value = x


def nd(nt, kind, attrs=None, inputs=None):
    n = nt.nodes.new(kind)
    for k, v in (attrs or {}).items():
        setattr(n, k, v)
    for k, v in (inputs or {}).items():
        val(nt, n, k, v)
    return n


def shader(m):
    return m.node_tree.nodes.get("Principled BSDF")


def mat(name, color, metal=0, rough=0.3, coat=0, em=0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = shader(m)
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Metallic"].default_value = metal
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.085
    if em:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = em
    return m


def mathn(nt, op, a, b):
    return nd(nt, "ShaderNodeMath", {"operation": op}, {0: a, 1: b}).outputs[0]


def vect(nt, op, a, b):
    return nd(nt, "ShaderNodeVectorMath", {"operation": op}, {0: a, 1: b}).outputs[0]


def tex(nt, p, scale, rough=0.64, detail=3):
    return nd(
        nt,
        "ShaderNodeTexNoise",
        inputs={"Vector": p, "Scale": scale, "Roughness": rough, "Detail": detail},
    ).outputs[0]


def uv0(nt):
    return nd(nt, "ShaderNodeTexCoord").outputs["Object"]


def bump(m, h, strength, distance):
    nt = m.node_tree
    val(
        nt,
        shader(m),
        "Normal",
        nd(
            nt,
            "ShaderNodeBump",
            inputs={"Height": h, "Strength": strength, "Distance": distance},
        ).outputs[0],
    )


def ramp(nt, u, lo, hi, mn=0.2, mx=0.8):
    n = nd(nt, "ShaderNodeValToRGB", inputs={0: u})
    for e, c, x in zip(n.color_ramp.elements, [lo, hi], [mn, mx]):
        e.color = (*c, 1)
        e.position = x
    return n.outputs[0]


def img(nt, name, coord, noncolor=False):
    im = bpy.data.images.load(str(D / name), check_existing=True)
    if noncolor:
        im.colorspace_settings.name = "Non-Color"
    return nd(nt, "ShaderNodeTexImage", {"image": im}, {"Vector": coord}).outputs[0]


def circ(n, r, y):
    return [(r * cos(2 * pi * i / n), y, r * sin(2 * pi * i / n)) for i in range(n)]


def lathe(name, profile, m, pa, n=144, loc=(0, 0, 0)):
    v = []
    f = []
    for j, (r, y) in enumerate(profile):
        v.extend(circ(n, r, y))
        if j:
            for i in range(n):
                a = (j - 1) * n + i
                b = (j - 1) * n + (i + 1) % n
                f.append((a, a + n, b + n, b))
    return geo(name, v, f, m, pa, loc, True)


def disk(name, r, y, d, m, pa, loc=(0, 0, 0), n=96):
    return lathe(
        name,
        [
            (0.0001, y - d / 2),
            (r - 0.0006, y - d / 2),
            (r, y - d / 2 + 0.0004),
            (r, y + d / 2 - 0.0004),
            (r - 0.0006, y + d / 2),
            (0.0001, y + d / 2),
        ],
        m,
        pa,
        n,
        loc,
    )


def txt(name, letters, size, at, m, parent, theta=0, depth=0.0002):
    data = bpy.data.curves.new(name, "FONT")
    data.body = letters
    data.size = size
    data.align_x = "CENTER"
    data.align_y = "CENTER"
    data.extrude = depth
    data.bevel_depth = 0.00006
    data.resolution_u = 3
    data.materials.append(m)
    o = obj(name, data, at, parent)
    o.rotation_euler = (
        Matrix.Rotation(-theta, 4, "Y") @ Matrix.Rotation(pi / 2, 4, "X")
    ).to_euler()
    return o


paint = mat("Rosso • ceramic clear lacquer", (0.46, 0.010, 0.0065), 0.43, 0.245, 0.97)
nt = paint.node_tree
b = shader(paint)
b.inputs["Coat Roughness"].default_value = 0.101
u = uv0(nt)
metallic = tex(nt, u, 850, 0.5, 2)
val(
    nt,
    b,
    "Base Color",
    ramp(nt, metallic, (0.21, 0.0022, 0.0035), (0.47, 0.008, 0.005)),
)
val(
    nt,
    b,
    "Coat Normal",
    nd(
        nt,
        "ShaderNodeBump",
        inputs={"Height": tex(nt, u, 98), "Strength": 0.12, "Distance": 0.00012},
    ).outputs[0],
)
rim = mat("Two tone • forged aluminum", (0.24, 0.255, 0.27), 0.92, 0.29, 0.22)
silver = mat("Diamond turned faces", (0.54, 0.575, 0.595), 0.93, 0.22, 0.22)
chrome = mat("Valve • chrome", (0.56, 0.6, 0.62), 0.96, 0.14)
rotor = mat("Carbon ceramic rotor", (0.082, 0.080, 0.074), 0.75, 0.44)
iron = mat("Forged graphite", (0.069, 0.075, 0.084), 0.82, 0.32)
ink = mat("Deep cavities", (0.003, 0.004, 0.005), 0.08, 0.57)
trim = mat("Dark trim", (0.013, 0.014, 0.017), 0.35, 0.305)
plastic = mat("Grille • black satin", (0.012, 0.013, 0.014), 0.05, 0.48)
glass = mat("Smoked laminated glazing", (0.013, 0.022, 0.026), 0.28, 0.101, 0.62)
amber = mat("Saffron • monobloc caliper", (0.92, 0.26, 0.004), 0.38, 0.38, 0.37)
cap = mat("Ceramic crest", (0.65, 0.255, 0.009), 0.36, 0.26, 0.52)
leather = mat("Ebony leather", (0.015, 0.010, 0.009), 0, 0.57)
rub = mat("Tyre • vulcanised rubber", (0.016, 0.016, 0.017), 0, 0.55)
nt = rub.node_tree
u = uv0(nt)
val(
    nt,
    shader(rub),
    "Base Color",
    ramp(nt, tex(nt, u, 28), (0.0055, 0.006, 0.0068), (0.029, 0.028, 0.028)),
)
bump(rub, tex(nt, u, 970, 0.6, 2), 0.28, 0.00024)
rub2 = mat("Sidewall • raised type", (0.076, 0.074, 0.072), 0, 0.46)
lamp = mat("Running lights", (0.34, 0.12, 0.016), 0.6, 0.23, 0, 0.007)
tail = mat("Rear lamps", (0.34, 0.002, 0.001), 0.3, 0.18, 0.82)
led = mat("Reflector housing", (0.4, 0.45, 0.49), 0.95, 0.1, 0.5)
nt = rotor.node_tree
bump(rotor, tex(nt, uv0(nt), 410), 0.16, 0.00015)
# Street surface has the identical continuous longitudinal profile as the half-car.
ground = mat("Asphalt • aggregate", (0.08, 0.08, 0.08), 0.03, 0.57)
nt = ground.node_tree
u = uv0(nt)
uv = vect(nt, "MULTIPLY", u, (0.31, 0.31, 0.31))
alb = img(nt, "asphalt_02_diff.jpg", uv)
disp = img(nt, "asphalt_02_disp.jpg", uv, True)
coarse = tex(nt, u, 1.6, 0.63, 5)
fine = tex(nt, u, 370, 0.62, 2)
diff = vect(
    nt, "MULTIPLY", alb, ramp(nt, coarse, (0.29, 0.32, 0.35), (0.76, 0.77, 0.8))
)
val(nt, shader(ground), "Base Color", diff)
val(
    nt,
    shader(ground),
    "Roughness",
    ramp(nt, coarse, (0.16,) * 3, (0.75,) * 3, 0.34, 0.62),
)
bump(ground, mathn(nt, "ADD", disp, mathn(nt, "MULTIPLY", fine, 0.45)), 0.78, 0.004)


def ribbon(name, aa, bb, yy, w, m, h=0, dx=0.02):
    v = []
    f = []
    for i, x in enumerate(np.linspace(aa, bb, max(2, math.ceil((bb - aa) / dx) + 1))):
        z = sim.road(x) + h
        v.extend([(x, yy - w * 0.5, z), (x, yy + w * 0.5, z)])
        if i:
            f.append((2 * i - 2, 2 * i, 2 * i + 1, 2 * i - 1))
    return geo(name, v, f, m, smooth=True)


road = ribbon("Street • measured contact surface", -40, 80, 0, 19, ground)
white = mat("Porous lane paint", (0.45, 0.43, 0.37), 0, 0.61)
nt = white.node_tree
u = uv0(nt)
v = tex(nt, u, 105)
val(
    nt,
    shader(white),
    "Base Color",
    ramp(nt, v, (0.053, 0.06, 0.065), (0.58, 0.57, 0.5), 0.33, 0.53),
)
bump(white, v, 0.5, 0.0012)
for i in range(-4, 11):
    ribbon("Lane • white dash", i * 4.5, i * 4.5 + 1.38, -1.734, 0.103, white, 0.0006)
    ribbon("Lane • opposing", i * 4.5, i * 4.5 + 1.8, 2.3, 0.096, white, 0.0006)


def link_ground(tire):
    group = bpy.data.node_groups.new(tire.name + " • tyre contact", "GeometryNodeTree")
    group.interface.new_socket(
        name="Geometry", in_out="INPUT", socket_type="NodeSocketGeometry"
    )
    group.interface.new_socket(
        name="Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry"
    )
    gp = nd(group, "NodeGroupInput")
    end = nd(group, "NodeGroupOutput")
    rot = nd(group, "GeometryNodeTransform", inputs={"Geometry": gp.outputs[0]})
    gnd = nd(
        group,
        "GeometryNodeObjectInfo",
        {"transform_space": "RELATIVE"},
        {"Object": road},
    )
    pt = nd(group, "GeometryNodeInputPosition").outputs[0]
    pos = vect(group, "ADD", pt, (0, 0, 1))
    hit = nd(
        group,
        "GeometryNodeRaycast",
        inputs={
            "Target Geometry": gnd.outputs["Geometry"],
            "Source Position": pos,
            "Ray Direction": (0, 0, -1),
            "Ray Length": 3.0,
        },
    )
    delta = mathn(group, "SUBTRACT", 1.00018, hit.outputs["Hit Distance"])
    lift = mathn(group, "MAXIMUM", delta, 0.0)
    y = nd(group, "ShaderNodeSeparateXYZ", inputs={0: pt}).outputs["Y"]
    bulb = mathn(group, "MAXIMUM", 0.0, mathn(group, "ADD", delta, 0.043))
    thick = mathn(group, "MULTIPLY", mathn(group, "MULTIPLY", y, bulb), 0.85)
    offset = nd(group, "ShaderNodeCombineXYZ", inputs={1: thick, 2: lift})
    final = nd(
        group,
        "GeometryNodeSetPosition",
        inputs={"Geometry": rot.outputs[0], "Offset": offset.outputs[0]},
    )
    val(group, end, "Geometry", final.outputs[0])
    tire.modifiers.new("Follow road • loaded tyre", "NODES").node_group = group
    return rot.inputs["Rotation"]


# Use the imported coachwork and castings, replacing smooth tyres and brake assemblies.
body = obj("Suspended body")
hubs = {}
spins = {}
tires = {}
rots = {}
for axle, a in [("F", 1.325), ("R", -1.325)]:
    for side, cy in [("R", -0.827), ("L", 0.827)]:
        tag = axle + side
        anchor = hubs[tag] = obj("Hub." + tag, None, (a, cy, 0.344))
        spins[tag] = obj("Spin." + tag, None, (0, 0, 0), anchor)
        half = 0.124 if axle == "F" else 0.136
        contour = [
            (0.261, -half + 0.014),
            (0.277, -half + 0.001),
            (0.282, -half - 0.003),
            (0.287, -half - 0.004),
            (0.289, -half - 0.0025),
            (0.293, -half - 0.004),
            (0.31, -half - 0.008),
            (0.323, -half - 0.0075),
            (0.33, -half - 0.005),
            (0.332, -half - 0.004),
            (0.333, -half - 0.0048),
            (0.337, -half - 0.0035),
            (0.343, -half),
            (0.351, -half + 0.008),
            (0.355, -half + 0.017),
            (0.357, -half + 0.025),
        ]
        prof = contour[:]
        for g in [-0.071, -0.024, 0.024, 0.071]:
            prof.extend(
                [
                    (0.358, g - 0.0065),
                    (0.3575, g - 0.005),
                    (0.352, g - 0.0038),
                    (0.351, g + 0.0035),
                    (0.3576, g + 0.005),
                    (0.358, g + 0.0065),
                ]
            )
        prof.extend([(r, -y) for r, y in reversed(contour)])
        prof.append(contour[0])
        t = tires[tag] = lathe(
            "Casing." + tag, prof, rub, anchor, 384 if tag == "FR" else 176
        )
        # Shoulder sipes cut into the tread and run into the four drainage channels.
        for vi in t.data.vertices:
            x, y, z = vi.co
            r = math.hypot(x, z)
            if r < 0.344:
                continue
            ang = atan2(x, z)
            q = ((ang + abs(y) * 0.83) * 68 / (2 * pi)) % 1
            if abs(y) > 0.079 and q < 0.235:
                vi.co *= 1 - 0.006 * (1 - abs(q - 0.115) / 0.12)
        t.data.update()
        rots[tag] = link_ground(t)
        if side == "R":
            spin = spins[tag]
            # Curved, flush cast-in legends. Slightly different gloss from the tyre.
            for center, msg, sz, spaces in [
                (-0.42, "A  R  D  E  N", 0.023, 0.034),
                (2.60, "SPORT   •   R", 0.019, 0.042),
                (1.14, "245 / 35   ZR 20   95 Y", 0.0095, 0.022),
                (-2.11, "RADIAL    TUBELESS", 0.009, 0.022),
            ]:
                for i, ch in enumerate(msg):
                    if ch == " ":
                        continue
                    phi = center + (i - (len(msg) - 1) / 2) * spaces
                    txt(
                        "Emboss." + tag,
                        ch,
                        sz,
                        (0.311 * sin(phi), -half - 0.0089, 0.311 * cos(phi)),
                        rub2,
                        spin,
                        -phi,
                        0.00031,
                    )
            for r in [0.297, 0.3255, 0.327]:
                y = -half - (0.006 if r < 0.3 else 0.0071)
                lathe(
                    "Mould ring",
                    [
                        (r - 0.0004, y + 0.0003),
                        (r, y - 0.0007),
                        (r + 0.0004, y + 0.0003),
                    ],
                    rub,
                    spin,
                    224,
                )
            # Wheel marker is a physical nickel valve and amber inspection dot.
            phi = 0.23
            vx, vz = 0.255 * sin(phi), 0.255 * cos(phi)
            disk(
                "Valve seat." + tag,
                0.0072,
                -half - 0.002,
                0.014,
                ink,
                spin,
                (vx, 0, vz),
                24,
            )
            disk(
                "Nickel valve." + tag,
                0.0047,
                -half - 0.012,
                0.009,
                chrome,
                spin,
                (vx, 0, vz),
                20,
            )
            disk(
                "Check." + tag,
                0.0044,
                -half - 0.0084,
                0.0016,
                amber,
                spin,
                (0.311 * sin(phi), 0, 0.311 * cos(phi)),
                36,
            )
            for j in range(5):
                p0 = j * 2 * pi / 5
                disk(
                    "Titanium hex",
                    0.0086,
                    -0.105,
                    0.010,
                    iron,
                    spin,
                    (0.071 * sin(p0), 0, 0.071 * cos(p0)),
                    6,
                )
            disk("Rotor." + tag, 0.211, -0.038, 0.021, rotor, spin)
            lathe(
                "Rotor edge",
                [(0.207, -0.049), (0.211, -0.049), (0.212, -0.046), (0.212, -0.027)],
                iron,
                spin,
            )
            disk("Hat", 0.11, -0.058, 0.025, iron, spin)
            for i in range(24):
                for j, r in enumerate([0.136, 0.158, 0.178, 0.198]):
                    if i % 2 == 0 and j % 2:
                        continue
                    a = 2 * pi * i / 24 + j * 0.039
                    disk(
                        "Cross drilling",
                        0.004,
                        -0.0492,
                        0.0013,
                        ink,
                        spin,
                        (r * sin(a), 0, r * cos(a)),
                        10,
                    )
            for j in range(13):
                r = 0.12 + j * 0.0065
                lathe(
                    "Concentric tooling marks",
                    [(r, -0.0488), (r + 0.00021, -0.0488)],
                    iron,
                    spin,
                )
            # Fixed opposed-piston caliper around the rear edge of the rotor.
            cal = obj("Caliper." + tag, None, (-0.18, -0.0545, 0.016), anchor)
            cal.rotation_euler.y = 0.085
            cal.scale = (0.88, 0.83, 0.87)
            box(
                "Outer body",
                (-0.005, -0.017, 0),
                (0.086, 0.033, 0.186),
                amber,
                cal,
                0.011,
            )
            box("Bridge", (-0.045, 0.018, 0), (0.014, 0.085, 0.132), amber, cal, 0.005)
            box("Inner body", (0.002, 0.053, 0), (0.085, 0.021, 0.17), iron, cal, 0.007)
            for j in [-1, 1]:
                ob = box(
                    "Cast shoulder",
                    (0.012, -0.016, 0.082 * j),
                    (0.068, 0.031, 0.086),
                    amber,
                    cal,
                    0.012,
                )
                ob.rotation_euler.y = 0.47 * j
                disk(
                    "Piston cap",
                    0.028,
                    -0.031,
                    0.013,
                    amber,
                    cal,
                    (0.001, 0, 0.048 * j),
                    40,
                )
                disk(
                    "Fastener",
                    0.005,
                    -0.036,
                    0.008,
                    iron,
                    cal,
                    (-0.026, 0, 0.077 * j),
                    12,
                )
            box("Face", (-0.002, -0.03, 0), (0.065, 0.019, 0.15), amber, cal, 0.009)
            txt("Brake script", "R A C I N G", 0.018, (0, -0.040, 0), ink, cal, pi / 2)
            disk("Crest." + tag, 0.032, -half + 0.006, 0.014, cap, spin)
            disk("Crest ring." + tag, 0.0362, -half + 0.010, 0.01, iron, spin)
            txt("Monogram", "A", 0.047, (0, -half - 0.002, 0), ink, spin)
        else:
            disk("Rotor." + tag, 0.211, 0.038, 0.021, rotor, spins[tag])
before = set(s.objects)
bpy.ops.import_scene.gltf(filepath=str(D / "car.glb"))
added = list(set(s.objects) - before)
added.sort(key=lambda ob: ob.name)
bb = Matrix.Rotation(-pi / 2, 4, "Z")
xform = {o: o.matrix_world.copy() for o in added}
parts = {
    "body": paint,
    "lights_red": tail,
    "plastic_gray": plastic,
    "metal": iron,
    "lights": led,
    "leds": lamp,
    "leather": leather,
    "glass": glass,
    "grills": ink,
    "chrome": chrome,
    "brakes": tail,
    "wipers": trim,
    "yellow_trim": iron,
    "interior_light": plastic,
    "interior_dark": trim,
    "trim": leather,
}
for o in added:
    if o.type != "MESH":
        continue
    name = o.name.split(".")[0]
    par = body
    mat0 = parts.get(name, trim)
    m = Matrix.Translation((0.170, 0, -0.358)) @ bb @ xform[o]
    if name in ["tire", "brake", "centre"]:
        bpy.data.objects.remove(o, do_unlink=True)
        continue
    if name in ["wheel", "nuts"] or name.startswith("rim_"):
        tag = o.parent.name.split("_")[-1].upper()
        par = spins[tag]
        origin = xform[o.parent].translation
        m = bb @ Matrix.Translation(-origin) @ xform[o]
        mat0 = silver if name.startswith("rim_") else (iron if name == "nuts" else rim)
    me = o.data.copy()
    o.parent = par
    o.matrix_parent_inverse = Matrix.Identity(4)
    o.matrix_basis = Matrix.Identity(4)
    o.data = me
    me.transform(m)
    if m.to_3x3().determinant() < 0:
        me.flip_normals()
    me.materials.clear()
    me.materials.append(mat0)
    me.update()
for o in added:
    try:
        if o.type != "MESH":
            bpy.data.objects.remove(o, do_unlink=True)
    except ReferenceError:
        pass
# Fit a two-piece enamel chevron on the neutral side shield by ray projection.
shield = s.objects["yellow_trim"]
s.view_layers[0].update()
for piece in [
    [(-0.022, -0.011), (-0.003, 0.019), (0.005, 0.019), (-0.013, -0.011)],
    [(0.000, 0.008), (0.007, 0.017), (0.022, -0.011), (0.012, -0.011)],
]:
    coords = []
    for dx, dz in piece:
        hit, pt, no, idx = shield.ray_cast(
            Vector((0.973 + dx, -1.4, 0.387 + dz)), Vector((0, 1, 0))
        )
        if hit:
            coords.append((pt.x, pt.y - 0.0019, pt.z))
    if len(coords) == 4:
        geo("Chevrons", coords, [(0, 1, 2, 3)], cap, body)
# Flocked fender liners close the view through the wheel well; aluminium upper links stay in shadow.
for tag, a in hubs.items():
    if tag[1] == "L":
        continue
    xc = 1.325 if tag[0] == "F" else -1.325
    disk("Backing plate", 0.233, 0.037, 0.009, trim, a)
    box("Upright", (0, 0.100, 0), (0.096, 0.081, 0.326), iron, a, 0.016)
    disk("Wheelhouse lining", 0.33, -0.62, 0.012, ink, body, (xc, 0, 0.044))
    v = []
    ff = []
    for j, th in enumerate(np.linspace(-0.40, pi + 0.40, 96)):
        for y in [-0.617, -0.879]:
            v.append((xc + 0.399 * cos(th), y, 0.399 * sin(th)))
        if j:
            ff.append((2 * j - 2, 2 * j, 2 * j + 1, 2 * j - 1))
    geo("Arch lining", v, ff, ink, body, smooth=True)
# Fixed-world street and the objects reflected in the car's clear coat.
wall = mat("Old masonry", (0.2, 0.135, 0.088), 0, 0.68)
nt = wall.node_tree
u = uv0(nt)
uv = nd(nt, "ShaderNodeSeparateXYZ", inputs={0: u})
muv = nd(
    nt, "ShaderNodeCombineXYZ", inputs={0: uv.outputs[0], 1: uv.outputs[2]}
).outputs[0]
al = img(nt, "dark_brick_wall_diff.jpg", vect(nt, "MULTIPLY", muv, (0.37, 0.37, 0.37)))
val(nt, shader(wall), "Base Color", al)
bump(wall, al, 0.15, 0.008)
stone = mat("Weathered limestone", (0.3, 0.26, 0.204), 0, 0.77)
nt = stone.node_tree
u = uv0(nt)
nv = tex(nt, u, 4.0)
bump(stone, nv, 0.42, 0.003)
val(
    nt,
    shader(stone),
    "Base Color",
    ramp(nt, nv, (0.084, 0.074, 0.062), (0.43, 0.39, 0.32)),
)
frame = mat("Industrial glazing frames", (0.018, 0.025, 0.029), 0.6, 0.49)
window = mat("Panes of glass", (0.026, 0.041, 0.053), 0.57, 0.12, 0.51)
lit = mat("Amber storefront", (0.98, 0.48, 0.17), 0.05, 0.38, 0.1, 1.25)
for side in [-1, 1]:
    y = side * (8.4 if side == 1 else 6.6)
    for k in range(-3, 10):
        x = 4.95 * k
        if k in ((-2, 0, 1, 2, 4, 5, 6, 8, 9) if side < 0 else (3, 7)):
            continue
        box("Warehouse", (x, y + side * 2, 5.5), (4.956, 4, 11), stone)
        box("Facade", (x, y + side * 0.015, 5.5), (4.954, 0.045, 11), wall)
        box("Dado", (x, y - side * 0.08, 0.44), (4.95, 0.19, 0.88), stone)
        for z in [0.85, 4.35, 8.2]:
            box("Cornice", (x, y - side * 0.13, z), (4.95, 0.295, 0.14), stone)
        box(
            "Pilaster", (x + 2.23, y - side * 0.19, 4), (0.4, 0.47, 8), stone, bev=0.024
        )
        for z in [2.47, 6.28]:
            for a in [-1.12, 0.91]:
                x0 = x + a
                box("Reveal", (x0, y - side * 0.04, z), (1.73, 0.16, 2.96), frame)
                box(
                    "Window",
                    (x0, y - side * 0.13, z),
                    (1.57, 0.05, 2.74),
                    window if random.random() > 0.135 else lit,
                )
                for q in [-0.4, 0, 0.4]:
                    box(
                        "Mullion",
                        (x0 + q, y - side * 0.17, z),
                        (0.025, 0.06, 2.75),
                        frame,
                    )
                for q in [-0.68, 0, 0.68]:
                    box(
                        "Transom",
                        (x0, y - side * 0.17, z + q),
                        (1.6, 0.055, 0.026),
                        frame,
                    )
                box("Sill", (x0, y - side * 0.17, z - 1.48), (1.94, 0.44, 0.15), stone)
    for i in range(-7, 26):
        box("Kerb", (i * 2.1, side * 4.06, 0.035), (2.085, 0.2, 0.19), stone, bev=0.013)
    box("Paving", (17, side * 5.71, 0.04), (66, 3.13, 0.15), stone)
    for j in range(-3, 8):
        x = 6 * j + 0.45
        box("Cast-iron post", (x, side * 4.49, 2.9), (0.10, 0.10, 5.8), frame, bev=0.03)
        box("Lamp", (x, side * 4.49, 5.64), (0.18, 0.25, 0.43), lit, bev=0.032)
# Low rubbing strip and varied roadside detail, for natural change in specular reflection.
rail = mat("Zinc aged steel", (0.17, 0.18, 0.192), 0.64, 0.32)
coal = mat("Slotted drainage metal", (0.034, 0.033, 0.032), 0.69, 0.48)
edge = mat("Paint remnants", (0.13, 0.12, 0.098), 0.13, 0.74)
for j in range(8):
    x = j * 4.95
    if j in (1, 2, 6):
        for i in range(15):
            box(
                "Fence spear",
                (x - 2.1 + i * 0.33, -4.6, 1.2),
                (0.039, 0.04, 2.4),
                frame,
            )
        for z in [0.32, 2.05]:
            box("Fence bar", (x, -4.6, z), (4.96, 0.05, 0.04), frame)
    for i in range(3):
        z = 0.42 + 0.7 * i
        box("Scaffold", (x + 1.2, 5.65, z), (0.052, 0.052, 0.68), rail)
    box("Gully", (x + 0.08, 3.73, 0.0004), (0.67, 0.35, 0.004), coal)
    for h in range(12):
        box("Slot", (x - 0.21 + h * 0.054, 3.73, 0.0028), (0.023, 0.26, 0.0025), ink)
for j in (10.6, 21.7):
    for k in (-0.57, 0.56):
        ribbon(
            "Feathered repair",
            j + k - 0.025,
            j + k + 0.027,
            0,
            6.4,
            coal,
            0.000095,
            0.01,
        )
# Moving bands of shade are cast by individual elevated beams on the sun side.
for j, x in enumerate([15.8, 18.3, 31.8, 33, 34.2]):
    box("Truss", (x, -2, 4.1), (0.55 if j < 2 else 0.29, 9, 0.27), rail)
# A fine layer of road grit at the rocker and behind the wheel arch.
nt = paint.node_tree
g = nd(nt, "ShaderNodeSeparateXYZ", inputs={0: uv0(nt)})
h = mathn(nt, "SUBTRACT", 0.11, g.outputs["Z"])
fall = mathn(
    nt, "MINIMUM", mathn(nt, "MAXIMUM", mathn(nt, "MULTIPLY", h, 2.8), 0.0), 1.0
)
sp = tex(nt, uv0(nt), 229, 0.71, 3)
v = mathn(nt, "GREATER_THAN", sp, 0.632)
fr = mathn(nt, "MULTIPLY", fall, v)
old = shader(paint).inputs["Base Color"].links[0].from_socket
dust = nd(nt, "ShaderNodeMixRGB", inputs={0: fr, 1: old, 2: (0.11, 0.071, 0.041, 1)})
val(nt, shader(paint), "Base Color", dust.outputs[0])
val(
    nt,
    shader(paint),
    "Coat Roughness",
    mathn(nt, "ADD", 0.096, mathn(nt, "MULTIPLY", 0.48, fr)),
)
world = s.world = bpy.data.worlds.new("Street • available daylight")
world.use_nodes = True
nt = world.node_tree
texco = nd(nt, "ShaderNodeTexCoord")
v = nd(
    nt,
    "ShaderNodeMapping",
    inputs={"Vector": texco.outputs["Generated"], "Rotation": (0.0, 0.0, 0.58)},
)
env = nd(
    nt,
    "ShaderNodeTexEnvironment",
    {"image": bpy.data.images.load(str(D / "london.hdr"))},
    {"Vector": v.outputs[0]},
)
bg = nt.nodes.get("Background")
val(nt, bg, "Color", env.outputs[0])
bg.inputs[1].default_value = 1.36


def illum(name, typ, position, target, power, rgb, size):
    a = bpy.data.lights.new(name, typ)
    a.energy = power
    a.color = rgb
    o = obj(name, a, position)
    o.rotation_euler = (
        (Vector(target) - Vector(position)).to_track_quat("-Z", "Y").to_euler()
    )
    if typ == "SUN":
        a.angle = size
    if typ == "AREA":
        a.shape = "RECTANGLE"
        a.size = size[0]
        a.size_y = size[1]
    return o


illum("Long afternoon", "SUN", (12, -3.8, 4.15), (0, 0, 0), 4.25, (1, 0.75, 0.48), 0.06)
for j in range(5):
    illum(
        "Skylight",
        "AREA",
        (j * 8 - 1, -4.7, 3.8),
        (j * 8, 0, 0.4),
        265,
        (0.75, 0.85, 1.0),
        (4.5, 2.2),
    )
cam = obj("Low tracking camera", bpy.data.cameras.new("Anamorphic framing"))
s.camera = cam
cam.data.lens = 46
cam.data.sensor_width = 36
cam.data.clip_start = 0.02
focus = obj("Focus")
cam.data.dof.use_dof = True
cam.data.dof.focus_object = focus
cam.data.dof.aperture_fstop = 2.85
cam.data.dof.aperture_blades = 9


def key(o, field, f):
    o.keyframe_insert(data_path=field, frame=f)


def animate():
    for i in range(-1, N + 2):
        t = i / 120
        f = i + 1
        u = min(4, max(0, t))
        st = sim.at(u)
        x = st["x"] + (t - u) * st["speed"]
        q = t / 4
        body.location = (x, 0, 0.344 + st["heave"])
        body.rotation_euler = (0, -st["pitch"], 0)
        key(body, "location", f)
        key(body, "rotation_euler", f)
        for tag, a in hubs.items():
            ax = "front" if tag[0] == "F" else "rear"
            a.location = (
                x + (1.325 if ax == "front" else -1.325),
                a.location.y,
                st[ax + "_z"],
            )
            key(a, "location", f)
            theta = (
                st[ax + "_angle"]
                + (t - u) * st["speed"] / 0.358
                + (0.63 if ax == "front" else 0.14)
            )
            spins[tag].rotation_euler.y = theta
            key(spins[tag], "rotation_euler", f)
            rot = rots[tag]
            rot.default_value = (0, theta, 0)
            key(rot, "default_value", f)
        # Longitudinal drift across the hub, isolated vertical rig with subtle chassis vibration.
        sweep = 0.88 - 1.75 * q + 0.135 * sin(2 * pi * q)
        distance = 2.185 + 0.069 * sin(pi * q) + 0.18 * q
        z = (
            0.178
            + 0.062 * q
            + 0.004 * sin(8.7 * t)
            + 0.0012 * sin(30 * t)
            + 0.00055 * sin(47 * t)
        )
        cam.location = (x + 1.325 + sweep, -0.96 - distance, z)
        here = (
            x + 1.325 + 0.092 * cos(pi * q) + 0.052,
            -0.961,
            0.332 + 0.009 * sin(pi * q) + 0.0009 * sin(13 * t),
        )
        cam.rotation_euler = (
            (Vector(here) - cam.location).to_track_quat("-Z", "Y").to_euler()
        )
        focus.location = (x + 1.325, -0.942, st["front_z"])
        key(cam, "location", f)
        key(cam, "rotation_euler", f)
        key(focus, "location", f)
    for ac in bpy.data.actions:
        for fc in ac.fcurves:
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"


animate()
s.frame_set(1)
bpy.context.view_layer.update()
for o in s.objects:
    if o.parent == spins["FR"] and (o.name in ["wheel.003", "rim_fr", "nuts.003"]):
        print(
            "CASTING",
            o.name,
            [
                tuple(round(float(r), 4) for r in q)
                for q in [o.bound_box[0], o.bound_box[6]]
            ],
            flush=True,
        )
s.render.filepath = "//frames/"
bpy.ops.file.pack_all()
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "tracking.blend"), compress=True)
print("BUILT", len(s.objects), len(bpy.data.actions), flush=True)
