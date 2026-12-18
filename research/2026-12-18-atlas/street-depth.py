"""Export the Switchyard 51--55 s empty-street Atlas inputs.

Run this with the repository's bpy Python::

    .runtime/gl/bin/python research/2026-12-18-atlas/street-depth.py

The scene is the complete deterministic ``street.build()`` environment. Moving
vehicles, the vault, cables, people installed outside the street module, and
breakable debris are intentionally absent. Blender's Z pass is planar optical-
axis depth and is encoded in the inverted-log PNG representation Atlas accepts.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from pathlib import Path

import bpy

os.environ.setdefault("OPENCV_IO_ENABLE_OPENEXR", "1")
import cv2
import numpy as np
from mathutils import Matrix, Quaternion, Vector

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[1]
SWITCHYARD = REPOSITORY / "research" / "2026-12-17-switchyard"
sys.path.insert(0, str(SWITCHYARD))

from camera.path import camera
from street import street

WIDTH, HEIGHT = 1280, 720
SOURCE_WIDTH, SOURCE_HEIGHT = 1344, 588
FPS = 24
FIRST_FRAME, LAST_FRAME = 1224, 1319
Z_MIN, Z_MAX = 0.25, 1200.0
SKY_CUTOFF = 1150.0
ATLAS_FROM_BLENDER = np.array(((1.0, 0.0, 0.0), (0.0, 0.0, 1.0), (0.0, -1.0, 0.0)))

BUILDING_OBJECTS = {
    "varied architectural building shells",
    "office and apartment glazing",
    "ground floor shop glazing",
    "roof edges and mechanical rooms",
    "muted fabric shop awnings",
    "abstract shop sign boxes",
    "rooftop parapets ducts and HVAC",
    "rooftop water tanks",
    "roofline billboard panels",
    "shopfront piers lintels and doors",
}


def actual_events() -> list:
    """Match the inputs passed to camera.path.camera by stage/capture.py."""
    raw = json.loads((SWITCHYARD / "physics" / "events.json").read_text())
    events = list(raw.get("events", [])) if isinstance(raw, dict) else list(raw)
    street_events = json.loads((SWITCHYARD / "impact" / "events.json").read_text())
    events.extend(
        (item["t"], 10500.0)
        for item in street_events
        if item["count"] >= 8 or item["name"] == "gate" and item["count"] > 10
    )
    return events


def blender_rotation(
    eye: np.ndarray, aim: np.ndarray, roll_degrees: float
) -> np.ndarray:
    """Camera-to-world rotation with right, up, back columns."""
    forward = np.asarray(aim, dtype=float) - np.asarray(eye, dtype=float)
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, (0.0, 0.0, 1.0))
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    angle = math.radians(float(roll_degrees))
    cosine, sine = math.cos(angle), math.sin(angle)
    return np.column_stack(
        (cosine * right + sine * up, cosine * up - sine * right, -forward)
    )


def quaternion_xyzw(rotation: np.ndarray) -> list[float]:
    quaternion = Matrix(rotation.tolist()).to_quaternion()
    quaternion.normalize()
    return [
        round(float(quaternion.x), 9),
        round(float(quaternion.y), 9),
        round(float(quaternion.z), 9),
        round(float(quaternion.w), 9),
    ]


def camera_record(frame: int, rig: tuple, role: str) -> dict:
    eye, aim, lens, roll = rig
    blender_r = blender_rotation(eye, aim, roll)
    atlas_eye = ATLAS_FROM_BLENDER @ np.asarray(eye, dtype=float)
    atlas_r = ATLAS_FROM_BLENDER @ blender_r
    fx = fy = float(lens) * WIDTH / 36.0
    transform = np.eye(4)
    transform[:3, :3], transform[:3, 3] = atlas_r, atlas_eye
    return {
        "sourceFrame": frame,
        "second": round(frame / FPS, 9),
        "role": role,
        "camera": {
            "extrinsics": {
                "position": atlas_eye.round(9).tolist(),
                "quaternion": quaternion_xyzw(atlas_r),
                "coordinateSystem": "rub",
            },
            "intrinsics": {
                "width": WIDTH,
                "height": HEIGHT,
                "fx": round(fx, 9),
                "fy": round(fy, 9),
                "cx": WIDTH / 2,
                "cy": HEIGHT / 2,
            },
        },
        "cameraToWorld": transform.round(9).tolist(),
        "sourceNegative": {
            "width": SOURCE_WIDTH,
            "height": SOURCE_HEIGHT,
            "sensorWidthMm": 36.0,
            "lensMm": round(float(lens), 9),
            "rollDegrees": round(float(roll), 9),
        },
    }


def configure_scene(output: Path) -> tuple[bpy.types.Scene, bpy.types.Object]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_EEVEE_NEXT"
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    scene.render.resolution_percentage = 100
    scene.eevee.taa_render_samples = 1
    scene.render.film_transparent = False
    scene.render.image_settings.file_format = "PNG"
    scene.render.fps = FPS
    scene.render.use_file_extension = True
    scene.render.filepath = str(output / "discard.png")
    scene.render.use_compositing = True
    scene.render.use_sequencer = False
    scene.view_layers[0].use_pass_z = True

    world = bpy.data.worlds.new("Atlas empty sky")
    world.use_nodes = True
    world.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 0)
    world.node_tree.nodes["Background"].inputs[1].default_value = 0.0
    scene.world = world

    camera_data = bpy.data.cameras.new("Atlas 36 mm negative")
    camera_data.sensor_width = 36.0
    camera_data.sensor_fit = "HORIZONTAL"
    camera_data.clip_start = 0.05
    camera_data.clip_end = Z_MAX
    camera_object = bpy.data.objects.new("Camera", camera_data)
    scene.collection.objects.link(camera_object)
    scene.camera = camera_object

    street.build()

    def flat_material(name: str, value: float) -> bpy.types.Material:
        material = bpy.data.materials.new(name)
        material.use_nodes = True
        nodes = material.node_tree.nodes
        nodes.clear()
        emission = nodes.new("ShaderNodeEmission")
        emission.inputs["Color"].default_value = (value, value, value, 1.0)
        emission.inputs["Strength"].default_value = 1.0
        output = nodes.new("ShaderNodeOutputMaterial")
        material.node_tree.links.new(emission.outputs[0], output.inputs[0])
        return material

    building_material = flat_material("Atlas visible building", 1.0)
    preserve_material = flat_material("Atlas preserve foreground", 0.0)
    for item in bpy.data.objects:
        if item.type != "MESH":
            continue
        item.data.materials.clear()
        item.data.materials.append(
            building_material if item.name in BUILDING_OBJECTS else preserve_material
        )

    scene.use_nodes = True
    nodes = scene.node_tree.nodes
    nodes.clear()
    links = scene.node_tree.links
    layers = nodes.new("CompositorNodeRLayers")

    depth = nodes.new("CompositorNodeOutputFile")
    depth.name = "Raw radial depth"
    depth.base_path = str(output / "raw-depth")
    depth.format.file_format = "OPEN_EXR"
    depth.format.color_mode = "BW"
    depth.format.color_depth = "32"
    depth.file_slots[0].path = "z######"
    depth_output = next(item for item in layers.outputs if item.name == "Depth")
    links.new(depth_output, depth.inputs[0])

    mask = nodes.new("CompositorNodeOutputFile")
    mask.name = "Visible building mask"
    mask.base_path = str(output / "raw-mask")
    mask.format.file_format = "PNG"
    mask.format.color_mode = "BW"
    mask.format.color_depth = "8"
    mask.file_slots[0].path = "m######"
    links.new(layers.outputs["Image"], mask.inputs[0])

    composite = nodes.new("CompositorNodeComposite")
    links.new(layers.outputs["Image"], composite.inputs[0])
    return scene, camera_object


def set_blender_camera(camera_object: bpy.types.Object, rig: tuple) -> None:
    eye, aim, lens, roll = rig
    camera_object.location = Vector(eye)
    quaternion = (Vector(aim) - Vector(eye)).to_track_quat("-Z", "Y") @ Quaternion(
        (0, 0, 1), math.radians(float(roll))
    )
    camera_object.rotation_mode = "QUATERNION"
    camera_object.rotation_quaternion = quaternion
    camera_object.data.lens = float(lens)


def locate(directory: Path, stem: str, frame: int) -> Path:
    candidates = sorted(directory.glob(f"{stem}{frame:06d}*"))
    if len(candidates) != 1:
        raise FileNotFoundError(
            f"expected one {stem}{frame:06d} output in {directory}: {candidates}"
        )
    return candidates[0]


def planar_depth(blender_z: np.ndarray, intrinsics: dict) -> np.ndarray:
    # Eevee's Z pass is camera-space optical-axis Z. A road-plane back-
    # projection verifies it directly, so no Euclidean ray-distance correction
    # is applied. Keep ``intrinsics`` in the signature to make the convention
    # explicit at the call site and easy to audit against the target grid.
    del intrinsics
    result = blender_z.astype(np.float32)
    result[~np.isfinite(result) | (result <= 0) | (result >= SKY_CUTOFF)] = 0.0
    return result


def log_encode(depth: np.ndarray) -> np.ndarray:
    encoded = np.zeros(depth.shape, dtype=np.uint16)
    valid = depth > 0
    clipped = np.clip(depth[valid], Z_MIN, Z_MAX)
    values = 65535.0 * (1.0 - np.log(clipped / Z_MIN) / math.log(Z_MAX / Z_MIN))
    encoded[valid] = np.clip(np.rint(values), 1, 65535).astype(np.uint16)
    return encoded


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_blender_exr(path: Path) -> np.ndarray:
    """Read a single-channel EXR through Blender and return top-down pixels."""
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        width, height = map(int, image.size)
        pixels = np.empty(width * height * image.channels, dtype=np.float32)
        image.pixels.foreach_get(pixels)
        return pixels.reshape(height, width, image.channels)[::-1, :, 0].copy()
    finally:
        bpy.data.images.remove(image)


def export(output: Path, audit_all=False) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    for name in ("raw-depth", "raw-mask", "depth", "building-mask"):
        (output / name).mkdir(exist_ok=True)
    state = np.load(SWITCHYARD / "physics" / "state.npz")["state"]
    events = actual_events()
    frames = list(range(FIRST_FRAME, LAST_FRAME + 1))
    rigs = [camera(state, frame / FPS, events, False) for frame in frames]
    witness_rigs = [camera(state, frame / FPS, events, "witness") for frame in frames]
    records = [camera_record(frame, rig, "main") for frame, rig in zip(frames, rigs)]
    witness_records = [
        camera_record(frame, rig, "held-out-witness")
        for frame, rig in zip(frames, witness_rigs)
    ]
    selected = np.rint(np.linspace(FIRST_FRAME, LAST_FRAME, 24)).astype(int).tolist()
    assert len(selected) == len(set(selected)) == 24
    selected_set = set(selected)

    scene, camera_object = configure_scene(output)
    items = []
    coverage = []
    for record, rig in zip(records, rigs):
        frame = record["sourceFrame"]
        scene.frame_set(frame)
        set_blender_camera(camera_object, rig)
        bpy.context.view_layer.update()
        bpy.ops.render.render()

        raw_mask = locate(output / "raw-mask", "m", frame)
        mask = cv2.imread(str(raw_mask), cv2.IMREAD_GRAYSCALE)
        if mask is None or mask.shape != (HEIGHT, WIDTH):
            raise ValueError(
                f"invalid mask {raw_mask}: {None if mask is None else mask.shape}"
            )
        mask = np.where(mask >= 128, 255, 0).astype(np.uint8)
        mask_path = output / "building-mask" / f"{frame:06d}.png"
        if not cv2.imwrite(str(mask_path), mask):
            raise OSError(mask_path)

        raw_depth = locate(output / "raw-depth", "z", frame)
        radial = read_blender_exr(raw_depth)
        planar = planar_depth(radial, record["camera"]["intrinsics"])
        item = {
            "sourceFrame": frame,
            "cameraIndex": frame - FIRST_FRAME,
            "buildingMask": str(mask_path.relative_to(output)),
            "buildingMaskSha256": sha256(mask_path),
        }
        if frame in selected_set or audit_all:
            depth_path = output / "depth" / f"{frame:06d}.png"
            if not cv2.imwrite(str(depth_path), log_encode(planar)):
                raise OSError(depth_path)
            item.update(
                {
                    "depth": str(depth_path.relative_to(output)),
                    "depthSha256": sha256(depth_path),
                    "zMin": Z_MIN,
                    "zMax": Z_MAX,
                    "encoding": "uint16 inverted-log planar optical-axis depth; 0=no surface",
                }
            )
        coverage.append(
            {
                "sourceFrame": frame,
                "surfaceFraction": round(float(np.mean(planar > 0)), 6),
                "buildingFraction": round(float(np.mean(mask > 0)), 6),
            }
        )
        items.append(item)
        raw_mask.unlink()
        raw_depth.unlink()

    camera_document = {
        "schema": "worldlabs-atlas-posed-cameras-v1",
        "frameRange": {"first": FIRST_FRAME, "lastInclusive": LAST_FRAME, "fps": FPS},
        "worldConversion": "Blender Z-up (x,y,z) to Atlas Y-up (x,z,-y); local RUB axes unchanged.",
        "framing": "Original horizontal FOV retained; 1280x720 expands vertically from 1344x588.",
        "frames": records,
    }
    (output / "cameras.json").write_text(
        json.dumps(camera_document, ensure_ascii=False, indent=2) + "\n"
    )
    (output / "held-out-witness-cameras.json").write_text(
        json.dumps(
            {
                "schema": "worldlabs-atlas-posed-cameras-v1",
                "role": "held out from generation for geometric consistency evaluation",
                "frames": witness_records,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )
    (output / "depth-manifest.json").write_text(
        json.dumps(
            {
                "selectedDepthFrames": frames if audit_all else selected,
                "items": items,
            },
            ensure_ascii=False,
            indent=2,
        )
        + "\n"
    )

    validation = {
        "status": "pass",
        "frames": len(records),
        "depthFrames": len(records) if audit_all else len(selected),
        "buildingMasks": len(records),
        "resolution": [WIDTH, HEIGHT],
        "surfaceFractionRange": [
            min(x["surfaceFraction"] for x in coverage),
            max(x["surfaceFraction"] for x in coverage),
        ],
        "buildingFractionRange": [
            min(x["buildingFraction"] for x in coverage),
            max(x["buildingFraction"] for x in coverage),
        ],
        "cameraSource": "camera.path.camera with production physics and impact-event inputs",
        "cameraCsvDifference": "evidence/camera.csv is diagnostic and omits street-impact shake tuples; this export follows stage/capture.py.",
        "scene": "complete street.build() static environment; no moving heroes, traffic, cables or breakable debris",
        "renderer": f"Blender {bpy.app.version_string} EEVEE Z and flat-emission visibility passes",
        "depth": {
            "type": "planar optical-axis",
            "zMin": Z_MIN,
            "zMax": Z_MAX,
            "skyCutoff": SKY_CUTOFF,
            "encoding": "inverted log uint16 PNG",
            "zeroMeansNoSurface": True,
        },
        "coverage": coverage,
    }
    (output / "validation.json").write_text(
        json.dumps(validation, ensure_ascii=False, indent=2) + "\n"
    )
    return validation


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--output", type=Path, default=REPOSITORY / ".runtime" / "atlas-depth"
    )
    parser.add_argument(
        "--audit-all",
        action="store_true",
        help="Keep local per-frame depth for motion audit. Use a separate output directory.",
    )
    arguments = parser.parse_args()
    if (
        arguments.audit_all
        and arguments.output.resolve() == REPOSITORY / ".runtime" / "atlas-depth"
    ):
        parser.error("Keep audit data separate from the 24 service inputs")
    print(
        json.dumps(
            export(arguments.output.resolve(), arguments.audit_all),
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
