"""Build and audit the OSM outskirts without starting a Blender UI."""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import time
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[2]
MODULE_PATH = Path(__file__).with_name("geography.py")


def load_module():
    spec = importlib.util.spec_from_file_location("harbor_geography", MODULE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def audit(variant: str, save: bool = False):
    geography = load_module()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    started = time.perf_counter()
    result = geography.build(variant=variant)
    elapsed = time.perf_counter() - started
    vertices = sum(
        len(obj.data.vertices) for obj in result["objects"] if obj.type == "MESH"
    )
    polygons = sum(
        len(obj.data.polygons) for obj in result["objects"] if obj.type == "MESH"
    )
    triangle_count = 0
    for obj in result["objects"]:
        if obj.type == "MESH":
            obj.data.calc_loop_triangles()
            triangle_count += len(obj.data.loop_triangles)
    clear_violations = 0
    for obj in result["objects"]:
        if obj.type != "MESH":
            continue
        for vertex in obj.data.vertices:
            x, y = vertex.co.x, vertex.co.y
            if (
                abs(x) < geography.CLEAR_X
                and geography.CLEAR_Y_MIN < y < geography.CLEAR_Y_MAX
            ):
                clear_violations += 1
    source_path = geography.SOURCES[variant]["path"]
    record = {
        **{
            key: value
            for key, value in result.items()
            if key not in {"collection", "objects"}
        },
        "source_path": str(source_path.relative_to(ROOT)),
        "source_sha256": hashlib.sha256(source_path.read_bytes()).hexdigest(),
        "blender": bpy.app.version_string,
        "elapsed_seconds": round(elapsed, 6),
        "object_count": len(result["objects"]),
        "vertex_count": vertices,
        "polygon_count": polygons,
        "triangle_count": triangle_count,
        "clear_area_vertex_violations": clear_violations,
    }
    assert clear_violations == 0, record
    assert result["building_count"] >= 250, record
    assert triangle_count < 400_000, record
    output_dir = ROOT / "research" / "2026-12-14-harbor-city" / "logs"
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / f"geo-build-{variant}.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n"
    )
    if save:
        blend = ROOT / ".runtime" / "harbor-map" / f"{variant}-geography-test.blend"
        bpy.ops.wm.save_as_mainfile(filepath=str(blend), check_existing=False)
        record["blend"] = str(blend.relative_to(ROOT))
    print(json.dumps(record, ensure_ascii=False, indent=2))
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("variant", choices=("harbor", "market"))
    parser.add_argument("--save", action="store_true")
    options = parser.parse_args()
    audit(options.variant, options.save)
