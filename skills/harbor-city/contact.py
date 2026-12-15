"""Check tire height through the entire animation using actual wheel geometry."""

import json
import sys
from pathlib import Path

import bpy
import numpy as np
import vehicles

bpy.ops.wm.open_mainfile(filepath=str(Path(sys.argv[1]).resolve()))
s = bpy.context.scene
data = {}
for role in ["red", "silver", "black", "bus"]:
    root = bpy.data.objects["Drive." + role]
    for pivot in vehicles.wheel_objects(root):
        candidates = []
        for ob in pivot.children_recursive:
            if ob.type != "MESH":
                continue
            positions = np.empty(len(ob.data.vertices) * 3, "f")
            ob.data.vertices.foreach_get("co", positions)
            if not positions.size:
                continue
            candidates.append((ob, positions.reshape(-1, 3)))
        data[pivot.name] = candidates
values = {k: [] for k in data}
for f in range(144):
    s.frame_set(f + 1)
    for key, items in data.items():
        bottom = min(
            float(
                (points @ np.array(ob.matrix_world[2][:3], dtype="f")).min()
                + ob.matrix_world[2][3]
            )
            for ob, points in items
        )
        values[key].append(bottom)
summary = {
    key: {
        "min_mm": round(min(row) * 1000, 3),
        "max_mm": round(max(row) * 1000, 3),
        "outside_15mm": sum(abs(z) > 0.015 for z in row),
    }
    for key, row in values.items()
}
print(summary)
Path(sys.argv[2]).write_text(
    json.dumps({"ground": 0, "sample_count": 144, "summary": summary}, indent=2) + "\n"
)
if len(summary) != 16 or any(x["outside_15mm"] for x in summary.values()):
    sys.exit(1)
