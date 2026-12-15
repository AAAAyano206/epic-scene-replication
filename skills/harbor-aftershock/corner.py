"""Pickup on the crossing. Project damage onto the deformed surface and dress the side street."""

from core import LOG, OUT, sha, write, read
from coachwork import solid
from street import Batch
import bpy, bmesh, random, time
from mathutils import Vector
from mathutils.bvhtree import BVHTree


def rebind(scene):
    car = bpy.data.objects["Drive.black"]
    # This car has a painted roof. A second radial fracture above it looks like
    # an intact floating piece of glass after rollover. Retain only steel scuffs.
    bpy.data.objects["Damage / black roof fracture"].hide_render = True
    result = {}
    for suffix, where in [
        ("windscreen impact", "glass_windshield"),
        ("roof road rash", "body"),
        ("right flank gouges", "body"),
    ]:
        ob = bpy.data.objects["Damage / black " + suffix]
        target = bpy.data.objects["Drive.black." + where]
        glass = "glass" in where
        roof = "roof" in suffix
        if roof:
            # Metal has an opening for the roof glass. Trace only the two
            # outer rails, keeping clear of the panoramic window.
            for idx, spline in enumerate(ob.data.splines):
                for j, p in enumerate(spline.points):
                    p.co.x = (-1 if idx % 2 else 1) * (
                        0.663 + 0.008 * (idx // 2) + 0.003 * j
                    )
        start = ob["damage_start_film_frame"]
        # Transform in the local frame of the moving vehicle. Shrink before
        # projection to avoid crossing the A pillars or the roof edge.
        points = []
        for spline in ob.data.splines:
            raw = [Vector(p.co[:3]) for p in spline.points]
            if not glass:
                a, b = raw[0], raw[-1]
                spline.points.add(12)
                raw = [a.lerp(b, j / 13) for j in range(14)]
            for p, v in zip(spline.points, raw):
                if glass:
                    v = Vector(
                        (0.26 + 0.71 * (v.x - 0.29), v.y, 1.38 + 0.77 * (v.z - 1.40))
                    )
                elif roof:
                    v.y = max(-1.34, min(0.21, v.y))
                    v.x *= 1.0
                else:
                    v.y = max(-1.03, min(1.00, v.y))
                    v.z = min(0.984, v.z)
                points.append((p, v))
        ob.data.bevel_depth = 0.00082 if glass else (0.0031 if roof else 0.0024)
        # A reveal by scaling around the origin detached the marks for two
        # frames. Key the radius instead, so the geometry always stays attached.
        ob.animation_data_clear()
        ob.scale = (1, 1, 1)
        size = ob.data.bevel_depth
        for f, x in [(0, 0), (start - 1, 0), (start, 0.58), (start + 2, 1)]:
            ob.data.bevel_depth = size * x
            ob.data.keyframe_insert("bevel_depth", frame=f + 1)
        offsets = []
        for f in sorted(
            {
                start,
                *[
                    a
                    for a in (207, 229, 242, 244, 247, 257, 262, 264, 272, 313, 350)
                    if a > start
                ],
            }
        ):
            scene.frame_set(f + 1)
            dg = bpy.context.evaluated_depsgraph_get()
            ref = target.evaluated_get(dg)
            mat = car.matrix_world.inverted() @ ref.matrix_world
            tree = BVHTree.FromPolygons(
                [mat @ v.co for v in ref.data.vertices],
                [p.vertices[:] for p in ref.data.polygons],
            )
            for index, (p, v) in enumerate(points):
                if glass:
                    pt, normal, face, distance = tree.ray_cast(
                        (v.x, 2.8, v.z), (0, -1, 0)
                    )
                    outward = Vector((0, 1, 1))
                elif roof:
                    pt, normal, face, distance = tree.ray_cast(
                        (v.x, v.y, 2.8), (0, 0, -1)
                    )
                    outward = Vector((0, 0, 1))
                else:
                    pt, normal, face, distance = tree.ray_cast(
                        (1.6, v.y, v.z), (-1, 0, 0)
                    )
                    outward = Vector((1, 0, 0))
                if pt is None or (roof and pt.z < 1.46):
                    pt, normal, face, distance = tree.find_nearest(v)
                if normal.dot(outward) < 0:
                    normal.negate()
                final = pt + normal * (0.0012 if glass else 0.0016)
                offsets.append((final - v).length)
                p.co = (*final, 1)
                p.keyframe_insert("co", frame=f + 1)
        for fc in ob.data.animation_data.action.fcurves:
            for pt in fc.keyframe_points:
                pt.interpolation = "LINEAR"
        result[suffix] = dict(
            surface=target.name,
            points=len(points),
            max_relocation_m=round(max(offsets), 5),
        )
    return result


def clear(s):
    ob = bpy.data.objects["Aftershock / district / batched geometry"]
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    # Detached sills at the junction crossed beyond the gable, as could
    # be seen against the sky at the upper right of F310. Remove the whole
    # disconnected components whose centres are in the street opening.
    unvisited = set(bm.verts)
    bad = []
    count = 0
    while unvisited:
        island = [unvisited.pop()]
        for v in island:
            for e in v.link_edges:
                other = e.other_vert(v)
                if other in unvisited:
                    unvisited.remove(other)
                    island.append(other)
        center = sum((v.co for v in island), Vector()) / len(island)
        if 4 < center.z < 18 and min(abs(center.y - q) for q in (-36, 52)) < 10.45:
            bad.extend(island)
            count += 1
    bmesh.ops.delete(bm, geom=bad, context="VERTS")
    bm.to_mesh(ob.data)
    bm.free()
    return count


def row():
    matt = solid("Side street / cast iron", (0.026, 0.031, 0.034), 0.32, 0.53)
    collar = solid("Side street / seal", (0.15, 0.137, 0.115), 0.32, 0.6)
    ivory = solid("Side street / limestone", (0.38, 0.34, 0.29), 0.68)
    grey = solid("Side street / paving", (0.18, 0.18, 0.17), 0.6)
    teal = solid("Side street / teal", (0.016, 0.10, 0.117), 0.46)
    green = solid("Side street / bottle", (0.04, 0.084, 0.055), 0.44)
    red = solid("Side street / oxblood", (0.202, 0.025, 0.018), 0.47)
    auburn = solid("Side street / autumn", (0.28, 0.125, 0.017), 0.73)
    hoard = solid("Side street / billboard", (0.044, 0.028, 0.021), 0.23, 0.32)
    glass = solid(
        "Side street / canopy glazing", (0.027, 0.046, 0.060), 0.136, 0.48, 0.47
    )
    warm = solid("Side street / window", (0.42, 0.197, 0.079), 0.22, 0.2, 0.2, 0.95)
    light = solid("Side street / lamp", (1.0, 0.71, 0.41), 0.21, 0.1, 0.2, 7.5)
    paint = solid("Side street / yellow", (0.49, 0.318, 0.049), 0.57)
    canopy = [green, teal, hoard, red]
    b = Batch()
    rng = random.Random(71552)
    b.box((54, 59.84, 0.065), (78, 2.56, 0.127), grey)
    b.box((54, 58.58, 0.078), (78, 0.19, 0.158), ivory)
    for x in range(16, 95):
        b.box((x, 59.84, 0.13), (0.015, 2.5, 0.009), collar)
    for y in [58.15, 57.94]:
        b.box((54, y, 0.012), (78, 0.071, 0.008), paint)
    for x in range(18, 104, 7):
        b.box((x, 52.2, 0.013), (3, 0.12, 0.01), ivory)
    # Walls were surveyed from camera rays at the rollover. Three depth
    # setbacks: the next shopfront never floats in the mouth of the alley.
    lots = [
        (15.5, 28.5, 61.09),
        (28.7, 46.0, 63.15),
        (46.7, 62.4, 63.85),
        (63, 84.0, 64.55),
    ]
    bays = 0
    for k, (x0, x1, y) in enumerate(lots):
        width = x1 - x0
        n = int(width / 3.6)
        w = width / n
        b.box(
            ((x0 + x1) * 0.5, (y + 61.11) * 0.5, 0.064),
            (width, max(y - 61.11, 0.1), 0.127),
            grey,
        )
        b.box(((x0 + x1) * 0.5, y - 0.187, 3.69), (width, 0.50, 0.16), ivory)
        for i in range(n):
            x = x0 + w * (i + 0.5)
            color = canopy[(k + i // 2) % 4]
            bays += 1
            b.box((x, y - 0.155, 1.93), (w - 0.10, 0.24, 3.52), color)
            b.box((x, y - 0.334, 1.61), (w - 0.43, 0.105, 2.34), glass)
            b.box((x - w * 0.287, y - 0.414, 1.72), (0.80, 0.106, 2.59), matt)
            b.box(
                (x - w * 0.287, y - 0.482, 1.72),
                (0.67, 0.061, 2.24),
                warm if i % 3 == 1 else glass,
            )
            b.box(
                (x + 0.56, y - 0.407, 2.48),
                (w - 1.57, 0.065, 0.39),
                warm if i % 3 else glass,
            )
            for j in [-1, 0, 1]:
                b.box(
                    (x + 0.53 + 0.69 * j, y - 0.453, 1.614), (0.054, 0.086, 2.25), color
                )
            b.box((x, y - 0.68, 2.95), (w - 0.17, 1.02, 0.146), color)
            b.box((x, y - 1.18, 2.836), (w - 0.17, 0.081, 0.235), color)
            b.box((x - w * 0.5 + 0.08, y - 0.283, 2.0), (0.184, 0.295, 3.74), ivory)
            for j in range(5):
                b.box(
                    (x - 0.26 + j * 0.22, y - 0.291, 3.385),
                    (0.126, 0.039, rng.uniform(0.08, 0.195)),
                    ivory,
                )
            for j in range(1, 6):
                z = 3.57 + j * 3.09
                b.box(
                    (x - w * 0.5 + 0.08, y - 0.111, z - 0.3), (0.121, 0.17, 3.22), grey
                )
                if (i + j) % 4 == 1:
                    b.box((x, y - 0.105, z - 0.33), (1.1, 0.138, 1.46), warm)
                    for t in [-0.55, 0, 0.55]:
                        b.box((x + t, y - 0.208, z - 0.345), (0.086, 0.071, 1.57), matt)
                    b.box((x, y - 0.215, z - 0.135), (1.15, 0.068, 0.078), matt)
                    b.box((x, y - 0.168, z - 1.128), (1.37, 0.37, 0.14), ivory)
    for x in [18.6, 29.3, 39.8, 51, 63.4, 76, 89]:
        y = 58.99
        b.tube((x, y, 0.1), (x, y, 4.62), 0.072, matt, 10, 0.042)
        b.tube((x, y, 0.1), (x, y, 0.91), 0.148, matt, 10, 0.11)
        b.tube((x, y, 4.31), (x, y - 0.59, 4.65), 0.049, matt, 9)
        b.tube((x, y - 0.6, 4.61), (x, y - 0.6, 4.78), 0.305, matt, 12, 0.138)
        b.orb((x, y - 0.6, 4.596), (0.236, 0.236, 0.117), light, 12, 6)
        b.box((x + 0.391, y, 3.35), (0.702, 0.068, 1.38), red if x > 36 else teal)
        b.box((x + 0.39, y - 0.042, 3.27), (0.41, 0.016, 0.098), ivory)
        for shift in [-2.9, 2.9]:
            b.tube((x + shift, y, 0.13), (x + shift, y, 0.943), 0.064, matt, 10)
            b.tube((x + shift, y, 0.84), (x + shift, y, 0.89), 0.068, ivory, 10)
        b.box((x + 1.83, y + 0.27, 0.414), (1.034, 0.696, 0.657), hoard)
        for j in range(13):
            b.orb(
                (
                    x + 1.83 + rng.uniform(-0.45, 0.45),
                    y + 0.27 + rng.uniform(-0.22, 0.22),
                    0.782 + rng.random() * 0.24,
                ),
                (0.198, 0.22, 0.233),
                rng.choice([green, green, auburn]),
                7,
                4,
            )
    ob = b.finish("Backing street / quayside parade")
    return dict(shop_bays=bays, triangles=len(ob.data.loop_triangles), seed=71552)


def build():
    now = time.monotonic()
    src = OUT / "aftershock.blend"
    assert sha(src) == read(LOG / "aftershock.json")["sha"]
    bpy.ops.wm.open_mainfile(filepath=str(src))
    scene = bpy.context.scene
    anchors = rebind(scene)
    sky = clear(scene)
    shops = row()
    scene.frame_set(1)
    bpy.context.view_layer.update()
    file = OUT / "corner.blend"
    bpy.context.preferences.filepaths.save_version = 0
    bpy.ops.wm.save_as_mainfile(filepath=str(file), compress=True)
    spec = dict(
        source_sha=sha(src),
        sha=sha(file),
        external=bpy.utils.blend_paths(absolute=True, packed=False),
        detail=shops,
        removed_features=sky,
        bind=anchors,
        frames=list(range(180, 351)),
        seconds=round(time.monotonic() - now, 4),
    )
    write(LOG / "corner.json", spec)
    print(anchors, sky, shops, flush=True)


if __name__ == "__main__":
    build()
