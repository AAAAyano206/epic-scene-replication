"""Build, audit and render a small turntable sheet for coach.py."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import bpy
from mathutils import Vector

import coach


ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / ".runtime" / "impact"
RESEARCH = ROOT / "research" / "2026-12-14-harbor-impact"


def point(camera: bpy.types.Object, target: tuple[float, float, float]) -> None:
    camera.rotation_euler = (
        (Vector(target) - camera.location).to_track_quat("-Z", "Y").to_euler()
    )


def setup() -> bpy.types.Object:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 720
    scene.render.resolution_y = 480
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.film_transparent = False
    scene.world = bpy.data.worlds.new("coach preview world")
    scene.world.color = (0.020, 0.026, 0.036)
    bpy.ops.mesh.primitive_plane_add(size=36)
    floor = bpy.context.object
    floor.name = "preview wet floor"
    material = bpy.data.materials.new("preview asphalt")
    material.diffuse_color = (0.018, 0.022, 0.028, 1)
    material.use_nodes = True
    shader = material.node_tree.nodes["Principled BSDF"]
    shader.inputs["Base Color"].default_value = (0.018, 0.022, 0.028, 1)
    shader.inputs["Roughness"].default_value = 0.20
    floor.data.materials.append(material)
    bpy.ops.object.light_add(type="AREA", location=(-5.5, 5.5, 8.0))
    bpy.context.object.data.energy = 1500
    bpy.context.object.data.shape = "DISK"
    bpy.context.object.data.size = 5
    bpy.ops.object.light_add(type="AREA", location=(6, -2, 4.5))
    bpy.context.object.data.energy = 1050
    bpy.context.object.data.color = (0.30, 0.52, 1.0)
    bpy.context.object.data.size = 4
    bpy.ops.object.light_add(type="AREA", location=(0, -7, 3.0))
    bpy.context.object.data.energy = 850
    bpy.context.object.data.color = (1.0, 0.23, 0.08)
    bpy.context.object.data.size = 3
    return coach.make()


def render_views() -> dict[str, str]:
    scene = bpy.context.scene
    camera_data = bpy.data.cameras.new("coach preview camera")
    camera_data.lens = 64
    camera = bpy.data.objects.new("coach preview camera", camera_data)
    bpy.context.collection.objects.link(camera)
    scene.camera = camera
    views = {
        "front": ((8.4, 14.7, 4.5), (0, 0.2, 1.45)),
        "rear": ((-8.2, -14.8, 4.4), (0, -0.2, 1.45)),
        "doors": ((10.8, 6.5, 3.8), (0, 0.0, 1.42)),
        "interior": ((-10.8, -5.8, 3.6), (0, 0.0, 1.42)),
    }
    hashes: dict[str, str] = {}
    for label, (location, target) in views.items():
        camera.location = location
        point(camera, target)
        output = RESEARCH / "shots" / f"coach-{label}.png"
        output.parent.mkdir(parents=True, exist_ok=True)
        scene.render.filepath = str(output)
        bpy.ops.render.render(write_still=True)
        hashes[label] = hashlib.sha256(output.read_bytes()).hexdigest()
    return hashes


def main() -> None:
    start = time.monotonic()
    root = setup()
    wheels = [obj for obj in root.children if obj.get("vehicle_wheel")]
    if len(wheels) != 4:
        raise AssertionError(f"expected four direct wheel pivots, got {len(wheels)}")
    for wheel in wheels:
        if abs(wheel.get("wheel_radius", 0) - coach.WHEEL_RADIUS) > 1e-9:
            raise AssertionError(f"bad wheel radius on {wheel.name}")
    # Full descendant bounds include mirrors and project-specific route boards.
    corners = [
        obj.matrix_world @ Vector(corner)
        for obj in root.children_recursive
        if obj.type == "MESH"
        for corner in obj.bound_box
    ]
    bounds = {
        "x": [min(v.x for v in corners), max(v.x for v in corners)],
        "y": [min(v.y for v in corners), max(v.y for v in corners)],
        "z": [min(v.z for v in corners), max(v.z for v in corners)],
    }
    hashes = render_views()
    blend = RUNTIME / "coach-preview.blend"
    blend.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(blend), compress=True)
    log = {
        "question": "Can a licensed professional bus preserve the established traffic interface and hold up in close views?",
        "answer": "yes for asset/interface inspection; motion and crash integration remain separate",
        "source": root["asset_source"],
        "source_sha256": root["asset_source_sha256"],
        "converted_glb_sha256": hashlib.sha256(
            coach._CITY_BUS.read_bytes()
        ).hexdigest(),
        "license": root["asset_license"],
        "blender": bpy.app.version_string,
        "root": root.name,
        "package_m": {
            "length": coach.LENGTH,
            "width": coach.WIDTH,
            "height": coach.HEIGHT,
        },
        "shell_bounds_m": bounds,
        "objects": len(root.children_recursive),
        "meshes": len(
            {obj.data for obj in root.children_recursive if obj.type == "MESH"}
        ),
        "polygons": sum(
            len(obj.data.polygons)
            for obj in root.children_recursive
            if obj.type == "MESH"
        ),
        "wheel_pivots": [
            {
                "name": wheel.name,
                "radius": wheel["wheel_radius"],
                "location": list(wheel.location),
            }
            for wheel in wheels
        ],
        "view_sha256": hashes,
        "blend": str(blend),
        "blend_sha256": hashlib.sha256(blend.read_bytes()).hexdigest(),
        "seconds": time.monotonic() - start,
        "renderer": "Blender Eevee preview, 720x480, 4 stills",
        "generation_calls": 0,
        "known_limits": [
            "generic professional asset rather than OEM CAD",
            "no passengers",
            "not yet tested in rigid-body impact",
        ],
    }
    log_path = RESEARCH / "logs" / "coach-audit.json"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(log, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
