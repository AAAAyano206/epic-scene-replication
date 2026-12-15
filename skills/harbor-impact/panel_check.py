"""Locate intersecting panel triangles in actual evaluated models around each hit.

Count a sampled car pair once even if many triangles touch. This is a contact flag,
not a penetration depth or a judgement that the marked surfaces face the camera.
"""

import bpy
from mathutils.bvhtree import BVHTree
from collections import defaultdict, Counter
import numpy as np
import json
from sequence import LOG, OUT, SIM, screen, COUNT


def triangles(root, graph):
    parts = []
    for child in root.children_recursive:
        if (
            child.type != "MESH"
            or child.hide_render
            or child.name.startswith("Spray /")
        ):
            continue
        obj = child.evaluated_get(graph)
        mesh = obj.data
        if not len(mesh.polygons):
            continue
        xyz = np.empty(3 * len(mesh.vertices), dtype="f")
        mesh.vertices.foreach_get("co", xyz)
        M = np.array(obj.matrix_world, dtype="f")
        p = xyz.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
        parts.append((child.name, mesh, p, p.min(0), p.max(0)))
    return parts


def tree(group, other):
    low = np.min([g[3] for g in other], axis=0) - 0.001
    high = np.max([g[4] for g in other], axis=0) + 0.001
    faces, vertices, owners = [], [], []
    base = 0
    for n, mesh, p, lo, hi in group:
        if (lo > high).any() or (hi < low).any():
            continue
        mesh.calc_loop_triangles()
        t = np.empty(3 * len(mesh.loop_triangles), dtype=np.int32)
        mesh.loop_triangles.foreach_get("vertices", t)
        t = t.reshape(-1, 3)
        bounds = p[t]
        valid = np.all((bounds.min(1) <= high) & (bounds.max(1) >= low), axis=1)
        if not valid.any():
            continue
        ids, t = np.unique(t[valid], return_inverse=True)
        t = t.reshape(-1, 3)
        faces.append(t + base)
        vertices.append(p[ids])
        owners.extend([n] * len(t))
        base += len(ids)
    return (
        (
            BVHTree.FromPolygons(
                np.vstack(vertices).tolist(),
                np.vstack(faces).tolist(),
                all_triangles=True,
            ),
            owners,
        )
        if faces
        else (None, [])
    )


def measure(a, b):
    t, u = tree(a, b)
    v, w = tree(b, a)
    if not u or not w:
        return {}
    hit = Counter(u[x] + " / " + w[y] for x, y in t.overlap(v))
    return dict(hit.most_common(5))


def audit():
    bpy.ops.wm.open_mainfile(filepath=str(OUT / "breakaway-final.blend"))
    s = bpy.context.scene
    targets = defaultdict(set)
    for e in SIM["events"]:
        if "road" in e["pair"]:
            continue
        initial = round(24 * screen(e["at"]))
        peak = round(24 * screen(e["peak_t"]))
        last = round(24 * screen(e["last"]))
        for f in [
            initial - 1,
            initial,
            peak,
            peak + 1,
            (peak + last) // 2,
            last,
            last + 1,
        ]:
            if 0 <= f < COUNT:
                targets[f].add(tuple(e["pair"]))
    rows = []
    for f, pairs in sorted(targets.items()):
        s.frame_set(f + 1)
        g = bpy.context.evaluated_depsgraph_get()
        data = {
            k: triangles(bpy.data.objects["Drive." + k], g)
            for k in sorted(set().union(*pairs))
        }
        for a, b in sorted(pairs):
            hits = measure(data[a], data[b])
            rows.append(dict(frame=f, pair=[a, b], flags=hits))
            print(f, a, b, next(iter(hits), "clear"), flush=True)
    report = dict(
        frames=len(targets),
        pairs_sampled=len(rows),
        with_surface_contact=sum(1 for e in rows if e["flags"]),
        method="Blender evaluated visible meshes at selected frames near contacts. Five most frequent intersecting part pairs. No depth, visibility from camera, inside/containment, or continuous collision test.",
        samples=rows,
    )
    (LOG / "panels.json").write_text(json.dumps(report, indent=2))
    print({k: v for k, v in report.items() if k != "samples"})


if __name__ == "__main__":
    audit()
