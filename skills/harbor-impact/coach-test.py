"""Focused contract checks for the professional coach adapter."""

from __future__ import annotations

import math

import bpy
from mathutils import Vector

import coach


def world_bounds(obj: bpy.types.Object) -> tuple[Vector, Vector]:
    points = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
    return (
        Vector(tuple(min(point[index] for point in points) for index in range(3))),
        Vector(tuple(max(point[index] for point in points) for index in range(3))),
    )


def main() -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sentinel = bpy.data.objects.new("contract sentinel", None)
    bpy.context.collection.objects.link(sentinel)
    # Simulate the name collisions created when the two professional cars have
    # already been imported into the same scene.
    decoys = []
    for source_name in ("wheel_FL", "wheel_FR", "wheel_RL", "wheel_RR"):
        decoy = bpy.data.objects.new(source_name, None)
        decoy["do_not_touch"] = True
        bpy.context.collection.objects.link(decoy)
        decoys.append(decoy)
    existing_paint = bpy.data.materials.new("paint_body")
    existing_paint["do_not_touch"] = True
    bus = coach.make()
    assert bpy.data.objects.get("contract sentinel") is sentinel, (
        "make reset the caller's scene"
    )
    assert bus.name == "Drive.bus"
    assert bus["asset_license"] == "CC0-1.0"
    assert bus["vehicle_detail"] == "tevy-cc0-lod0-professional"
    assert all(decoy.get("do_not_touch") for decoy in decoys)
    assert existing_paint.get("do_not_touch")
    assert bus.rotation_mode == "XYZ"
    assert math.isclose(bus.rotation_euler.z, math.pi, abs_tol=1e-6)
    wheels = [child for child in bus.children if child.get("vehicle_wheel")]
    assert len(wheels) == 4
    for wheel in wheels:
        assert wheel.parent is bus
        assert wheel["axle_axis"] == "local-X"
        assert math.isclose(wheel["wheel_radius"], 0.49, abs_tol=1e-9)
        meshes = [child for child in wheel.children if child.type == "MESH"]
        assert len(meshes) == 1
        low, high = world_bounds(meshes[0])
        diameter_y = high.y - low.y
        diameter_z = high.z - low.z
        assert abs(diameter_y - 0.98) < 0.005, (wheel.name, diameter_y)
        assert abs(diameter_z - 0.98) < 0.005, (wheel.name, diameter_z)
    windscreen = next(
        obj for obj in bus.children if obj.name.startswith("glass_windscreen")
    )
    rear = next(obj for obj in bus.children if obj.name.startswith("glass_rear"))
    assert windscreen.matrix_world.translation.y > rear.matrix_world.translation.y
    body = next(obj for obj in bus.children if obj.name.startswith("body"))
    low, high = world_bounds(body)
    dimensions = high - low
    assert abs(dimensions.x - 2.5) < 0.005
    assert abs(dimensions.y - 10.5) < 0.04
    assert high.z <= 3.151
    assert low.z >= -0.004
    print(
        {
            "root": bus.name,
            "license": bus["asset_license"],
            "body_dimensions_m": [round(value, 4) for value in dimensions],
            "wheels": len(wheels),
            "sentinel_preserved": True,
            "front_is_positive_y": True,
        }
    )


if __name__ == "__main__":
    main()
