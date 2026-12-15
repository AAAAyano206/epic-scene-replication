"""Keep three-quarter hero angle, road boundaries, chain of reactions and crash geography visible."""

import math
import bpy
from mathutils import Vector, Quaternion
from sequence import shots, TIMES, sample
from street import Batch
from coachwork import solid
from mathutils.bvhtree import BVHTree


def framing(name, t, u):
    x, y = sample("black", t)[:2]
    if name == "avenue":
        return (
            (-7.4 + 2.65 * u, y + 39 - 3 * u, 15.2 - 4 * u),
            (3.12, y + 11.2, 0.74),
            34,
            0,
        )
    if name == "hunt":
        return (
            (x - 3.68 - 1.46 * u, y + 7.85 - 4.19 * u, 0.50 + 0.37 * u),
            (x, y + 0.45, 0.874),
            39,
            1.9 + 1.6 * u,
        )
    if name == "blockade":
        return (
            (-7.65 + 10.4 * u, 65.5 + 10 * u, 18.5 + 18 * u),
            (2.03, 34.5 - u * 5.4, 0.35),
            24,
            -0.75 + u * 1.5,
        )
    if name == "roof":
        return (
            (-6.85 + 1.08 * u, y - 4.9 + 4.2 * u, 0.82 + 0.37 * u),
            (x + 0.77, y + 0.22, 1.39),
            34,
            -2.3 + u * 4.15 + 13 * math.sin(math.pi * u) ** 2,
        )
    if name == "pivot":
        return (
            (-5.85 + 0.95 * u, 29.7 + u * 3.55, 1.55 + u * 1.55),
            (3.92, y + 0.48, 1.08),
            34,
            -1.25 + u * 1.25,
        )


def move(s):
    changed = []
    for name, f, l, _, _ in shots():
        if name not in ("avenue", "hunt", "blockade", "pivot", "roof"):
            continue
        ob = bpy.data.objects["CAM • Pier / " + name]
        ob.animation_data_clear()
        ob.data.animation_data_clear()
        ob.rotation_mode = "QUATERNION"
        prev = None
        for i in range(f - 1, l + 1):
            u = (i - f) / (l - f)
            t = TIMES[max(0, i)] if i >= 0 else TIMES[0] - 1 / 24
            p, q, lens, roll = framing(name, t, u)
            v = Vector(q) - Vector(p)
            rot = v.to_track_quat("-Z", "Y") @ Quaternion((0, 0, 1), math.radians(roll))
            if prev and rot.dot(prev) < 0:
                rot.negate()
            prev = rot.copy()
            ob.location = p
            ob.rotation_quaternion = rot
            ob.data.lens = lens
            ob.data.dof.focus_distance = v.length
            ob.keyframe_insert("location", frame=i + 1)
            ob.keyframe_insert("rotation_quaternion", frame=i + 1)
            ob.data.keyframe_insert("dof.focus_distance", frame=i + 1)
        for data in (ob, ob.data):
            for fc in data.animation_data.action.fcurves:
                for pt in fc.keyframe_points:
                    pt.interpolation = "LINEAR"
        changed.append(name)
    return changed


def panel(s):
    # Trace seams along the actual door surface, in vehicle coordinates.
    s.frame_set(1)
    r = bpy.data.objects["Drive.black"]
    ob = bpy.data.objects["Drive.black.body"].evaluated_get(
        bpy.context.evaluated_depsgraph_get()
    )
    tr = r.matrix_world.inverted() @ ob.matrix_world
    bv = BVHTree.FromPolygons(
        [tr @ v.co for v in ob.data.vertices], [p.vertices[:] for p in ob.data.polygons]
    )
    seam = solid("Door reveal", (0.003, 0.004, 0.006), 0.62, 0.11)
    highlight = solid("Machined graphite", (0.087, 0.093, 0.11), 0.27, 0.7, 0.4)
    chrome = solid("Belt moulding", (0.38, 0.407, 0.416), 0.19, 0.86)
    b = Batch()
    for side in [-1, 1]:

        def surf(y, z):
            p, n, *_ = bv.ray_cast((1.23 * side, y, z), (-side, 0, 0))
            if p and 0.803 < side * p.x < 0.999:
                return p

        def line(p, q, steps, radius, mat):
            prev = None
            for j in range(steps + 1):
                a, b0 = [u + (v - u) * j / steps for u, v in zip(p, q)]
                v = surf(a, b0)
                if v:
                    v.x += 0.001 * side
                    if prev and (v - prev).length < 0.12:
                        b.tube(prev, v, radius, mat, 6)
                prev = v

        for a, c in [
            ((0.94, 1.04), (0.90, 0.398)),
            ((-0.119, 1.04), (-0.106, 0.398)),
            ((-1.19, 1.04), (-0.86, 0.398)),
        ]:
            line(a, c, 25, 0.0051, seam)
        line((0.9, 0.398), (-0.86, 0.398), 38, 0.0048, seam)
        line((1.20, 1.036), (-1.94, 1.067), 60, 0.0068, chrome)
        line((0.964, 0.432), (-0.94, 0.432), 45, 0.0055, highlight)
        for y in [0.047, -0.962]:
            p = surf(y, 0.927)
            if p:
                b.orb(p, (0.009, 0.104, 0.023), seam, 16, 8)
                b.orb(
                    p + Vector((0.012 * side, 0, 0.007)),
                    (0.014, 0.091, 0.012),
                    highlight,
                    16,
                    8,
                )
        for j in range(3):
            line((1.035, 0.92 - j * 0.029), (1.215, 0.918 - j * 0.029), 6, 0.008, seam)
    trim = b.finish("Coach lines / shadow gaps")
    trim.parent = r
    return len(trim.data.polygons)


def pilot():
    # The open cockpit is visible through the windscreen and on the overhead pass.
    fabric = solid("Driver / jacket", (0.017, 0.020, 0.024), 0.64)
    glove = solid("Driver / nappa", (0.027, 0.019, 0.017), 0.52)
    helmet = solid("Driver / shell", (0.024, 0.032, 0.042), 0.21, 0.34, 0.72)
    visor = solid("Driver / visor", (0.007, 0.014, 0.021), 0.061, 0.65, 0.72)
    belt = solid("Driver / harness", (0.14, 0.021, 0.011), 0.48)
    b = Batch()
    b.orb((-0.36, -0.125, 0.685), (0.218, 0.16, 0.279), fabric, 22, 15)
    for side in [-1, 1]:
        a = (-0.355 + side * 0.186, -0.083, 0.801)
        e = (-0.352 + side * 0.225, 0.099, 0.629)
        h = (-0.346 + side * 0.151, 0.362, 0.841)
        b.orb(a, (0.084, 0.093, 0.09), fabric, 12, 8)
        b.tube(a, e, 0.079, fabric, 16)
        b.orb(e, (0.079, 0.077, 0.08), fabric, 12, 8)
        b.tube(e, h, 0.056, fabric, 16)
        b.orb(h, (0.046, 0.057, 0.052), glove, 16, 10)
        b.tube(
            (-0.356 + 0.129 * side, -0.09, 0.889),
            (-0.356 + 0.067 * side, 0.046, 0.635),
            0.021,
            belt,
            8,
        )
    b.orb((-0.359, -0.089, 1.011), (0.134, 0.159, 0.153), helmet, 32, 20)
    b.orb((-0.359, -0.016, 1.025), (0.132, 0.101, 0.069), visor, 32, 18)
    d = b.finish("Stunt driver • graphite")
    d.parent = bpy.data.objects["Drive.red"]
    return len(d.data.polygons)


def apply(s):
    return dict(angles=move(s), seam_polygons=panel(s), pilot_polygons=pilot())
