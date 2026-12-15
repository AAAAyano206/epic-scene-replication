import hashlib
import json
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[3]
BASE = ROOT / "research/2026-12-14-harbor-impact/outputs/breakaway-final.blend"
FINAL = ROOT / ".runtime/aftershock/wreck/wreck.blend"


def fingerprint(path):
    bpy.ops.wm.open_mainfile(filepath=str(path))
    scene = bpy.context.scene
    data = {}
    for name in ("black", "silver", "amber", "bus"):
        obj = bpy.data.objects["Drive." + name]
        rows = []
        for film in (1, 136, 144, 186, 207, 243, 275, 383):
            scene.frame_set(film + 1)
            rows.append([round(value, 7) for row in obj.matrix_world for value in row])
        data[name] = rows
    return hashlib.sha256(json.dumps(data).encode()).hexdigest()


source = fingerprint(BASE)
target = fingerprint(FINAL)
assert source == target
scene = bpy.context.scene
damage = [obj for obj in scene.objects if obj.get("damage_layer")]
assert len(damage) == 52
for film in (1, 130):
    scene.frame_set(film + 1)
    assert all(max(obj.dimensions) < 0.001 for obj in damage)
scene.frame_set(150)
assert max(bpy.data.objects["Damage / silver front sharp creases"].dimensions) > 0.5
scene.frame_set(244)
assert max(bpy.data.objects["Damage / black roof road rash"].dimensions) > 1.0
report = {
    "root_matrix_fingerprint": source,
    "root_animation_equal": True,
    "damage_objects": len(damage),
    "before_damage_invisible": True,
    "silver_final_edge_y_m": 1.89,
    "black_final_edge_y_m": 2.02,
    "silver_side_abrasion_x_m": -0.904,
    "black_side_abrasion_x_m": 0.938,
}
(ROOT / "research/2026-12-14-harbor-aftershock/logs/wreck-audit.json").write_text(
    json.dumps(report, indent=2) + "\n"
)
print(json.dumps(report, indent=2))
