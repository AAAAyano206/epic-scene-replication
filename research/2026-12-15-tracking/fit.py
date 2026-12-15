"""Check the right-front caliper against moving metal over one complete rotation."""

import json
import math
from pathlib import Path

import bpy
from mathutils import Matrix
from mathutils.bvhtree import BVHTree

scene = bpy.context.scene
scene.frame_set(1)
d = bpy.context.evaluated_depsgraph_get()
o = scene.objects


def mesh(ob, root):
    ev = ob.evaluated_get(d)
    m = ev.to_mesh()
    mat = root.matrix_world.inverted() @ ev.matrix_world
    p = ([mat @ v.co for v in m.vertices], [list(i.vertices) for i in m.polygons])
    ev.to_mesh_clear()
    return p


cal = o["Caliper.FR"]
fixed = {
    ch.name: BVHTree.FromPolygons(*mesh(ch, o["Hub.FR"]))
    for ch in cal.children
    if ch.type in ["MESH", "FONT"]
}
record = {}
for part in ["wheel.003", "rim_fr", "Rotor.FR"]:
    v, p = mesh(o[part], o["Spin.FR"])
    for i in range(0, 360, 3):
        m = Matrix.Rotation(math.radians(i), 3, "Y")
        moving = BVHTree.FromPolygons([m @ pt for pt in v], p)
        for key, bv in fixed.items():
            hits = len(bv.overlap(moving))
            if hits:
                record.setdefault((part, key), []).append(i)
    print("CHECKED", part, flush=True)
out = {
    "step_degrees": 3,
    "samples": 120,
    "overlaps": {"/".join(k): len(v) for k, v in record.items()},
}
print(out)
Path("caliper.json").write_text(json.dumps(out, indent=2))
