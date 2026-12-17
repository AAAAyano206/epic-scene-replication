#!/usr/bin/env python3
"""Blender-side continuity check for the two rollover police cars."""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import bpy
import numpy as np


HERE = Path(__file__).resolve().parent
BREAKLINE = HERE.parent
sys.path.insert(0, str(BREAKLINE))

from structure.blender import StructureSystem  # noqa: E402
from vehicles import fleet  # noqa: E402


def _source_triangles(batch) -> np.ndarray:
    batch.source.data.calc_loop_triangles()
    triangles = list(batch.source.data.loop_triangles)
    if len(triangles) > 480:
        triangles = [triangles[index] for index in np.linspace(0, len(triangles) - 1, 480).astype(int)]
    local = np.asarray(
        [[batch.source.data.vertices[index].co[:] for index in tri.vertices] for tri in triangles]
    )
    matrix = np.asarray(batch.source.matrix_world)
    return local @ matrix[:3, :3].T + matrix[:3, 3]


def _fragment_triangles(batch) -> np.ndarray:
    values = np.empty(len(batch.obj.data.vertices) * 3, dtype=np.float64)
    batch.obj.data.vertices.foreach_get("co", values)
    return values.reshape(-1, 3, 3)


def main() -> dict[str, object]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    pack = np.load(BREAKLINE / "physics/state.npz", allow_pickle=False)
    state, names = pack["state"], pack["names"]
    cars = {index: fleet.make("police", index, with_damage=False) for index in (11, 12)}
    start = time.perf_counter()
    system = StructureSystem(cars, state, names, HERE / "structure-cache.npz")
    bind_s = time.perf_counter() - start
    errors: list[float] = []
    records = []
    last_applied_frame = 0
    for car_index, car in cars.items():
        # Rewind to an intact sample before moving a parent whose panes may be
        # hidden.  Then visit fractures chronologically, matching a real render
        # and avoiding stale hidden-object matrices in Blender's dependency graph.
        system.apply(0)
        batches = sorted(
            (batch for batch in system.fragments if f"fleet.police.{car_index:02d}." in batch.source.name),
            key=lambda batch: batch.fracture_frame,
        )
        for batch in batches:
            row = state[batch.fracture_frame, car_index]
            car.root.location = row[:3]
            car.root.rotation_mode = "YXZ"
            car.root.rotation_euler = (row[4], row[5], row[3])
            fleet.pose(car, row[6], row[7], batch.fracture_frame / 120.0)
            bpy.context.view_layer.update()
            system.apply(batch.fracture_frame)
            last_applied_frame = batch.fracture_frame
            bpy.context.view_layer.update()
            source = _source_triangles(batch)
            shards = _fragment_triangles(batch)
            error = np.linalg.norm(source - shards, axis=2)
            errors.append(float(error.max()))
            records.append(
                {
                    "vehicle": str(names[car_index]),
                    "source": batch.source.name,
                    "fracture_frame": batch.fracture_frame,
                    "shards": len(shards),
                    "maximum_initial_error_m": round(float(error.max()), 7),
                    "source_hidden": bool(batch.source.hide_render),
                    "shards_visible": not bool(batch.obj.hide_render),
                }
            )
    start = time.perf_counter()
    system.apply(last_applied_frame)
    repeat_ms = (time.perf_counter() - start) * 1000.0
    maximum_error = max(errors, default=0.0)
    failures = []
    if maximum_error > 0.001:
        failures.append(f"碎片初帧与形变窗面偏差 {maximum_error:.6f} m")
    if any(not item["source_hidden"] or not item["shards_visible"] for item in records):
        failures.append("原窗/碎片显隐不互斥")
    result = {
        "status": "pass" if not failures else "fail",
        "blender": bpy.app.version_string,
        "vehicles": ["police8", "police9"],
        "binding_seconds": round(bind_s, 4),
        "mesh_bindings": {str(names[index]): len(system.bindings[system.vehicle_names.index(str(names[index]))]) for index in cars},
        "fragment_batches": len(system.fragments),
        "maximum_initial_fragment_error_m": round(maximum_error, 7),
        "repeat_sample_apply_ms": round(repeat_ms, 4),
        "records": records,
        "failures": failures,
    }
    (HERE / "blender-validation.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


if __name__ == "__main__":
    result = main()
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(result["status"] != "pass")
