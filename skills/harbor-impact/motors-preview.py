"""Build a two-car acceptance render and machine-readable geometry report."""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bpy
from mathutils import Vector

import motors


ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / ".runtime" / "impact"
SHOTS = ROOT / "research" / "2026-12-14-harbor-impact" / "shots"
LOGS = ROOT / "research" / "2026-12-14-harbor-impact" / "logs"


def look_at(obj: bpy.types.Object, point: tuple[float, float, float]) -> None:
    obj.rotation_euler = (
        (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()
    )


def simple_material(name: str, color, roughness: float, metallic: float = 0.0):
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = roughness
    shader.inputs["Metallic"].default_value = metallic
    return material


def bounds(root: bpy.types.Object):
    to_local = root.matrix_world.inverted()
    points = [
        to_local @ obj.matrix_world @ Vector(corner)
        for obj in root.children_recursive
        if obj.type == "MESH"
        for corner in obj.bound_box
    ]
    low = [min(point[axis] for point in points) for axis in range(3)]
    high = [max(point[axis] for point in points) for axis in range(3)]
    return low, high


def main() -> None:
    started = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1280
    scene.render.resolution_y = 720
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.35

    silver = motors.make("silver")
    black = motors.make("black")
    silver.location = (-1.45, 0.35, 0.0)
    silver.rotation_euler[2] = math.radians(-11)
    black.location = (1.62, 1.40, 0.0)
    black.rotation_euler[2] = math.radians(12)

    road = simple_material("preview.wet-road", (0.014, 0.019, 0.026, 1), 0.11)
    backdrop = simple_material("preview.wall", (0.045, 0.055, 0.074, 1), 0.46)
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 1, -0.015))
    bpy.context.object.data.materials.append(road)
    bpy.ops.mesh.primitive_plane_add(
        size=24, location=(0, -5.0, 4.5), rotation=(math.pi / 2, 0, 0)
    )
    wall = bpy.context.object
    wall.data.materials.append(backdrop)

    lights = (
        ((-4.5, 4.0, 7.5), 1550, 5.0, (0.74, 0.85, 1.0)),
        ((6.0, 1.0, 5.0), 1150, 4.0, (1.0, 0.67, 0.44)),
        ((0.0, -5.0, 4.0), 900, 3.0, (0.52, 0.66, 1.0)),
    )
    for index, (location, energy, size, color) in enumerate(lights):
        bpy.ops.object.light_add(type="AREA", location=location)
        light = bpy.context.object
        light.name = f"preview.light.{index}"
        light.data.energy = energy
        light.data.shape = "DISK"
        light.data.size = size
        light.data.color = color
        look_at(light, (0, 0.7, 0.8))

    world = bpy.data.worlds.new("preview.world")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (
        0.009,
        0.014,
        0.026,
        1,
    )
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.2
    scene.world = world

    bpy.ops.object.camera_add(location=(7.5, 10.8, 3.8))
    camera = bpy.context.object
    camera.data.lens = 54
    camera.data.sensor_width = 36
    look_at(camera, (0.05, 0.6, 0.75))
    scene.camera = camera

    RUNTIME.mkdir(parents=True, exist_ok=True)
    SHOTS.mkdir(parents=True, exist_ok=True)
    LOGS.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(SHOTS / "motors-acceptance.png")
    bpy.ops.wm.save_as_mainfile(
        filepath=str(RUNTIME / "motors-acceptance.blend"), compress=True
    )
    bpy.ops.render.render(write_still=True)
    wall.location.y = 7.0
    camera.location = (-7.5, -10.8, 3.55)
    look_at(camera, (0.05, 0.55, 0.77))
    scene.render.filepath = str(SHOTS / "motors-acceptance-rear.png")
    bpy.ops.render.render(write_still=True)

    report = {
        "seconds": round(time.time() - started, 3),
        "renderer": scene.render.engine,
        "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "shots": ["motors-acceptance.png", "motors-acceptance-rear.png"],
        "vehicles": {},
    }
    for kind, root in (("black", black), ("silver", silver)):
        low, high = bounds(root)
        report["vehicles"][kind] = {
            "root": root.name,
            "source": root["asset_source"],
            "source_sha256": root["asset_source_sha256"],
            "license": root["asset_license"],
            "objects": 1 + len(root.children_recursive),
            "triangles": sum(
                sum(max(len(poly.vertices) - 2, 0) for poly in obj.data.polygons)
                for obj in root.children_recursive
                if obj.type == "MESH"
            ),
            "dimensions_m": [round(high[i] - low[i], 5) for i in range(3)],
            "minimum_z_m": round(low[2], 6),
            "wheel_count": len(motors.wheel_objects(root)),
            "wheel_radius_m": round(root["wheel_radius_m"], 5),
            "deformable_meshes": sum(
                bool(obj.get("deformable_body")) for obj in root.children_recursive
            ),
        }
    (LOGS / "motors-acceptance.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
