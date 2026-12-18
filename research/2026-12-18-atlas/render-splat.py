#!/usr/bin/env python3
"""Render an Atlas SPZ with the exact Switchyard cameras in Blender 5.3.

Blender 5.3 is required because it is the first release with native Gaussian
splat import and rendering.  Run this file through Blender, for example::

    Blender -b --factory-startup --python render-splat.py -- \
      --spz scene.spz --output .runtime/atlas-splat/render

The main camera sequence is written as ``0000.png`` through ``0095.png``.
The held-out witness sequence is kept in ``held-out-witness/`` and is never
used to construct the Atlas world.  Every color frame has a matching grayscale
alpha image below an ``alpha/`` directory.
"""

from __future__ import annotations

import argparse
import json
import math
import struct
import sys
import zlib
from pathlib import Path

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[1]
DEFAULT_CAMERAS = REPOSITORY / ".runtime" / "atlas-depth" / "cameras.json"
DEFAULT_WITNESS = (
    REPOSITORY / ".runtime" / "atlas-depth" / "held-out-witness-cameras.json"
)
WIDTH, HEIGHT = 1280, 720
EXPECTED_FRAMES = 96

# Atlas uses a Y-up world.  Blender uses Z-up.  Both poses use local RUB
# camera axes, so only the world basis changes.
BLENDER_FROM_ATLAS = Matrix(
    (
        (1.0, 0.0, 0.0),
        (0.0, 0.0, -1.0),
        (0.0, 1.0, 0.0),
    )
)


def parse_arguments() -> argparse.Namespace:
    arguments = sys.argv[sys.argv.index("--") + 1 :] if "--" in sys.argv else []
    parser = argparse.ArgumentParser()
    parser.add_argument("--spz", type=Path)
    parser.add_argument("--cameras", type=Path, default=DEFAULT_CAMERAS)
    parser.add_argument("--witness-cameras", type=Path, default=DEFAULT_WITNESS)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--main-only", action="store_true")
    parser.add_argument("--self-test", action="store_true")
    options = parser.parse_args(arguments)
    if not options.self_test and options.spz is None:
        parser.error("--spz is required unless --self-test is used")
    return options


def rgba_from_render(path: Path) -> np.ndarray:
    """Return a saved render as top-down float RGBA."""
    result = bpy.data.images.load(str(path), check_existing=False)
    if result is None or tuple(result.size[:]) != (WIDTH, HEIGHT):
        size = None if result is None else tuple(result.size[:])
        raise RuntimeError(
            f"Render Result does not have the required 1280x720 grid: {size}"
        )
    try:
        rgba = np.empty((HEIGHT, WIDTH, 4), dtype=np.float32)
        result.pixels.foreach_get(rgba.ravel())
        return np.flipud(rgba)
    finally:
        bpy.data.images.remove(result)


def write_gray_png(path: Path, values: np.ndarray) -> None:
    """Write one 8-bit grayscale PNG without an external image dependency."""
    if values.dtype != np.uint8 or values.shape != (HEIGHT, WIDTH):
        raise ValueError(f"invalid alpha image: {values.shape} {values.dtype}")
    payload = b"".join(b"\0" + row.tobytes() for row in values)

    def chunk(kind: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + kind
            + data
            + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)
        )

    path.parent.mkdir(parents=True, exist_ok=True)
    header = struct.pack(">IIBBBBB", WIDTH, HEIGHT, 8, 0, 0, 0, 0)
    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(payload, 6))
        + chunk(b"IEND", b"")
    )


def configure_scene() -> tuple[bpy.types.Scene, bpy.types.Object]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE"
    scene.eevee.taa_render_samples = 4
    scene.render.resolution_x = WIDTH
    scene.render.resolution_y = HEIGHT
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = True
    scene.render.use_file_extension = True
    scene.render.fps = 24
    scene.display_settings.display_device = "sRGB"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0

    camera_data = bpy.data.cameras.new("Atlas 1280x720 camera")
    camera_data.sensor_fit = "HORIZONTAL"
    camera_data.sensor_width = 36.0
    camera_data.clip_start = 0.02
    camera_data.clip_end = 5000.0
    camera = bpy.data.objects.new("Atlas camera", camera_data)
    scene.collection.objects.link(camera)
    scene.camera = camera
    return scene, camera


def atlas_pose(camera: bpy.types.Object, record: dict) -> None:
    intrinsics = record["intrinsics"]
    if (intrinsics["width"], intrinsics["height"]) != (WIDTH, HEIGHT):
        raise ValueError("Atlas camera must use the 1280x720 grid")
    if not (
        math.isclose(intrinsics["cx"], WIDTH / 2, abs_tol=1e-5)
        and math.isclose(intrinsics["cy"], HEIGHT / 2, abs_tol=1e-5)
    ):
        raise ValueError("This renderer requires a centered principal point")

    extrinsics = record["extrinsics"]
    if extrinsics["coordinateSystem"] != "rub":
        raise ValueError("Atlas camera pose must use local RUB axes")
    position = BLENDER_FROM_ATLAS @ Vector(extrinsics["position"])
    x, y, z, w = extrinsics["quaternion"]
    atlas_rotation = Quaternion((w, x, y, z)).to_matrix()
    blender_rotation = BLENDER_FROM_ATLAS @ atlas_rotation
    camera.location = position
    camera.rotation_mode = "QUATERNION"
    camera.rotation_quaternion = blender_rotation.to_quaternion()
    camera.data.lens = float(intrinsics["fx"]) * camera.data.sensor_width / WIDTH
    if not math.isclose(intrinsics["fx"], intrinsics["fy"], rel_tol=1e-6):
        raise ValueError("This renderer requires square camera pixels")


def camera_records(path: Path, role: str) -> list[dict]:
    document = json.loads(path.read_text(encoding="utf-8"))
    frames = document["frames"]
    if len(frames) != EXPECTED_FRAMES:
        raise ValueError(f"{role} needs {EXPECTED_FRAMES} cameras, got {len(frames)}")
    source_frames = [item["sourceFrame"] for item in frames]
    if source_frames != list(range(1224, 1320)):
        raise ValueError(f"{role} camera clocks do not cover frames 1224..1319")
    return [item["camera"] for item in frames]


def import_spz(path: Path) -> bpy.types.Object:
    path = path.resolve()
    if not path.is_file() or path.suffix.lower() != ".spz":
        raise FileNotFoundError(path)
    before = set(bpy.data.objects)
    result = bpy.ops.wm.spz_import(filepath=str(path))
    if "FINISHED" not in result:
        raise RuntimeError(f"Blender did not import {path}")
    imported = [item for item in bpy.data.objects if item not in before]
    point_clouds = [item for item in imported if item.type == "POINTCLOUD"]
    if len(point_clouds) != 1 or point_clouds[0].data.type != "GAUSSIAN_SPLAT":
        raise RuntimeError("SPZ import did not create one Gaussian splat point cloud")
    # Blender's SPZ importer converts the file's default RUB/Y-up convention
    # to Blender Z-up.  The object itself must therefore remain untransformed.
    splat = point_clouds[0]
    if not splat.matrix_world.is_identity:
        raise RuntimeError("Unexpected extra transform on imported SPZ")
    return splat


def render_cameras(
    scene: bpy.types.Scene,
    camera: bpy.types.Object,
    records: list[dict],
    destination: Path,
) -> None:
    destination.mkdir(parents=True, exist_ok=True)
    (destination / "alpha").mkdir(exist_ok=True)
    for index, record in enumerate(records):
        atlas_pose(camera, record)
        scene.frame_set(index)
        color_path = destination / f"{index:04d}.png"
        scene.render.filepath = str(color_path)
        bpy.context.view_layer.update()
        bpy.ops.render.render(write_still=True)
        rgba = rgba_from_render(color_path)
        alpha = np.rint(np.clip(rgba[..., 3], 0.0, 1.0) * 255.0).astype(np.uint8)
        if not np.any(alpha):
            raise RuntimeError(f"empty splat render at camera {index}")
        write_gray_png(destination / "alpha" / f"{index:04d}.png", alpha)


def build_test_splat(atlas_point: Vector) -> bpy.types.Object:
    """Build a controlled splat without relying on an external test asset."""
    bpy.ops.object.pointcloud_random_add()
    splat = bpy.context.object
    cloud = splat.data
    cloud.type = "GAUSSIAN_SPLAT"
    count = len(cloud.points)
    blender_point = BLENDER_FROM_ATLAS @ atlas_point
    cloud.points.foreach_set("co", list(blender_point) * count)
    scale = cloud.attributes.new("scale", "FLOAT_VECTOR", "POINT")
    rotation = cloud.attributes.new("rotation", "QUATERNION", "POINT")
    radiance = cloud.attributes.new("radiance:base", "FLOAT_COLOR", "POINT")
    scale.data.foreach_set("vector", [0.14, 0.14, 0.14] * count)
    rotation.data.foreach_set("value", [1.0, 0.0, 0.0, 0.0] * count)
    radiance.data.foreach_set("color", [3.0, 0.15, 0.05, 0.95] * count)
    return splat


def self_test(output: Path) -> None:
    scene, camera = configure_scene()
    point = Vector((1.0, 0.5, -5.0))
    build_test_splat(point)
    fx = 640.0
    test_camera = {
        "intrinsics": {
            "width": WIDTH,
            "height": HEIGHT,
            "fx": fx,
            "fy": fx,
            "cx": WIDTH / 2,
            "cy": HEIGHT / 2,
        },
        "extrinsics": {
            "position": [0.0, 0.0, 0.0],
            "quaternion": [0.0, 0.0, 0.0, 1.0],
            "coordinateSystem": "rub",
        },
    }
    atlas_pose(camera, test_camera)
    output.mkdir(parents=True, exist_ok=True)
    scene.render.filepath = str(output / "projection-test.png")
    bpy.ops.render.render(write_still=True)
    rgba = rgba_from_render(output / "projection-test.png")
    alpha = np.clip(rgba[..., 3], 0.0, 1.0)
    yy, xx = np.indices(alpha.shape)
    weight = float(alpha.sum())
    measured = [float((xx * alpha).sum() / weight), float((yy * alpha).sum() / weight)]
    expected = [
        WIDTH / 2 + fx * point.x / -point.z,
        HEIGHT / 2 - fx * point.y / -point.z,
    ]
    error = math.dist(measured, expected)
    if weight <= 0 or error > 2.0:
        raise RuntimeError(f"camera projection error {error:.3f}px")
    write_gray_png(
        output / "projection-test-alpha.png",
        np.rint(alpha * 255.0).astype(np.uint8),
    )
    (output / "projection-test.json").write_text(
        json.dumps(
            {
                "status": "pass",
                "blender": bpy.app.version_string,
                "engine": scene.render.engine,
                "atlasPoint": list(point),
                "expectedPixel": expected,
                "measuredPixel": measured,
                "errorPixels": error,
                "alphaSum": weight,
                "worldConversion": "Atlas (x,y,z) to Blender (x,-z,y)",
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )


def main() -> None:
    options = parse_arguments()
    output = options.output.resolve()
    if options.self_test:
        self_test(output)
        return
    if bpy.app.version < (5, 3, 0):
        raise RuntimeError("Blender 5.3 or newer is required for native SPZ rendering")
    scene, camera = configure_scene()
    import_spz(options.spz)
    render_cameras(scene, camera, camera_records(options.cameras, "main"), output)
    if not options.main_only:
        render_cameras(
            scene,
            camera,
            camera_records(options.witness_cameras, "held-out witness"),
            output / "held-out-witness",
        )


if __name__ == "__main__":
    main()
