#!/usr/bin/env python3
"""Print the imported object hierarchy and bounds used by the model exporter."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[3]


def bounds(objects: list[bpy.types.Object]) -> tuple[Vector, Vector]:
    points = [obj.matrix_world @ Vector(corner) for obj in objects for corner in obj.bound_box]
    return (
        Vector(tuple(min(point[axis] for point in points) for axis in range(3))),
        Vector(tuple(max(point[axis] for point in points) for axis in range(3))),
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("asset", type=Path)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else sys.argv[1:])
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(args.asset.resolve()), import_pack_images=True, merge_vertices=False)
    objects = list(bpy.context.scene.objects)
    meshes = [obj for obj in objects if obj.type == "MESH"]
    lo, hi = bounds(meshes)
    print("BOUNDS", tuple(round(v, 6) for v in lo), tuple(round(v, 6) for v in hi))
    for obj in objects:
        materials = [slot.material.name if slot.material else "-" for slot in obj.material_slots]
        parent = obj.parent.name if obj.parent else "-"
        print(obj.type, obj.name, "parent=" + parent, "materials=" + repr(materials))


if __name__ == "__main__":
    main()
