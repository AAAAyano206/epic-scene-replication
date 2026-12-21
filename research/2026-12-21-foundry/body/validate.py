"""Exercise Foundry coachwork against the real Tevy sedan hierarchy."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

import bpy
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
SWITCHYARD = ROOT / ".runtime/forge/story/research/2026-12-17-switchyard"
sys.path[:0] = [str(SWITCHYARD / "vehicles"), str(SWITCHYARD), str(Path(__file__).parent)]

from vehicles import fleet  # noqa: E402
from coachwork import ATTRIBUTE, CoachworkShell  # noqa: E402


def coordinates(obj):
    value = np.empty(len(obj.data.vertices) * 3, dtype=np.float32)
    obj.data.vertices.foreach_get("co", value)
    return value


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=ROOT / ".runtime/forge/material/strain.npz")
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("validation.json"))
    args = parser.parse_args()
    pack = np.load(ROOT / "research/2026-12-18-grit/solve/physics/state.npz")
    state, names = pack["state"], list(map(str, pack["names"]))
    car = fleet.make("police", 11, with_damage=False)
    body = next(obj for obj in bpy.data.objects if obj.name.startswith("fleet.police.11.")
                and str(obj.get("source_part", "")).split(".")[0] == "body")
    loose = body.copy(); loose.data = body.data.copy(); loose.name = body.name + ".released-panel"
    bpy.context.scene.collection.objects.link(loose)
    before = coordinates(body)
    driver = CoachworkShell({11: car}, state, names, args.cache)
    bound_names = [binding.obj.name for binding in driver.bindings[0]]
    driver.apply(6750)
    overlay = bpy.data.objects.get("fleet.police.11.white-door-1")
    door = next(binding.obj for binding in driver.bindings[0]
                if binding.source_part == "door_FL_body")
    white_real_door = any(slot.material and slot.material.get("foundry_livery") == "white"
                          for slot in door.material_slots)
    marking = bpy.data.objects.get("fleet.police.11.police-1")
    intact_marking_visible = bool(marking is not None and not marking.hide_render)
    preimpact_exact = bool(np.array_equal(before, coordinates(body)))
    curve = bpy.data.curves.new("police8 reduced BIW", "CURVE")
    biw = bpy.data.objects.new(curve.name, curve); biw.parent = car.motion
    bpy.context.scene.collection.objects.link(biw)
    driver.apply(6750); intact_biw_visible = not biw.hide_render
    driver.apply(7679); collapsed_biw_hidden = bool(biw.hide_render)
    damaged_marking_hidden = bool(marking is not None and marking.hide_render)
    after = coordinates(body)
    attribute = body.data.attributes.get(ATTRIBUTE)
    report = {
        "source": "Tevy Motors Family Sedan real part hierarchy",
        "bindings": len(driver.bindings[0]),
        "preimpact_exact": preimpact_exact,
        "released_panel_rebound": loose.name in bound_names,
        "maximum_body_coordinate_change_m": round(float(np.max(np.abs(after - before))), 6),
        "damage_attribute": attribute is not None,
        "legacy_white_box_hidden": bool(overlay is not None and overlay.hide_render),
        "white_material_on_real_door": white_real_door,
        "intact_marking_visible": intact_marking_visible,
        "damaged_marking_hidden": damaged_marking_hidden,
        "intact_biw_visible": intact_biw_visible,
        "collapsed_biw_hidden": collapsed_biw_hidden,
        "passed": bool(len(driver.bindings[0]) == 33 and preimpact_exact
                       and loose.name not in bound_names and attribute is not None
                       and intact_biw_visible and collapsed_biw_hidden
                       and overlay is not None and overlay.hide_render and white_real_door
                       and intact_marking_visible and damaged_marking_hidden),
    }
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
