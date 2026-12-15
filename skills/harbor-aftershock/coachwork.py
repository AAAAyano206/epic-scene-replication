"""Model replacement, thin optical glass, layered clearcoat, road film and practical lights."""

from core import CACHE, sha
import bpy
from mathutils import Matrix
import numpy as np
from math import sin, pi
from sequence import TIMES, sample


def solid(name, c, rough=0.3, metal=0, coat=0, emit=0):
    m = bpy.data.materials.new("Pier • " + name)
    m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    b.inputs["Base Color"].default_value = (*c, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Coat Roughness"].default_value = 0.105
    if emit:
        b.inputs["Emission Color"].default_value = (*c, 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


def attach(t, socket, value):
    if isinstance(value, bpy.types.NodeSocket):
        t.links.new(value, socket)
    else:
        socket.default_value = value


def op(t, mode, a, b):
    q = t.nodes.new("ShaderNodeMath")
    q.operation = mode
    attach(t, q.inputs[0], a)
    attach(t, q.inputs[1], b)
    return q.outputs[0]


def noise(t, coords, scale, detail=2):
    q = t.nodes.new("ShaderNodeTexNoise")
    t.links.new(coords, q.inputs[0])
    q.inputs["Scale"].default_value = scale
    q.inputs["Detail"].default_value = detail
    q.inputs["Roughness"].default_value = 0.67
    return q.outputs[0]


def mix(t, a, b, f):
    q = t.nodes.new("ShaderNodeMixRGB")
    attach(t, q.inputs[0], f)
    attach(t, q.inputs[1], a)
    attach(t, q.inputs[2], b)
    return q.outputs[0]


def ramp(t, v, a, b):
    q = t.nodes.new("ShaderNodeMapRange")
    q.inputs["From Min"].default_value = a
    q.inputs["From Max"].default_value = b
    q.clamp = True
    t.links.new(v, q.inputs[0])
    return q.outputs[0]


def shader(m):
    t = m.node_tree
    return t, t.nodes.get("Principled BSDF")


def varnish(m, c, metal, root):
    t, b = shader(m)
    xyz = t.nodes.new("ShaderNodeTexCoord")
    xyz.object = root
    coords = xyz.outputs["Object"]
    sep = t.nodes.new("ShaderNodeSeparateXYZ")
    t.links.new(coords, sep.inputs[0])
    low = ramp(t, sep.outputs[2], 0.88, 0.09)
    dirt = noise(t, coords, 8, 4)
    fine = noise(t, coords, 130, 1.5)
    dust = op(t, "MULTIPLY", low, ramp(t, dirt, 0.29, 0.72))
    flake = op(t, "MULTIPLY", fine, dust)
    t.links.new(
        mix(t, (*c, 1), (0.073, 0.068, 0.060, 1), op(t, "MULTIPLY", flake, 0.68)),
        b.inputs["Base Color"],
    )
    t.links.new(
        op(t, "ADD", 0.18, op(t, "MULTIPLY", dust, 0.32)), b.inputs["Roughness"]
    )
    b.inputs["Metallic"].default_value = metal
    b.inputs["Coat Weight"].default_value = 0.95
    t.links.new(
        op(t, "ADD", 0.071, op(t, "MULTIPLY", 0.33, flake)), b.inputs["Coat Roughness"]
    )
    b.inputs["Coat IOR"].default_value = 1.51
    bump = t.nodes.new("ShaderNodeBump")
    t.links.new(fine, bump.inputs["Height"])
    bump.inputs["Distance"].default_value = 0.00016
    bump.inputs["Strength"].default_value = 0.22
    t.links.new(bump.outputs[0], b.inputs["Coat Normal"])


def glazing(m, tone=(0.55, 0.66, 0.69), rough=0.064):
    t, b = shader(m)
    trans = t.nodes.new("ShaderNodeBsdfTransparent")
    trans.inputs[0].default_value = (*tone, 1)
    refl = t.nodes.new("ShaderNodeBsdfAnisotropic")
    refl.inputs["Color"].default_value = (0.88, 0.95, 0.985, 1)
    refl.inputs["Roughness"].default_value = rough
    f = t.nodes.new("ShaderNodeFresnel")
    f.inputs["IOR"].default_value = 1.57
    fac = op(t, "ADD", 0.033, op(t, "MULTIPLY", 0.62, f.outputs[0]))
    if rough > 0.09:
        fac = op(t, "MINIMUM", op(t, "MULTIPLY", fac, 0.39), 0.14)
        refl.inputs["Color"].default_value = (0.42, 0.53, 0.61, 1)
    mix = t.nodes.new("ShaderNodeMixShader")
    t.links.new(fac, mix.inputs[0])
    t.links.new(trans.outputs[0], mix.inputs[1])
    t.links.new(refl.outputs[0], mix.inputs[2])
    t.links.new(mix.outputs[0], t.nodes.get("Material Output").inputs["Surface"])


def rubber(m):
    t, b = shader(m)
    b.inputs["Base Color"].default_value = (0.012, 0.013, 0.014, 1)
    b.inputs["Coat Weight"].default_value = 0.14
    b.inputs["Coat Roughness"].default_value = 0.29
    b.inputs["Roughness"].default_value = 0.49
    if not b.inputs["Normal"].is_linked:
        q = t.nodes.new("ShaderNodeBump")
        q.inputs["Strength"].default_value = 0.37
        q.inputs["Distance"].default_value = 0.002
        t.links.new(
            noise(t, t.nodes.new("ShaderNodeTexCoord").outputs["Generated"], 68),
            q.inputs["Height"],
        )
        t.links.new(q.outputs[0], b.inputs["Normal"])


def lamp(m, root, role):
    t, b = shader(m)
    b.inputs["Base Color"].default_value = (
        (0.23, 0.004, 0.002, 1) if role == "tail" else (0.5, 0.52, 0.59, 1)
    )
    b.inputs["Roughness"].default_value = 0.14
    b.inputs["Coat Weight"].default_value = 0.9
    b.inputs["Metallic"].default_value = 0.48
    red = role == "tail"
    color = (1, 0.006, 0.001, 1) if red else (0.75, 0.87, 1, 1)
    c = t.nodes.new("ShaderNodeTexCoord")
    c.object = root
    s = t.nodes.new("ShaderNodeSeparateXYZ")
    t.links.new(c.outputs["Object"], s.inputs[0])
    bands = op(t, "SINE", op(t, "MULTIPLY", s.outputs[2], 190), 0)
    mask = op(t, "ADD", 0.052, op(t, "MULTIPLY", 0.94, ramp(t, bands, 0.28, 0.58)))
    t.links.new(mix(t, (0, 0, 0, 1), color, mask), b.inputs["Emission Color"])
    broken = 185 if "amber" in root.name else 136
    bs = b.inputs["Emission Strength"]
    for i, k in [
        (1, 1.45 if red else 7),
        (83, 1.45 if red else 7),
        (94, 6 if red else 7),
        (broken, 6 if red else 7),
        (broken + 6, 0.16 if red else 0.035),
        (broken + 10, 0.35 if red else 0.02),
    ]:
        bs.default_value = k
        bs.keyframe_insert("default_value", frame=i)


def new_lead():
    root = bpy.data.objects["Drive.red"]
    orig = bpy.data.objects["Drive.red.asset"]
    bpy.data.batch_remove(ids={orig, *orig.children_recursive})
    assert (
        sha(CACHE / "hero.glb")
        == "cafe3f48da6797aa9bde75ca768bc5b57db366575fd233e90df186ae988a876e"
    )
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(CACHE / "hero-import.glb"))
    objects = set(bpy.data.objects) - before
    bpy.context.view_layer.update()
    mesh = [ob for ob in objects if ob.type == "MESH"]
    world = {ob: ob.matrix_world.copy() for ob in objects}
    colors = dict(
        body=solid("Oxblood", (0.37, 0.006, 0.009), 0.20, 0.3, 1),
        gloss=solid("Rear glazing", (0.035, 0.058, 0.070)),
        brake=solid("Caliper", (0.42, 0.018, 0.004), 0.27, 0.43),
        tire=solid("Natural rubber", (0.027, 0.027, 0.026), 0.7),
        chrome=solid("Polished alloy", (0.57, 0.59, 0.58), 0.13, 0.97),
        light=solid("Optical lens", (0.95, 0.98, 1), 0.075, 0.15, 0.85, 16),
        led=solid("Daylight running lamps", (0.82, 0.92, 1), 0.09, 0.1, 1, 5.5),
        rear=solid("Rear stop ring", (0.58, 0.004, 0.001), 0.145, 0.24, 0.9, 3.1),
        wheel=solid("Brushed aluminium", (0.31, 0.33, 0.34), 0.29, 0.95),
        rim=solid("Rim face", (0.61, 0.62, 0.66), 0.22, 0.95),
        metal=solid("Mesh grille", (0.053, 0.061, 0.063), 0.35, 0.8),
        carbon=solid("Composite", (0.012, 0.013, 0.013), 0.30, 0.36, 0.6),
        interior=solid("Graphite", (0.021, 0.022, 0.025), 0.51, 0.09),
        leather=solid("Saddle hide", (0.052, 0.023, 0.017), 0.51),
        grille=solid("Intake", (0.004, 0.005, 0.006), 0.48, 0.4),
        yellow=solid("Inlay", (0.83, 0.38, 0.015), 0.21, 0.46, 0.82),
    )
    varnish(colors["body"], (0.39, 0.0045, 0.008), 0.35, root)
    glazing(colors["gloss"], (0.78, 0.83, 0.84), 0.102)
    rubber(colors["tire"])
    stops = shader(colors["rear"])[1].inputs["Emission Strength"]
    for i, v in [(0, 2), (79, 2), (89, 11), (107, 11), (115, 2)]:
        stops.default_value = v
        stops.keyframe_insert("default_value", frame=i + 1)
    axes = {}
    for ob in objects:
        if ob.name.startswith("wheel_") and ob.type == "EMPTY":
            a = bpy.data.objects.new("Axle • " + ob.name, None)
            bpy.context.collection.objects.link(a)
            a.parent = root
            a.location = world[ob].translation
            a.location.z = 0.358
            a["vehicle_wheel"] = True
            a["wheel_radius"] = 0.358
            axes[ob] = a
    assert len(axes) == 4
    assignment = {
        "lights_red": "rear",
        "lights": "light",
        "leds": "led",
        "glass": "gloss",
        "brakes": "rear",
        "grills": "grille",
        "nuts": "chrome",
        "centre": "yellow",
        "yellow_trim": "yellow",
        "plastic_gray": "carbon",
        "trim": "leather",
        "rim": "rim",
    }
    tris = 0
    for o in mesh:
        k = o.name.split(".")[0]
        if k.startswith("rim_"):
            k = "rim"
        group = assignment.get(k, k)
        if "carbon" in k:
            group = "carbon"
        o.data.materials.clear()
        o.data.materials.append(colors.get(group, colors["interior"]))
        parent = o.parent
        if parent in axes:
            q = world[parent].translation
            o.parent = axes[parent]
            o.matrix_parent_inverse = Matrix.Identity(4)
            o.matrix_basis = Matrix.Translation(-q) @ world[o]
        else:
            o.parent = root
            o.matrix_parent_inverse = Matrix.Identity(4)
            o.matrix_basis = world[o]
        o.pass_index = 1
        tris += len(o.data.loop_triangles)
        o.name = "Targa / " + o.name
    bpy.data.batch_remove(ids={o for o in objects if o.type == "EMPTY"})
    path = np.array([sample("red", t) for t in TIMES])
    spin = 0
    for f, p in enumerate(path):
        if f:
            spin -= np.linalg.norm(path[f, :2] - path[f - 1, :2]) / 0.358
        for a in axes.values():
            a.rotation_euler.x = spin
            a.rotation_euler.z = (
                (0.043 * sin(2 * pi * (f - 64) / 42))
                if 64 <= f <= 106 and a.location.y > 0
                else 0
            )
            a.keyframe_insert("rotation_euler", frame=f + 1)
    for a in axes.values():
        for fc in a.animation_data.action.fcurves:
            for pt in fc.keyframe_points:
                pt.interpolation = "LINEAR"
    return dict(
        triangles=tris,
        parts=len(mesh),
        wheels=len(axes),
        source_sha=sha(CACHE / "hero.glb"),
        decoded_sha=sha(CACHE / "hero-import.glb"),
    )


def finish():
    for n, c, m in [
        ("black", (0.014, 0.019, 0.024), 0.45),
        ("silver", (0.31, 0.344, 0.365), 0.72),
        ("amber", (0.72, 0.29, 0.012), 0.32),
        ("bus", (0.012, 0.166, 0.18), 0.14),
    ]:
        root = bpy.data.objects["Drive." + n]
        done = {}
        for o in root.children_recursive:
            if o.type != "MESH":
                continue
            for slot in o.material_slots:
                mat = slot.material
                if not mat or not mat.use_nodes:
                    continue
                role = mat.get("vehicle_role", "")
                if role not in [
                    "paint",
                    "paint_dark",
                    "glass",
                    "taillight",
                    "headlight",
                    "rubber",
                ]:
                    continue
                if mat.name.startswith("mirror") or mat.name.startswith("lens"):
                    continue
                if mat not in done:
                    new = mat.copy()
                    new.name = "Lacquer / " + n + " / " + mat.name
                    done[mat] = new
                    if role.startswith("paint"):
                        varnish(new, c, m, root)
                    if role == "glass":
                        glazing(
                            new,
                            (0.635, 0.735, 0.765) if n != "bus" else (0.59, 0.68, 0.70),
                        )
                    if role == "rubber":
                        rubber(new)
                    if role in ("taillight", "headlight") and n != "bus":
                        lamp(new, root, "tail" if role == "taillight" else "head")
                slot.link = "OBJECT"
                slot.material = done[mat]
    return new_lead()
