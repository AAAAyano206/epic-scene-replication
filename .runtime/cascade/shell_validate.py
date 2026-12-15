import json
import sys
from pathlib import Path

import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "research/2026-12-14-harbor-aftershock/outputs/aftershock.blend"
OUTPUT = ROOT / ".runtime/cascade/shell-validation.blend"
REPORT = ROOT / "research/2026-12-14-harbor-cascade/logs/shell-validation.json"

bpy.ops.wm.open_mainfile(filepath=str(SOURCE))
sys.path.insert(0, str(ROOT / "skills/harbor-impact"))
sys.path.insert(0, str(ROOT / "skills/harbor-cascade"))
import sequence
import shell

times = np.asarray(sequence.TIMES, dtype="f8")
track = np.asarray([sequence.sample("silver", float(t)) for t in times])
events = [
    event
    for event in sequence.SIM["events"]
    if any(str(part).startswith("silver.") for part in event.get("peak_parts", event.get("parts", [])))
]
root = bpy.data.objects["Drive.silver"]
summary = shell.apply(
    bpy.context.scene,
    root,
    "silver",
    track,
    times,
    events,
    mode="folds",
    actor="silver",
)
summary["blender"] = bpy.app.version_string
summary["source"] = str(SOURCE.relative_to(ROOT))
summary["output"] = str(OUTPUT.relative_to(ROOT))
summary["track_rows"] = len(track)
summary["event_ids"] = [event.get("pair") for event in events]
summary["wheel_meshes_with_shell_keys"] = [
    obj.name
    for pivot in root.children_recursive
    if pivot.get("vehicle_wheel") or pivot.get("wheel_radius")
    for obj in (pivot, *pivot.children_recursive)
    if obj.type == "MESH"
    and obj.data.shape_keys
    and any(key.name.startswith("Shell / ") for key in obj.data.shape_keys.key_blocks)
]
summary["max_shell_curve_points"] = max(
    (
        len(curve.keyframe_points)
        for obj in root.children_recursive
        if obj.type == "MESH" and obj.data.shape_keys and obj.data.shape_keys.animation_data
        for curve in obj.data.shape_keys.animation_data.action.fcurves
        if curve.data_path.startswith('key_blocks["Shell / ')
    ),
    default=0,
)
REPORT.parent.mkdir(parents=True, exist_ok=True)
REPORT.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n")
bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT), compress=True)
print(json.dumps(summary, ensure_ascii=False))
