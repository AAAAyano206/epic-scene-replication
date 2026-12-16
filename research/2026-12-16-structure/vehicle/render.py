#!/usr/bin/env python3
"""Render the physically solved high-resolution surface in one shared scene."""

from __future__ import annotations

import argparse
import json
import math
import subprocess
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


def material(name: str, color, metallic=0.0, roughness=0.35, transmission=0.0):
    item = bpy.data.materials.new(name)
    item.diffuse_color = (*color, 1.0)
    item.use_nodes = True
    bsdf = item.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Roughness"].default_value = roughness
    if transmission:
        bsdf.inputs["Transmission Weight"].default_value = transmission
        bsdf.inputs["Alpha"].default_value = 0.38
        item.surface_render_method = "DITHERED"
    return item


def look_at(obj, point):
    obj.rotation_euler = (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()


def build_mesh(surface: np.lib.npyio.NpzFile):
    mesh = bpy.data.meshes.new("SolvedChaseSurface")
    mesh.from_pydata(surface["vertices"][0].tolist(), [], surface["triangles"].tolist())
    mesh.update()
    obj = bpy.data.objects.new("SolvedChaseSUV", mesh)
    bpy.context.collection.objects.link(obj)
    roles = surface["part_role"].tolist()
    triangle_roles = [roles[int(value)] for value in surface["triangle_part"]]
    if "triangle_material" in surface and len(surface["triangle_material"]) == len(surface["triangles"]):
        triangle_materials = surface["triangle_material"].tolist()
    else:
        triangle_materials = triangle_roles
    materials = [
        material("BlackPaint", (0.006, 0.009, 0.013), 0.84, 0.13),
        material("AutomotiveGlass", (0.025, 0.055, 0.075), 0.15, 0.08, 0.56),
        material("TireRubber", (0.006, 0.006, 0.007), 0.0, 0.62),
        material("Interior", (0.025, 0.021, 0.019), 0.05, 0.5),
        material("Metal", (0.15, 0.16, 0.17), 0.8, 0.18),
        material("DarkTrim", (0.012, 0.014, 0.016), 0.05, 0.42),
        material("RearLamp", (0.22, 0.005, 0.003), 0.1, 0.16),
        material("ClearLamp", (0.68, 0.72, 0.76), 0.18, 0.12),
    ]
    for item in materials:
        mesh.materials.append(item)
    indices = {"paint": 0, "glass": 1, "tire": 2, "interior": 3, "metal": 4, "trim": 5, "lamp_red": 6, "lamp_clear": 7}
    for poly, (current_role, current_material) in zip(mesh.polygons, zip(triangle_roles, triangle_materials)):
        poly.use_smooth = True
        fallback = "glass" if current_role == "glass" else "tire" if current_role == "wheel" else "interior" if current_role == "interior" else "paint"
        poly.material_index = indices.get(current_material, indices[fallback])
    return obj


def scene_setup(width: int, height: int):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGB"
    scene.render.threads_mode = "FIXED"
    scene.render.threads = 2
    scene.view_settings.look = "AgX - Medium High Contrast"
    world = bpy.data.worlds.new("OvercastWorld")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (0.11, 0.14, 0.18, 1)
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.72
    scene.world = world
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, -4, -0.035))
    road = bpy.context.object
    road.name = "SharedWetRoad"
    road.data.materials.append(material("WetRoad", (0.028, 0.033, 0.039), 0.18, 0.22))
    # Fixed concrete barriers establish that every frame shares one world.
    concrete = material("Concrete", (0.29, 0.31, 0.32), 0.05, 0.5)
    for y in np.arange(-18, 58, 2.4):
        bpy.ops.mesh.primitive_cube_add(location=(-4.5, float(y), 0.42), scale=(0.24, 1.12, 0.42))
        bpy.context.object.data.materials.append(concrete)
    key_data = bpy.data.lights.new("CloudKey", "AREA")
    key_data.energy = 2600
    key_data.shape = "DISK"
    key_data.size = 8
    key = bpy.data.objects.new("CloudKey", key_data)
    bpy.context.collection.objects.link(key)
    key.location = (1.5, -3, 9)
    fill_data = bpy.data.lights.new("StreetFill", "AREA")
    fill_data.energy = 1700
    fill_data.size = 5
    fill = bpy.data.objects.new("StreetFill", fill_data)
    bpy.context.collection.objects.link(fill)
    fill.location = (5, -7, 3)
    sun_data = bpy.data.lights.new("FixedSun", "SUN")
    sun_data.energy = 2.2
    sun_data.angle = math.radians(18)
    sun = bpy.data.objects.new("FixedSun", sun_data)
    bpy.context.collection.objects.link(sun)
    sun.rotation_euler = (math.radians(28), math.radians(-18), math.radians(-32))
    camera_data = bpy.data.cameras.new("Camera")
    camera_data.lens = 52
    camera = bpy.data.objects.new("Camera", camera_data)
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    return scene, camera, key, fill


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("surface", type=Path, nargs="?", default=HERE / "outputs/nominal-surface.npz")
    parser.add_argument("--output", type=Path, default=HERE / "outputs/structure-preview.mp4")
    parser.add_argument("--frames", type=Path, default=ROOT / ".runtime/structure9/vehicle/frames")
    parser.add_argument("--width", type=int, default=960)
    parser.add_argument("--height", type=int, default=540)
    args = parser.parse_args()
    args.frames.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    surface = np.load(args.surface)
    vertices = np.asarray(surface["vertices"], np.float32)
    obj = build_mesh(surface)
    scene, camera, key, fill = scene_setup(args.width, args.height)
    centers = vertices.mean(axis=1)
    for frame, xyz in enumerate(vertices):
        obj.data.vertices.foreach_set("co", xyz.ravel())
        obj.data.update()
        center = centers[frame]
        # The road and sun remain in one world; two film lights track the car
        # so the roof contact remains readable across its 40 m travel.
        key.location = (center + np.array((4.0, -2.0, 8.0))).tolist()
        fill.location = (center + np.array((-5.5, -0.5, 4.2))).tolist()
        camera.location = (center + np.array((7.4, -9.8, 3.35))).tolist()
        look_at(camera, center + np.array((0.0, 0.0, 0.32)))
        scene.render.filepath = str((args.frames / f"{frame:03d}.png").resolve())
        bpy.ops.render.render(write_still=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-framerate", "24", "-i", str(args.frames / "%03d.png"), "-c:v", "libx264", "-preset", "fast", "-crf", "15", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(args.output)],
        check=True,
    )
    try:
        source = str(args.surface.resolve().relative_to(ROOT))
    except ValueError:
        source = str(args.surface)
    record = {"frames": len(vertices), "fps": 24, "resolution": [args.width, args.height], "source": source, "world": "one fixed road, barriers and lights; camera follows solved vehicle centroid"}
    args.output.with_suffix(".json").write_text(json.dumps(record, indent=2) + "\n")
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
