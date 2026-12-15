"""Verify actual animated vertices at road contacts, including shape keys and rotating tyres."""

import bpy, json, sys
import numpy as np
from sequence import OUT, LOG, TIMES

sfile = OUT / ("breakaway-final.blend" if sys.argv[1] == "final" else "breakaway.blend")
bpy.ops.wm.open_mainfile(filepath=str(sfile))
s = bpy.context.scene
allrows = {}


def points(mesh):
    n = len(mesh.vertices)
    a = np.empty(n * 3, dtype="f")
    mesh.vertices.foreach_get("co", a)
    return a.reshape(-1, 3)


cars = ["black", "silver", "bus", "red", "amber"]
items = {}
for car in cars:
    r = bpy.data.objects["Drive." + car]
    group = []
    wheelmesh = {
        item
        for ob in r.children_recursive
        if ob.get("vehicle_wheel")
        for item in ob.children_recursive
    }
    for o in r.children_recursive:
        if o.type != "MESH" or not o.data.vertices or o.name.startswith("Spray /"):
            continue
        if car in ["red", "amber"] and o not in wheelmesh:
            continue
        group.append(
            (o, o in wheelmesh, points(o.data) if not o.data.shape_keys else None)
        )
    items[car] = group
for frame, t in enumerate(TIMES):
    s.frame_set(frame + 1)
    g = bpy.context.evaluated_depsgraph_get()
    row = {}
    for car in cars:
        a, b = 1000.0, 1000.0
        owner = ""
        for item, w, p in items[car]:
            o = item.evaluated_get(g)
            mat = np.array(o.matrix_world)[2]
            data = points(o.data) if p is None else p
            z = (
                data[:, 0] * mat[0] + data[:, 1] * mat[1] + data[:, 2] * mat[2]
            ).min().item() + mat[3]
            if w:
                b = min(z, b)
            elif z < a:
                a = z
                owner = o.name
        row[car] = [round(min(a, b), 5), round(b, 5), owner if a < b else "wheel"]
    allrows[frame] = row
for car in cars:
    c = [(r[car][0], f, r[car][2]) for f, r in allrows.items()]
    print(car, min(c), max(c), sum(v[0] < -0.01 for v in c))
print(
    "black",
    [
        (n, x["black"][0], x["black"][2])
        for n, x in allrows.items()
        if n > 220 and n % 4 == 0
    ],
)
print("external", bpy.utils.blend_paths(absolute=True, packed=False))
(LOG / ("contact-" + sys.argv[1] + ".json")).write_text(json.dumps(allrows))
