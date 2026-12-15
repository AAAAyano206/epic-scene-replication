"""Build and render a small acceptance scene for :mod:`vehicles`.

Run from the repository root with ``.runtime/gl/bin/python``.  The script has no
network access and exits after writing a PNG, a blend file, and a JSON report.
"""

from __future__ import annotations

import json
import math
import time
from pathlib import Path

import bpy
import vehicles
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / ".runtime" / "harbor-vehicles"


def look_at(obj: bpy.types.Object, point: tuple[float, float, float]) -> None:
    obj.rotation_euler = (
        (Vector(point) - obj.location).to_track_quat("-Z", "Y").to_euler()
    )


def simple_material(
    name: str, color: tuple[float, float, float, float], roughness: float
) -> bpy.types.Material:
    material = bpy.data.materials.new(name)
    material.use_nodes = True
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = color
    shader.inputs["Roughness"].default_value = roughness
    return material


def main() -> None:
    started = time.time()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 1200
    scene.render.resolution_y = 675
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.render.image_settings.color_mode = "RGBA"
    scene.view_settings.look = "AgX - Medium High Contrast"
    scene.view_settings.exposure = -0.7

    road = simple_material("preview.wet-asphalt", (0.015, 0.021, 0.027, 1.0), 0.13)
    marking = simple_material("preview.road-paint", (0.65, 0.61, 0.43, 1.0), 0.32)
    wall = simple_material("preview.wall", (0.12, 0.09, 0.07, 1.0), 0.62)
    bpy.ops.mesh.primitive_plane_add(size=80, location=(0, 3, -0.018))
    bpy.context.object.data.materials.append(road)
    for x in (-3.2, 3.2):
        bpy.ops.mesh.primitive_cube_add(
            location=(x, 3, 0.006), scale=(0.045, 22, 0.009)
        )
        bpy.context.object.data.materials.append(marking)
    for x in (-15.0, 15.0):
        bpy.ops.mesh.primitive_cube_add(location=(x, 7, 3.0), scale=(2.6, 20, 3.0))
        bpy.context.object.data.materials.append(wall)

    red = vehicles.make("sport", "B51222", "preview-red-sport", True)
    silver = vehicles.make("sedan", "B5BCC6", "preview-silver-sedan", True)
    suv = vehicles.make("suv", "111820", "preview-dark-suv", True)
    bus = vehicles.make("bus", "176D89", "preview-city-bus", True)
    # Every vehicle has travelled exactly 32.48 m at the acceptance frame.
    # Facing the camera exposes the corrected lamps, glass, grille and plates.
    placements = (
        (red, -2.8, 1.4, -4.0),
        (silver, 0.3, 3.2, 2.0),
        (suv, 3.45, 5.6, 5.0),
        (bus, -6.7, 13.5, -2.0),
    )
    for vehicle, x, final_y, offset in placements:
        heading = math.pi + math.radians(offset)
        vehicles.keyframe_path(
            vehicle,
            [(1, (x, final_y + 32.48, 0.0), heading), (48, (x, final_y, 0.0), heading)],
            interpolation="LINEAR",
        )
    scene.frame_set(48)

    bpy.ops.object.light_add(type="AREA", location=(-5.5, -7.0, 9.0))
    key = bpy.context.object
    key.name = "preview.key"
    key.data.energy = 1100
    key.data.shape = "DISK"
    key.data.size = 7.0
    key.data.color = (1.0, 0.78, 0.59)
    look_at(key, (0, 3, 0.5))
    bpy.ops.object.light_add(type="AREA", location=(7.0, 2.0, 5.5))
    fill = bpy.context.object
    fill.name = "preview.fill"
    fill.data.energy = 700
    fill.data.size = 5.0
    fill.data.color = (0.45, 0.64, 1.0)
    look_at(fill, (0, 4, 0.7))
    bpy.ops.object.light_add(type="AREA", location=(0.0, 19.0, 8.5))
    rim = bpy.context.object
    rim.name = "preview.rim"
    rim.data.energy = 900
    rim.data.size = 6.0
    rim.data.color = (0.75, 0.86, 1.0)
    look_at(rim, (0, 5, 0.7))

    world = bpy.data.worlds.new("preview.world")
    scene.world = world
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (
        0.017,
        0.028,
        0.052,
        1.0,
    )
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.32

    bpy.ops.object.camera_add(location=(11.8, -16.8, 6.0))
    camera = bpy.context.object
    camera.data.lens = 52
    camera.data.sensor_width = 36
    look_at(camera, (0.0, 4.1, 0.95))
    scene.camera = camera

    OUTPUT.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(OUTPUT / "vehicle-preview.png")
    bpy.ops.wm.save_as_mainfile(filepath=str(OUTPUT / "vehicle-preview.blend"))
    bpy.ops.render.render(write_still=True)
    report = {
        "seconds": round(time.time() - started, 3),
        "renderer": scene.render.engine,
        "resolution": [scene.render.resolution_x, scene.render.resolution_y],
        "vehicles": [red.name, silver.name, suv.name, bus.name],
        "acceptance_frame": 48,
        "travel_m": 32.48,
        "asset": red.get("asset_source"),
        "asset_license": red.get("asset_license"),
    }
    (OUTPUT / "vehicle-preview.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )


if __name__ == "__main__":
    main()
