"""Bake fitted, detached panels, simulated fragments and impact dust."""

from reel import SOLVER, SECONDARY, LOG, OUT, TIMES, COUNT, frame, sha, read
from lenses import linear
from street import Batch
from coachwork import solid
from mathutils import Matrix, Quaternion
import numpy as np
import random, math, bpy


def released(s, p, begin):
    s.frame_set(begin + 1)
    root = s.objects["Drive." + p["car"]]
    obj = next(
        o
        for o in root.children_recursive
        if o.type == "MESH" and o.name.startswith(root.name + "." + p["part"])
    )
    graph = bpy.context.evaluated_depsgraph_get()
    ev = obj.evaluated_get(graph)
    mesh = bpy.data.meshes.new_from_object(ev, depsgraph=graph)
    mat = (
        Matrix.Translation(p["centre"]).inverted()
        @ root.matrix_world.inverted()
        @ ev.matrix_world
    )
    mesh.transform(mat)
    new = bpy.data.objects.new("Released / " + obj.name, mesh)
    s.collection.objects.link(new)
    for a, b in zip(new.material_slots, obj.material_slots):
        a.material = b.material
    if "bonnet" in p["part"]:
        mod = new.modifiers.new("Stamped double wall", "SOLIDIFY")
        mod.thickness = 0.016
        mod.material_offset = 1
        mesh.materials.append(
            solid("Inside of bonnet", (0.053, 0.052, 0.051), 0.52, 0.21)
        )
    for ob, after in [(obj, True), (new, False)]:
        ob.hide_render = not after
        ob.keyframe_insert("hide_render", frame=begin)
        ob.hide_render = after
        ob.keyframe_insert("hide_render", frame=begin + 1)
    return new


def shards(s):
    data = read(LOG / (SECONDARY + ".json"))
    assert data["source"] == sha(SOLVER)
    poses = np.load(OUT / (SECONDARY + ".npz"))["poses"]
    rng = random.Random(6508)
    colors = [
        solid("Broken bezel", (0.013, 0.015, 0.016), 0.41, 0.24),
        solid("Torn steel", (0.44, 0.46, 0.49), 0.26, 0.86),
        solid("Reflector", (0.5, 0.013, 0.003), 0.19, 0.06, 0.9),
        solid("Tinted glass", (0.16, 0.25, 0.27), 0.071, 0.74, 0.74),
    ]
    for ix, p in enumerate(data["parts"]):
        begin = int(np.searchsorted(TIMES, p["at"]))
        if p["kind"] == "release":
            obj = released(s, p, begin)
        else:
            a, b, c = p["size"]
            m = colors[p["kind"]]
            g = Batch()
            edge = [
                (-a, -b * 0.62),
                (-0.21 * a, -b),
                (a, -b * 0.71),
                (0.62 * a, b),
                (-a * rng.uniform(0.47, 0.95), b * 0.69),
            ]
            g.v = [(x, y, z + 0.19 * y) for z in (-c, c) for x, y in edge]
            for face in [(4, 3, 2, 1, 0), (5, 6, 7, 8, 9)] + [
                (j, (j + 1) % 5, 5 + (j + 1) % 5, 5 + j) for j in range(5)
            ]:
                g.face(face, m)
            obj = g.finish("Cascade shatter %03d" % ix)
            obj.scale = (0.0001,) * 3
            obj.keyframe_insert("scale", frame=begin)
            obj.scale = (1,) * 3
            obj.keyframe_insert("scale", frame=begin + 1)
        obj.rotation_mode = "QUATERNION"
        prev = None
        for i in range(begin, COUNT):
            j = max(
                math.ceil((p["at"] - data["first"]) * 96),
                round((TIMES[i] - data["first"]) * 96),
            )
            row = poses[j, ix]
            assert row[2] < 15
            q = Quaternion(row[3:])
            if prev is not None and prev.dot(q) < 0:
                q.negate()
            obj.rotation_quaternion = q
            obj.location = row[:3]
            prev = q
            obj.keyframe_insert("location", frame=i + 1)
            obj.keyframe_insert("rotation_quaternion", frame=i + 1)
        linear(obj)
    s.frame_set(1)
    return data["rigid_count"]


def mist(take):
    rng = random.Random(73352)
    source = next(o for o in bpy.data.objects if o.name.startswith("Mist cloud"))
    seen = set()
    added = 0
    for event in take.events:
        key = tuple(sorted(event["pair"]))
        if event["at"] < 5 or key in seen or event["impulse"] < 7000:
            continue
        seen.add(key)
        base = np.array(event["point"])
        for j in range(3):
            o = source.copy()
            o.animation_data_clear()
            o.name = "Cascade mist"
            bpy.context.scene.collection.objects.link(o)
            birth = event["at"] + 0.033 * j
            vel = np.array(
                [rng.uniform(-2.1, 2.1), rng.uniform(-1.7, 1.7), rng.uniform(0.5, 1.5)]
            )
            for age, size in [
                (0, 0.0001),
                (0.08, 0.24),
                (0.32, 0.68),
                (0.67, 0.95),
                (1.15, 1.12),
                (1.83, 0.001),
            ]:
                if birth + age > TIMES[-1]:
                    f = COUNT - 1 + (birth + age - TIMES[-1]) * 24
                else:
                    f = frame(birth + age)
                o.location = base + vel * age**0.75
                o.scale = (size * 1.23, size, size * 0.71)
                o.keyframe_insert("location", frame=1 + f)
                o.keyframe_insert("scale", frame=1 + f)
            added += 1
    return added
