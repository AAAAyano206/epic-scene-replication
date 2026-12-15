"""Render a low-resolution integration preview of one real-data outskirts variant."""

from __future__ import annotations

import argparse
import importlib.util
import math
from pathlib import Path

import bpy
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]


def load_geography():
    path = Path(__file__).with_name("geography.py")
    spec = importlib.util.spec_from_file_location("harbor_geography", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def point_at(obj, target):
    obj.rotation_euler = (
        (Vector(target) - obj.location).to_track_quat("-Z", "Y").to_euler()
    )


def render(variant: str):
    geography = load_geography()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    geography.build(variant=variant)
    bpy.ops.mesh.primitive_plane_add(size=1500, location=(0, 0, -0.04))
    ground = bpy.context.object
    ground.name = "preview ground — not part of geography build"
    material = bpy.data.materials.new("preview-ground")
    material.diffuse_color = (0.065, 0.075, 0.083, 1.0)
    material.use_nodes = True
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (0.045, 0.052, 0.058, 1.0)
    shader.inputs["Roughness"].default_value = 0.38
    ground.data.materials.append(material)
    bpy.ops.object.camera_add(location=(0, -165, 24))
    camera = bpy.context.object
    camera.data.lens = 32
    point_at(camera, (0, 235, 20))
    bpy.context.scene.camera = camera
    bpy.ops.object.light_add(type="SUN", location=(0, -50, 160))
    sun = bpy.context.object
    sun.data.energy = 2.0
    sun.rotation_euler = (math.radians(35), math.radians(-25), math.radians(-25))
    world = bpy.data.worlds.new("preview sky")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs["Color"].default_value = (
        0.09,
        0.12,
        0.17,
        1.0,
    )
    world.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.35
    bpy.context.scene.world = world
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x = 960
    scene.render.resolution_y = 540
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(
        ROOT / ".runtime" / "harbor-map" / f"{variant}-geography-preview.png"
    )
    scene.render.film_transparent = False
    bpy.ops.render.render(write_still=True)
    print(scene.render.filepath)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("variant", choices=("harbor", "market"))
    render(parser.parse_args().variant)
