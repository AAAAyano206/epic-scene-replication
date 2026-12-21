"""Dependency-free validation for the vehicle detail specification."""

from __future__ import annotations

import ast
import json
from pathlib import Path

from spec import validate


HERE = Path(__file__).resolve().parent


def main() -> None:
    tree = ast.parse((HERE / "vehicles.py").read_text())
    calls = [node for node in ast.walk(tree) if isinstance(node, ast.Call)]
    forbidden = {
        "animation_data_clear", "keyframe_insert", "keyframe_delete",
        "transform_apply", "modifier_apply",
    }
    used = {
        node.func.attr for node in calls
        if isinstance(node.func, ast.Attribute) and node.func.attr in forbidden
    }
    assert not used, used
    # Free-standing panel-gap curves were removed after they appeared as
    # vertical needles when the stunt shell crumpled. Keep this a hard guard:
    # panel boundaries must come from the source/deformed body mesh.
    unsafe_helpers = {
        "_door_seals", "_police_shuts", "_pickup_lamps",
        "_pickup_grille", "_pickup_wipers_and_bed",
    }
    helper_calls = {
        node.func.id for node in calls
        if isinstance(node.func, ast.Name) and node.func.id in unsafe_helpers
    }
    assert not helper_calls, helper_calls
    report = validate()
    report.update({
        "passed": True,
        "forbidden_animation_calls": sorted(used),
        "free_space_seam_calls": sorted(helper_calls),
        "source": "procedural additive geometry; no external model redistributed",
    })
    (HERE / "validation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
