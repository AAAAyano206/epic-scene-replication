"""Project traffic envelopes in the saved rig. Counts frustum exits, not occlusion."""

import itertools
import json
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from traffic import DIMENSIONS

bpy.ops.wm.open_mainfile(filepath=str(Path(sys.argv[1]).resolve()))
s = bpy.context.scene
cam = bpy.data.objects["CAM • follow"]
actors = {o["actor"]: o for o in s.objects if o.get("actor")}
stats = {}
vis = []
for i in range(144):
    s.frame_set(i + 1)
    within = []
    for name, ob in actors.items():
        if name not in {"red", "black", "silver", "bus"} and i not in (
            0,
            24,
            48,
            72,
            96,
            120,
            143,
        ):
            continue
        k = ob["nominal_type"]
        l, w = DIMENSIONS[k]
        h = dict(sport=1.4, bus=3.6, suv=1.93, sedan=1.64)[k]
        pts = [
            world_to_camera_view(
                s, cam, ob.matrix_world @ Vector((x * w / 2, y * l / 2, z * h))
            )
            for x, y, z in itertools.product((-1, 1), (-1, 1), (0, 1))
        ]
        edge = (
            min(min(v.x, 1 - v.x) * 960 for v in pts),
            min(min(v.y, 1 - v.y) * 540 for v in pts),
        )
        inside = min(edge) > 0 and all(p.z > 0 for p in pts)
        if inside:
            within.append(name)
        if name not in {"red", "black", "silver", "bus"}:
            continue
        rec = stats.setdefault(
            name, {"cropped": [], "min_margin_px": 9999, "frame": None}
        )
        if not inside:
            rec["cropped"].append(i)
        if min(edge) < rec["min_margin_px"]:
            rec.update(min_margin_px=round(min(edge), 3), frame=i)
    if i in (0, 24, 48, 72, 96, 120, 143):
        vis.append((i, len(within), within))
out = {
    "frustum_check_only": "960x540, nominal traffic bounds. Excludes occlusion and motion blur.",
    "actors": stats,
    "full_bodies_in_frustum": vis,
}
print(json.dumps(stats, ensure_ascii=False))
Path(sys.argv[2]).write_text(json.dumps(out, indent=2) + "\n")
