"""Scanned masonry, reflective asphalt, atmospheric perspective and street action."""

from core import CACHE, sha
from coachwork import op, ramp, mix, noise, shader
from sequence import TIMES
import bpy, math, random
from math import cos, pi


def tex(t, coords, key, scale, ground):
    q = t.nodes.new("ShaderNodeVectorMath")
    q.operation = "SCALE"
    t.links.new(coords, q.inputs[0])
    q.inputs["Scale"].default_value = 1 / scale
    ports = []
    for role in ["diff", "disp"]:
        im = bpy.data.images.load(
            str(CACHE / (key + "_" + role + ".jpg")), check_existing=True
        )
        if role == "disp":
            im.colorspace_settings.name = "Non-Color"
        n = t.nodes.new("ShaderNodeTexImage")
        n.image = im
        n.projection = "FLAT" if ground else "BOX"
        n.projection_blend = 0.1
        t.links.new(q.outputs[0], n.inputs[0])
        ports.append(n.outputs["Color"])
    return ports


def masonry():
    summary = {}
    for m in bpy.data.materials:
        if not m.use_nodes:
            continue
        name = m.name.split("/")[-1].strip()
        prefix = "Aftershock / district / "
        wall = bool(m.name.startswith(("HC.harbor.137.wall-", "geo-harbor-facade-")))
        ground = m.name.startswith(prefix) and name in ["repair", "puddle", "tar"]
        if wall or ground:
            t, b = shader(m)
            for n in list(t.nodes):
                if n.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"):
                    t.nodes.remove(n)
            pos = t.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
            if ground:
                source = "asphalt_02"
                ratio = 3.5
                factor = (0.36, 0.391, 0.427, 1)
            elif name.endswith(("brick", "-0", "-2")):
                source = "factory_brick"
                ratio = 1.8
                factor = (0.58, 0.505, 0.455, 1)
            elif name.endswith(("smoke", "-1")):
                source = "dark_brick_wall"
                ratio = 1.65
                factor = (0.55, 0.593, 0.63, 1)
            else:
                source = "large_sandstone_blocks"
                ratio = 3.6
                factor = (
                    (0.55, 0.458, 0.40, 1)
                    if name.endswith("honey")
                    else (0.4, 0.39, 0.37, 1)
                )
            col, z = tex(t, pos, source, ratio, ground)
            mult = t.nodes.new("ShaderNodeMixRGB")
            mult.blend_type = "MULTIPLY"
            mult.inputs[0].default_value = 1
            mult.inputs[2].default_value = factor
            t.links.new(col, mult.inputs[1])
            t.links.new(mult.outputs[0], b.inputs["Base Color"])
            p = t.nodes.new("ShaderNodeBump")
            p.inputs["Distance"].default_value = 0.003 if ground else 0.013
            p.inputs["Strength"].default_value = 0.33 if ground else 0.52
            t.links.new(z, p.inputs["Height"])
            t.links.new(p.outputs[0], b.inputs["Normal"])
            if ground:
                s = noise(t, pos, 1.85, 5)
                alpha = ramp(t, s, 0.39, 0.66)
                t.links.new(
                    op(t, "MULTIPLY", alpha, 0.54 if name != "tar" else 0.29),
                    b.inputs["Alpha"],
                )
                b.inputs["Roughness"].default_value = (
                    0.145 if name == "puddle" else 0.39
                )
            else:
                b.inputs["Roughness"].default_value = 0.61
            summary[m.name] = [source, ratio]
        if m.name == "HC.harbor.137.window-warm":
            t, b = shader(m)
            rampnode = t.nodes.get("Aftershock interior color")
            rampnode.color_ramp.elements[0].color = (0.075, 0.032, 0.015, 1)
            rampnode.color_ramp.elements[1].color = (1, 0.454, 0.169, 1)
            b.inputs["Emission Strength"].default_value = 0.59
        if m.name.startswith(prefix):
            t, b = shader(m)
            if name in ("shelf", "terracotta", "deep-green", "paper", "recess"):
                b.inputs["Emission Color"].default_value = (0.34, 0.154, 0.078, 1)
                b.inputs["Emission Strength"].default_value = (
                    0.11 if name == "recess" else 0.29
                )
            if name == "practical":
                b.inputs["Emission Strength"].default_value = 8
            if name == "shop-glass":
                b.inputs["Alpha"].default_value = 0.32
        if m.name.startswith("geo-harbor-roof"):
            t, b = shader(m)
            b.inputs["Roughness"].default_value = 0.62
    return summary


def air(s):
    # The city map provides lighting and window reflections. Behind the set show sky only.
    nt = s.world.node_tree
    n = nt.nodes
    sky = n.new("ShaderNodeTexEnvironment")
    sky.image = next(
        im for im in bpy.data.images if im.name.startswith("kloppenheim_06")
    )
    nt.links.new(n["Sky rotation"].outputs[0], sky.inputs[0])
    skycol = mix(
        nt,
        n["Sky globe"].outputs[0],
        sky.outputs[0],
        n.new("ShaderNodeLightPath").outputs["Is Camera Ray"],
    )
    nt.links.new(skycol, n["Background"].inputs[0])
    n["Background"].inputs["Strength"].default_value = 0.605
    sun = bpy.data.lights["Low sun"]
    sun.energy = 1.04
    # Use camera depth in opaque wall materials. A rendered Mist pass produces
    # stochastic coverage noise on the glass, particle plumes and tree cards.
    for m in bpy.data.materials:
        if not m.use_nodes or not m.name.startswith(
            ("geo-harbor-", "HC.harbor.137.wall-")
        ):
            continue
        t, bs = shader(m)
        output = t.nodes.get("Material Output")
        if output is None or not output.inputs[0].is_linked:
            continue
        source = output.inputs[0].links[0].from_socket
        fade = op(
            t,
            "MULTIPLY",
            ramp(
                t, t.nodes.new("ShaderNodeCameraData").outputs["View Distance"], 18, 173
            ),
            0.43,
        )
        haze = t.nodes.new("ShaderNodeEmission")
        haze.inputs[0].default_value = (0.274, 0.313, 0.35, 1)
        blend = t.nodes.new("ShaderNodeMixShader")
        t.links.new(fade, blend.inputs[0])
        t.links.new(source, blend.inputs[1])
        t.links.new(haze.outputs[0], blend.inputs[2])
        t.links.new(blend.outputs[0], output.inputs[0])
    # Leave the same light level for foreground reflections.
    s.view_settings.exposure = 0.40


def motion(scene):
    # Separate the gait phase from the graded time ramp. Actors near the collision
    # flinch, pivot toward the sound and back away from the edge of the pavement.
    rng = random.Random(4628)
    updated = []
    for o in [obj for obj in scene.objects if obj.name.startswith("Walker ")]:
        if not o.animation_data:
            continue
        ch = [o, *o.children_recursive]
        start, end = [o.animation_data.action.frame_range[i] for i in range(2)]
        if end < 2:
            continue
        basez = o.rotation_euler.z
        sgn = 1 if o.location.x > 0 else -1
        nearby = abs(o.location.y - 25) < 21
        wait = 0.41 + rng.uniform(0.18, 0.73) + abs(o.location.y - 22) / 339
        side = rng.choice([-1, 1])
        curves = [
            (obj, fc, fc.data_path, fc.array_index)
            for obj in ch
            if obj.animation_data and obj.animation_data.action
            for fc in obj.animation_data.action.fcurves
        ]
        values = []
        for actor, fc, prop, index in curves:
            values.append(
                (
                    actor,
                    prop,
                    index,
                    [
                        fc.evaluate(
                            1
                            + min(
                                (min(t, wait) if nearby else t) + 4.35, (end - 1) / 24
                            )
                            * 24
                        )
                        for t in TIMES
                    ],
                )
            )
        for actor in ch:
            if actor.animation_data:
                actor.animation_data_clear()
        for j in [*range(0, 384, 4), 383]:
            t = TIMES[j]
            phase = min(1, max(0, (t - wait) * 2.4)) if nearby else 0
            duck = math.sin(phase * pi)
            retreat = min(1, max(0, (t - wait - 0.32) / 1.05)) if nearby else 0
            for actor, prop, index, vals in values:
                v = vals[j]
                if prop == "location" and index == 0:
                    v += sgn * retreat * 0.46
                if prop == "location" and index == 1:
                    v += side * retreat * 0.27
                if prop == "rotation_euler" and index == 0:
                    if actor.name.startswith("Sleeve"):
                        v += phase * 0.84 + duck * 0.42
                    if actor.name.startswith("Trouser"):
                        v += 0.25 * duck
                    if actor.name.startswith("Stride"):
                        v += 0.28 * duck
                getattr(actor, prop)[index] = v
                actor.keyframe_insert(prop, index=index, frame=j + 1)
            if nearby:
                o.rotation_euler.z = (
                    basez + phase * sgn * (1 if cos(basez) > 0 else -1) * 1.15
                )
                o.keyframe_insert("rotation_euler", index=2, frame=j + 1)
                for body in o.children:
                    if body.name.startswith("Walking coat"):
                        body.rotation_euler.x = -(phase * 0.065 + duck * 0.095)
                        body.keyframe_insert("rotation_euler", index=0, frame=j + 1)
        if nearby:
            updated.append(o.name)
    scene.frame_set(1)
    return updated


def apply(scene):
    walls = masonry()
    air(scene)
    return dict(
        surfaces=walls,
        photos={p.name: sha(p) for p in CACHE.glob("*_*.jpg")},
        reactions=motion(scene),
    )
