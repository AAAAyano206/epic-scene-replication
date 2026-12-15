"""Cell interiors, glass rejection cracks and close-range trim."""

import math, random
import bpy
from mathutils.bvhtree import BVHTree
from reel import frame
from street import Batch
from coachwork import solid


def detail(s, take):
    rng = random.Random(70062)
    s.frame_set(1)
    fissure = solid(
        "Laminated glass / stress edge", (0.41, 0.53, 0.535), 0.37, 0.41, 0.4, 0.47
    )
    dark = solid("Engine cavity", (0.009, 0.012, 0.015), 0.65, 0.25)
    machined = solid("Machined steel", (0.255, 0.243, 0.22), 0.39, 0.76)
    gasket = solid("Cable cover", (0.027, 0.028, 0.029), 0.63)
    burnt = solid("Head covers", (0.135, 0.122, 0.11), 0.28, 0.65)
    out = {}
    for k in take.specs:
        root = s.objects["Drive." + k]
        # The look was losing its lower paint to opaque random flecks.
        for mat in bpy.data.materials:
            if (
                not mat.name.startswith("Cascade / " + k + " / ")
                or mat.get("vehicle_role") != "paint"
            ):
                continue
            nodes = mat.node_tree.nodes
            for n in nodes:
                if (
                    n.type == "MATH"
                    and n.operation == "MULTIPLY"
                    and abs(n.inputs[1].default_value - 0.68) < 0.001
                ):
                    n.inputs[1].default_value = 0.19
        window = next(
            o
            for o in root.children_recursive
            if o.type == "MESH" and "glass_windshield" in o.name
        )
        trans = root.matrix_world.inverted() @ window.matrix_world
        pts = [trans @ v.co for v in window.data.vertices]
        bv = BVHTree.FromPolygons(pts, [p.vertices[:] for p in window.data.polygons])
        low, high = min(v.z for v in pts), max(v.z for v in pts)
        height = high - low
        origin = (rng.uniform(-0.38, 0.4), low + 0.31 * height)

        def surface(x, z):
            pt, normal, *_ = bv.ray_cast((x, 2.8, z), (0, -1, 0))
            if pt is not None:
                if normal.y < 0:
                    normal.negate()
                return pt + normal * 0.00275

        glass = Batch()
        lines = []
        for i in range(14):
            angle = i * math.tau / 14 + rng.uniform(-0.12, 0.12)
            segs = []
            for j in range(rng.randint(6, 18)):
                dist = 0.023 * j
                a = angle + rng.uniform(-0.055, 0.055)
                pt = surface(
                    origin[0] + math.cos(a) * dist, origin[1] + math.sin(a) * dist * 0.7
                )
                if pt is None:
                    break
                if segs and (pt - segs[-1]).length < 0.105:
                    glass.tube(segs[-1], pt, 0.00135 if i % 3 else 0.0018, fissure, 4)
                segs.append(pt)
            lines.append(segs)
        for i, ray in enumerate(lines):
            other = lines[i - 1]
            for j in (2, 4, 7, 10):
                if j < min(len(ray), len(other)) and rng.random() < 0.66:
                    glass.tube(ray[j], other[j - 1], 0.0009, fissure, 4)
        if glass.f:
            crack = glass.finish("Spall / " + k)
            crack.parent = root
            hit = next(e for e in take.hits(k) if e["impulse"] > 3500)
            onset = math.ceil(frame(hit["at"] + 0.038))
            crack.hide_render = True
            crack.keyframe_insert("hide_render", frame=onset)
            crack.hide_render = False
            crack.keyframe_insert("hide_render", frame=onset + 1)
            out[k] = dict(onset=onset, faces=len(glass.f))
        if k not in ("a0", "b2"):
            continue
        # Mechanicals below the two actual bonnets which tear off in this take.
        g = Batch()
        g.box((0, 1.412, 0.57), (1.156, 0.681, 0.153), dark)
        g.box((0.084, 1.42, 0.68), (0.589, 0.43, 0.134), burnt)
        g.box((-0.381, 1.395, 0.683), (0.226, 0.267, 0.131), gasket)
        for j in range(8):
            g.box((0.092, 1.24 + j * 0.049, 0.753), (0.424, 0.012, 0.022), machined)
        for j in range(4):
            x = -0.18 + j * 0.108
            g.tube((x, 1.14, 0.619), (x, 1.322, 0.74), 0.035, gasket, 9)
            g.tube((x, 1.322, 0.74), (x + 0.02, 1.397, 0.748), 0.032, machined, 9)
        g.tube((-0.46, 1.169, 0.734), (-0.349, 1.36, 0.732), 0.032, machined, 9)
        o = g.finish("Powertrain / " + k, 0.005)
        o.parent = root
    return out
