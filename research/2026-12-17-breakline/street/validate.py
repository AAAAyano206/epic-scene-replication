"""Build-time checks for the static city module."""

import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parent))
from street import COLLECTION_NAME, build


build()
collection = bpy.data.collections[COLLECTION_NAME]
assert len(collection.objects) <= 325, len(collection.objects)
assert collection["safe_drive_min_x"] == -15.5
assert collection["safe_drive_max_x"] == 15.5
assert all(item is not None for item in (
    bpy.data.objects.get("avenue wet carriageway"),
    bpy.data.objects.get("architectural building shells"),
    bpy.data.objects.get("office and apartment windows"),
    bpy.data.objects.get("green traffic lenses"),
))
meshes = [obj for obj in collection.objects if obj.type == "MESH"]
vertices = sum(len(obj.data.vertices) for obj in meshes)
polygons = sum(len(obj.data.polygons) for obj in meshes)
assert vertices > 40_000
assert polygons > 10_000
print({"objects": len(collection.objects), "meshes": len(meshes), "vertices": vertices, "polygons": polygons})
