"""Original street trees and articulated background pedestrians for the quays."""

import random
from math import cos, pi, sin

import bpy
from mathutils import Vector
from street import Batch, mat


def crown(rng, wood, palette, k):
    tree = Batch()

    def leaf(origin, n):
        for j in range(n):
            a = rng.random() * 2 * pi
            z = rng.uniform(-1, 1)
            r = rng.random() ** 0.39
            center = origin + Vector(
                (r * 0.65 * cos(a), r * 0.61 * sin(a), r * 0.65 * z)
            )
            tilt = rng.uniform(-0.6, 1.4)
            p = rng.uniform(0.058, 0.119)
            u = Vector((p * cos(a), p * sin(a), p * tilt))
            v = Vector((-0.57 * p * sin(a), 0.57 * p * cos(a), 0.042))
            o = len(tree.v)
            tree.v.extend([tuple(center + d) for d in (-u, v, u, -v)])
            tree.face((o, o + 1, o + 2, o + 3), rng.choice(palette))

    v = Vector((0, 0, 0))
    for i in range(6):
        v2 = v + Vector((rng.uniform(-0.08, 0.09), rng.uniform(-0.09, 0.09), 0.79))
        tree.tube(v, v2, 0.183 - i * 0.023, wood, 9, 0.161 - i * 0.023)
        if i >= 2:
            for n in range(3):
                a = 2 * pi * n / 3 + 1.21 * i + rng.uniform(-0.37, 0.36)
                d = Vector((cos(a), sin(a), rng.uniform(0.55, 1.45)))
                b = v2 + d * 0.97
                tree.tube(v2, b, 0.068, wood, 7, 0.043)
                for j in range(4):
                    a2 = a + rng.uniform(-0.98, 0.98)
                    w = b + Vector(
                        (cos(a2), sin(a2), rng.uniform(0.21, 1.2))
                    ) * rng.uniform(0.6, 1.52)
                    tree.tube(b, w, 0.0341, wood, 6, 0.015)
                    for l in [-1, 0, 1]:
                        a3 = a2 + rng.uniform(-1, 1) + l * 0.85
                        end = w + Vector(
                            (0.52 * cos(a3), 0.52 * sin(a3), rng.uniform(0.24, 0.91))
                        )
                        tree.tube(w, end, 0.016, wood, 5, 0.004)
                        leaf(end, 48)
        v = v2
    return tree.finish("Plane tree %02d" % k)


def walk(index, x, y, rng, pal, cloth, coat, shoes, iron):
    # Shared wardrobe, varying gait phases. The walker is distant in the image.
    root = bpy.data.objects.new("Walker %02d" % index, None)
    bpy.context.collection.objects.link(root)
    scale = rng.uniform(0.90, 1.09)
    root.scale = (scale,) * 3
    direction = rng.choice([-1, 1])
    root.rotation_euler[2] = pi if direction < 0 else 0
    body = Batch()
    skin = rng.choice(pal)
    denim = rng.choice(cloth)
    outer = rng.choice(coat)
    body.orb((0, 0, 1.195), (0.211, 0.149, 0.35), outer)
    body.tube((0, 0, 0.824), (0, 0, 1.381), 0.204, outer, 12, 0.178)
    body.tube((0, 0, 1.374), (0, 0.01, 1.528), 0.085, skin)
    body.orb((0, 0.017, 1.594), (0.106, 0.106, 0.144), skin)
    body.orb((0, -0.011, 1.65), (0.117, 0.104, 0.104), rng.choice(cloth))
    body.orb((0, 0.109, 1.581), (0.023, 0.024, 0.035), skin)
    body.tube((0, 0, 1.375), (0, 0, 1.48), 0.146, rng.choice(cloth), 12, 0.137)
    if index % 4 == 0:
        body.orb((0, -0.142, 1.244), (0.161, 0.091, 0.203), denim)
    if index % 4 == 2:
        body.tube((0.23, 0.2, 1.10), (0.23, 0.2, 2.081), 0.009, iron)
        for a in range(12):
            ang = a * 2 * pi / 12
            ang2 = (a + 1) * 2 * pi / 12
            tip = (0.23, 0.2, 2.081)
            i = len(body.v)
            body.v.extend(
                [
                    tip,
                    (0.23 + 0.575 * cos(ang), 0.2 + 0.575 * sin(ang), 1.865),
                    (0.23 + 0.575 * cos(ang2), 0.2 + 0.575 * sin(ang2), 1.865),
                ]
            )
            body.face((i, i + 1, i + 2), denim)
    ob = body.finish("Walking coat")
    ob.parent = root
    pace = rng.uniform(0.96, 1.22)
    phase = rng.random() * pi * 2
    limbs = []
    for s in [-1, 1]:
        leg = Batch()
        leg.tube((0, 0, 0.022), (0, 0.012, -0.394), 0.104, denim, 8, 0.077)
        leg.orb((0, 0.012, -0.39), (0.078, 0.078, 0.083), denim)
        up = leg.finish("Trouser")
        up.parent = root
        up.location = (s * 0.099, 0.0, 0.891)
        shin = Batch()
        shin.tube((0, 0, 0.0), (0, -0.023, -0.406), 0.078, denim, 8, 0.057)
        shin.orb((0, 0.04, -0.425), (0.069, 0.137, 0.06), shoes)
        foot = shin.finish("Stride")
        foot.parent = up
        foot.location = (0, 0.012, -0.394)
        arm = Batch()
        arm.tube((0, 0, 0), (s * 0.025, 0, -0.286), 0.084, outer, 9, 0.065)
        arm.tube(
            (s * 0.025, 0, -0.286), (s * 0.039, 0.113, -0.517), 0.066, outer, 9, 0.05
        )
        arm.orb((s * 0.039, 0.125, -0.543), (0.049, 0.059, 0.065), skin)
        arm.orb((0, 0, 0), (0.081, 0.084, 0.086), outer)
        sleeve = arm.finish("Sleeve")
        sleeve.location = (s * 0.198, 0, 1.326)
        sleeve.parent = root
        limbs.append((s, up, foot, sleeve))
    for i in range(0, 145, 4):
        t = i / 24
        angle = t * 5.52 * pace + phase
        root.location = (
            x,
            y + direction * (t - 3) * pace * scale,
            0.15 - 0.015 * abs(sin(angle)),
        )
        root.keyframe_insert("location", frame=i + 1)
        for side, up, foot, sleeve in limbs:
            a = angle + (pi if side < 0 else 0)
            for obj, rot in [
                (up, -0.336 * sin(a) - 0.10),
                (foot, 0.12 + 0.48 * max(0, -cos(a))),
                (sleeve, 0.27 * sin(a)),
            ]:
                obj.rotation_euler.x = rot
                obj.keyframe_insert("rotation_euler", index=0, frame=i + 1)
    return root


def build(seed=137, variant="harbor"):
    r = random.Random(seed + 156)
    wood = mat("Plane bark", "5D4939", 0.85)
    iron = mat("Tree gratings", "273138", 0.44, 0.65)
    leaves = [
        mat("Leaf " + v, v, 0.81)
        for v in (
            "596133",
            "767529",
            "465126",
            "3C4C31",
            "87783F",
            "AD8139",
            "937033",
            "B88032",
            "A15B29",
        )
    ]
    masters = [crown(r, wood, leaves[i * 2 : i * 2 + 5], i) for i in range(3)]
    grate = Batch()
    treeid = 0
    for s in (-1, 1):
        for y in (-113, -89, -72, -58, -16, 4, 25, 39, 70, 89, 116, 140):
            yy = y + r.uniform(-1.1, 1.1) + (4 if s < 0 and y != 39 else 0)
            xx = 11.85 * s
            if treeid < 3:
                obj = masters[treeid]
            else:
                obj = r.choice(masters).copy()
                bpy.context.collection.objects.link(obj)
            treeid += 1
            obj.location = (xx, yy, 0.145)
            obj.rotation_euler.z = r.random() * 2 * pi
            obj.scale = (
                r.uniform(0.74, 0.97),
                r.uniform(0.76, 1.04),
                r.uniform(0.87, 1.3),
            )
            grate.box((xx, yy, 0.151), (1.33, 1.34, 0.031), wood)
            for j in range(18):
                grate.box((xx - 0.614 + j * 0.072, yy, 0.167), (0.04, 1.3, 0.015), iron)
    grate.finish("Cast iron tree grates")
    skin = [
        mat("Complexion " + v, v)
        for v in ("754634", "B87D63", "C5927B", "C29776", "5F3828")
    ]
    cloth = [
        mat("Trouser " + v, v)
        for v in ("303C4C", "453F3E", "303032", "4E5347", "212329")
    ]
    coats = [
        mat("Outerwear " + v, v)
        for v in (
            "264255",
            "A56842",
            "753831",
            "D29931",
            "242731",
            "425456",
            "79818E",
            "292929",
        )
    ]
    shoes = mat("Walking shoes", "251F21")
    for side in (-1, 1):
        for j, yy in enumerate(
            [-102, -84, -66, -55, -21, -11, 6.5, 17, 30, 36, 68, 78, 98, 120]
        ):
            x = side * r.uniform(12.66, 13.54)
            walk(
                (0 if side < 0 else 14) + j,
                x,
                yy + r.uniform(-1.3, 1.3),
                r,
                skin,
                cloth,
                coats,
                shoes,
                iron,
            )
