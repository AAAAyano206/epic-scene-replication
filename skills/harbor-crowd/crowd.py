"""Build a reproducible, distant-view pedestrian transfer scene.

The articulated walker is reused from ``harbor-city/extras.py``.  This module
only creates and owns the ``TRANSFER • Crowd closure`` collection, one camera,
and visibility changes for animated vehicle hierarchies.  It does not alter
the harbour scene builders.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import math
import random
import sys
from pathlib import Path

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector

ROOT = Path(__file__).resolve().parents[2]
CITY_DIR = ROOT / "skills" / "harbor-city"
COLLECTION_NAME = "TRANSFER • Crowd closure"
CAMERA_NAME = "CAM • crowd transfer wide"
PROMENADE_COLLECTION_NAME = "TRANSFER • Crowd promenade"
PROMENADE_CAMERA_NAME = "CAM • crowd promenade oblique"
FRAME_START = 1
FRAME_END = 145
FPS = 24
PEDESTRIAN_COUNT = 110
LANE_COUNT = 10
PEDESTRIANS_PER_LANE = 11
LANE_SPACING = 1.5
CLOSURE_CENTRE_Y = 51.75


def _load_extras():
    if str(CITY_DIR) not in sys.path:
        sys.path.insert(0, str(CITY_DIR))
    spec = importlib.util.spec_from_file_location(
        "harbor_extras_for_crowd", CITY_DIR / "extras.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _remove_previous(collection_name: str, camera_name: str) -> None:
    previous = bpy.data.collections.get(collection_name)
    if previous is not None:
        for obj in list(previous.all_objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(previous)
    old_camera = bpy.data.objects.get(camera_name)
    if old_camera is not None:
        bpy.data.objects.remove(old_camera, do_unlink=True)


def _new_collection(name: str) -> bpy.types.Collection:
    collection = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(collection)
    return collection


def _move_to_collection(
    objects: set[bpy.types.Object], collection: bpy.types.Collection
) -> None:
    for obj in objects:
        for owner in list(obj.users_collection):
            owner.objects.unlink(obj)
        collection.objects.link(obj)


def _location_curves(root: bpy.types.Object) -> dict[int, bpy.types.FCurve]:
    if root.animation_data is None or root.animation_data.action is None:
        raise RuntimeError(f"walker {root.name!r} has no location action")
    curves = {
        curve.array_index: curve
        for curve in root.animation_data.action.fcurves
        if curve.data_path == "location"
    }
    if set(curves) != {0, 1, 2}:
        raise RuntimeError(f"walker {root.name!r} has incomplete location curves")
    return curves


def _retarget_walker(
    root: bpy.types.Object,
    centre_x: float,
    lane_y: float,
    desired_direction: int,
) -> tuple[float, float]:
    """Turn extras.walk's local Y path into a collision-separated X path."""
    curves = _location_curves(root)
    original_direction = 1 if math.cos(root.rotation_euler.z) > 0 else -1
    source_y = [point.co.y for point in curves[1].keyframe_points]
    progress = [original_direction * value for value in source_y]
    if any(b <= a for a, b in zip(progress, progress[1:])):
        raise RuntimeError(f"walker {root.name!r} source path is not monotonic")

    for point, value in zip(curves[0].keyframe_points, progress):
        point.co.y = centre_x + desired_direction * value
        point.interpolation = "LINEAR"
    for point in curves[1].keyframe_points:
        point.co.y = lane_y
        point.interpolation = "LINEAR"
    root.rotation_euler.z = -desired_direction * math.pi / 2.0

    first = centre_x + desired_direction * progress[0]
    last = centre_x + desired_direction * progress[-1]
    speed = abs(last - first) / ((FRAME_END - FRAME_START) / FPS)
    return speed, root.scale.x


def _walker_profile(root: bpy.types.Object) -> tuple[list[float], float, float]:
    curves = _location_curves(root)
    original_direction = 1 if math.cos(root.rotation_euler.z) > 0 else -1
    progress = [original_direction * point.co.y for point in curves[1].keyframe_points]
    speed = (progress[-1] - progress[0]) / ((FRAME_END - FRAME_START) / FPS)
    return progress, speed, float(root.scale.x)


def _vehicle_roots() -> list[bpy.types.Object]:
    roots = []
    for obj in bpy.data.objects:
        if obj.name.startswith("Drive.") and (
            obj.parent is None or not obj.parent.name.startswith("Drive.")
        ):
            roots.append(obj)
    return roots


def _hide_vehicles() -> tuple[int, list[str]]:
    hidden = set()
    roots = _vehicle_roots()
    for obj in bpy.data.objects:
        ancestor = obj
        while ancestor is not None:
            if ancestor.name.startswith("Drive."):
                obj.hide_render = True
                obj.hide_viewport = True
                hidden.add(obj.name)
                break
            ancestor = ancestor.parent
    return len(hidden), sorted(root.name for root in roots)


def _closure_furniture(extras, collection: bpy.types.Collection) -> int:
    """Add low-detail road-closure barriers at the ends of the pedestrian zone."""
    amber = extras.mat("Crowd closure amber", "D57B19", 0.48)
    white = extras.mat("Crowd closure white", "E6E0D1", 0.62)
    iron = extras.mat("Crowd closure feet", "33383C", 0.55, 0.45)
    objects_before = set(bpy.data.objects)
    for side in (-1, 1):
        for offset in (-4.0, 0.0, 4.0):
            batch = extras.Batch()
            x = side * 38.0
            y = CLOSURE_CENTRE_Y + offset
            batch.box((x, y, 0.62), (0.18, 3.15, 0.28), amber)
            batch.box((x, y - 0.78, 0.62), (0.19, 1.28, 0.30), white)
            batch.box((x, y + 0.78, 0.62), (0.19, 1.28, 0.30), white)
            batch.box((x, y - 1.36, 0.16), (1.05, 0.18, 0.18), iron)
            batch.box((x, y + 1.36, 0.16), (1.05, 0.18, 0.18), iron)
            obj = batch.finish(f"Crowd closure barrier {side:+d} {offset:+.0f}")
            obj.rotation_euler.z = math.pi / 2.0
    created = set(bpy.data.objects) - objects_before
    _move_to_collection(created, collection)
    return len(created)


def _camera(collection: bpy.types.Collection, variant: str) -> bpy.types.Object:
    data = bpy.data.cameras.new("Crowd transfer wide")
    data.lens = 32.0 if variant == "closure" else 28.0
    data.sensor_width = 36.0
    data.clip_end = 900.0
    camera_name = CAMERA_NAME if variant == "closure" else PROMENADE_CAMERA_NAME
    camera = bpy.data.objects.new(camera_name, data)
    collection.objects.link(camera)
    # Keep the camera on the empty main-street axis.  A longer setback and a
    # moderate wide lens contain the whole temporary closure without placing
    # the camera inside either street-wall building row.
    if variant == "closure":
        camera.location = (0.0, -16.0, 18.0)
        target = Vector((0.0, CLOSURE_CENTRE_Y, 1.2))
    else:
        # The cross-street axis stays clear of the street-wall buildings.  The
        # elevated oblique angle exposes longitudinal depth between groups.
        camera.location = (-72.0, CLOSURE_CENTRE_Y, 66.0)
        target = Vector((0.0, CLOSURE_CENTRE_Y, 0.9))
    camera.rotation_euler = (
        (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    )
    bpy.context.scene.camera = camera
    return camera


def _world_xy(root: bpy.types.Object, frame: int) -> tuple[float, float]:
    bpy.context.scene.frame_set(frame)
    return float(root.matrix_world.translation.x), float(
        root.matrix_world.translation.y
    )


def _radius(index: int, scale: float) -> float:
    return (0.64 if index % 4 == 2 else 0.36) * scale


def _minimum_linear_distance(
    first_start: tuple[float, float],
    first_end: tuple[float, float],
    second_start: tuple[float, float],
    second_end: tuple[float, float],
) -> float:
    """Exact planar distance minimum for two constant-speed line paths."""
    rx = first_start[0] - second_start[0]
    ry = first_start[1] - second_start[1]
    vx = (first_end[0] - first_start[0]) - (second_end[0] - second_start[0])
    vy = (first_end[1] - first_start[1]) - (second_end[1] - second_start[1])
    denominator = vx * vx + vy * vy
    u = (
        0.0
        if denominator < 1e-12
        else max(0.0, min(1.0, -(rx * vx + ry * vy) / denominator))
    )
    return math.hypot(rx + u * vx, ry + u * vy)


def _promenade_placement(
    root: bpy.types.Object,
    person_index: int,
    order: int,
    rng: random.Random,
    accepted: list[dict[str, object]],
) -> tuple[float, float, int, int]:
    progress, _, scale = _walker_profile(root)
    group = order // 5
    row = group // 6
    column = group % 6
    direction = 1 if row % 2 == 0 else -1
    group_x = -27.0 + 10.8 * column + rng.uniform(-1.15, 1.15)
    group_y = (45.3, 49.3, 53.8, 58.0)[row] + rng.uniform(-0.22, 0.22)
    radius = _radius(person_index, scale)
    for attempt in range(900):
        if attempt < 650:
            centre_x = group_x + rng.uniform(-3.6, 3.6)
            lane_y = group_y + rng.uniform(-0.68, 0.68)
        else:
            centre_x = rng.uniform(-31.0, 31.0)
            lane_y = rng.uniform(44.6, 58.7)
        start = (centre_x + direction * progress[0], lane_y)
        end = (centre_x + direction * progress[-1], lane_y)
        clear = True
        for other in accepted:
            distance = _minimum_linear_distance(
                start, end, other["start"], other["end"]
            )
            if distance - radius - other["radius"] < 0.16:
                clear = False
                break
        if clear:
            accepted.append({"start": start, "end": end, "radius": radius})
            return centre_x, lane_y, direction, group
    raise RuntimeError(
        f"could not place promenade walker {person_index} without overlap"
    )


def _audit(
    walkers: list[dict[str, object]],
    hidden_count: int,
    vehicle_roots: list[str],
    seed: int,
    variant: str,
    camera: bpy.types.Object,
    collection_name: str,
    layout: dict[str, object],
) -> dict[str, object]:
    frames = list(range(FRAME_START, FRAME_END + 1, 4))
    positions = {}
    minimum_centre = float("inf")
    minimum_clearance = float("inf")
    closest_pair = None
    obstacle_points = []
    for side in (-1, 1):
        for y in (-117, -93, -69, -45.7, -25, -5, 15, 35, 61, 83, 105, 127, 149):
            obstacle_points.append((f"lamp {side:+d} {y:g}", side * 11.27, y, 0.72))
        for y in (-45.6, -26.4, 42.4, 61.6):
            obstacle_points.append((f"signal {side:+d} {y:g}", side * 10.98, y, 0.62))
    for obj in bpy.data.objects:
        if obj.name.startswith("Plane tree"):
            p = obj.matrix_world.translation
            obstacle_points.append((obj.name, float(p.x), float(p.y), 0.95))

    minimum_obstacle_clearance = float("inf")
    closest_obstacle = None
    for frame in frames:
        frame_positions = []
        for walker in walkers:
            x, y = _world_xy(walker["root"], frame)
            frame_positions.append((x, y))
        positions[frame] = frame_positions
        for i, first in enumerate(walkers):
            x1, y1 = frame_positions[i]
            r1 = _radius(first["index"], first["scale"])
            for j in range(i + 1, len(walkers)):
                x2, y2 = frame_positions[j]
                distance = math.hypot(x2 - x1, y2 - y1)
                clearance = (
                    distance - r1 - _radius(walkers[j]["index"], walkers[j]["scale"])
                )
                if distance < minimum_centre:
                    minimum_centre = distance
                if clearance < minimum_clearance:
                    minimum_clearance = clearance
                    closest_pair = [first["root"].name, walkers[j]["root"].name, frame]
            for label, ox, oy, obstacle_radius in obstacle_points:
                clearance = math.hypot(x1 - ox, y1 - oy) - r1 - obstacle_radius
                if clearance < minimum_obstacle_clearance:
                    minimum_obstacle_clearance = clearance
                    closest_obstacle = [first["root"].name, label, frame]

    endpoints = {}
    for frame in (FRAME_START, FRAME_END):
        bpy.context.scene.frame_set(frame)
        endpoints[frame] = [
            (
                float(item["root"].matrix_world.translation.x),
                float(item["root"].matrix_world.translation.y),
            )
            for item in walkers
        ]
    continuous_clearance = float("inf")
    continuous_pair = None
    continuous_obstacle_clearance = float("inf")
    continuous_obstacle_pair = None
    for i, first in enumerate(walkers):
        start = endpoints[FRAME_START][i]
        end = endpoints[FRAME_END][i]
        first_radius = _radius(first["index"], first["scale"])
        for j in range(i + 1, len(walkers)):
            distance = _minimum_linear_distance(
                start,
                end,
                endpoints[FRAME_START][j],
                endpoints[FRAME_END][j],
            )
            clearance = (
                distance
                - first_radius
                - _radius(walkers[j]["index"], walkers[j]["scale"])
            )
            if clearance < continuous_clearance:
                continuous_clearance = clearance
                continuous_pair = [first["root"].name, walkers[j]["root"].name]
        for label, ox, oy, obstacle_radius in obstacle_points:
            distance = _minimum_linear_distance(start, end, (ox, oy), (ox, oy))
            clearance = distance - first_radius - obstacle_radius
            if clearance < continuous_obstacle_clearance:
                continuous_obstacle_clearance = clearance
                continuous_obstacle_pair = [first["root"].name, label]

    bpy.context.scene.frame_set(FRAME_START)
    speeds = [float(item["speed_mps"]) for item in walkers]
    scales = [float(item["scale"]) for item in walkers]
    directions = {"positive_x": 0, "negative_x": 0}
    for item in walkers:
        directions["positive_x" if item["direction"] > 0 else "negative_x"] += 1
    camera_distance = min(
        (camera.location - item["root"].matrix_world.translation).length
        for item in walkers
    )
    projected = []
    outside_projection = []
    for frame in (FRAME_START, (FRAME_START + FRAME_END) // 2, FRAME_END):
        bpy.context.scene.frame_set(frame)
        for item in walkers:
            root = item["root"]
            for height in (0.0, 2.15 * float(item["scale"])):
                world = root.matrix_world.translation + Vector((0.0, 0.0, height))
                point = world_to_camera_view(bpy.context.scene, camera, world)
                projected.append((float(point.x), float(point.y)))
                if (
                    point.z <= 0
                    or point.x < 0.02
                    or point.x > 0.98
                    or point.y < 0.02
                    or point.y > 0.98
                ):
                    outside_projection.append([root.name, frame, round(height, 4)])
    camera_inside_mesh_bounds = []
    for obj in bpy.data.objects:
        if (
            obj.type != "MESH"
            or obj.hide_render
            or collection_name_for_object(obj, collection_name) == collection_name
        ):
            continue
        corners = [obj.matrix_world @ Vector(corner) for corner in obj.bound_box]
        span_x = max(corner.x for corner in corners) - min(
            corner.x for corner in corners
        )
        span_y = max(corner.y for corner in corners) - min(
            corner.y for corner in corners
        )
        # GIS outskirts and the road base are combined meshes whose broad world
        # AABBs cover empty streets.  They cannot prove local containment.
        if span_x > 100.0 or span_y > 100.0:
            continue
        if all(
            min(corner[axis] for corner in corners)
            <= camera.location[axis]
            <= max(corner[axis] for corner in corners)
            for axis in range(3)
        ):
            camera_inside_mesh_bounds.append(obj.name)
    violations = []
    if continuous_clearance < 0.08:
        violations.append("continuous pedestrian clearance below 0.08 m")
    if continuous_obstacle_clearance < 0.20:
        violations.append("continuous tree or street-furniture clearance below 0.20 m")
    if hidden_count == 0:
        violations.append("no vehicle hierarchy was hidden")
    if outside_projection:
        violations.append(
            "one or more sampled pedestrian bounds are outside the camera safe frame"
        )
    if camera_inside_mesh_bounds:
        violations.append("camera is inside a scene mesh world bounding box")

    return {
        "schema": "harbor-crowd-audit-v1",
        "seed": seed,
        "variant": variant,
        "source_walker": "skills/harbor-city/extras.py::walk",
        "source_scene": bpy.data.filepath,
        "frame_range": [FRAME_START, FRAME_END],
        "fps": FPS,
        "duration_seconds": (FRAME_END - FRAME_START) / FPS,
        "pedestrians": len(walkers),
        "umbrellas": sum(1 for item in walkers if item["index"] % 4 == 2),
        "lanes": layout["lanes"],
        "pedestrians_per_lane": layout["pedestrians_per_lane"],
        "lane_spacing_m": layout["lane_spacing_m"],
        "groups": layout["groups"],
        "directions": directions,
        "speed_mps": {
            "minimum": round(min(speeds), 4),
            "maximum": round(max(speeds), 4),
            "mean": round(sum(speeds) / len(speeds), 4),
        },
        "body_scale": {
            "minimum": round(min(scales), 4),
            "maximum": round(max(scales), 4),
            "mean": round(sum(scales) / len(scales), 4),
        },
        "sampled_frames": frames,
        "minimum_centre_distance_m": round(minimum_centre, 4),
        "minimum_body_or_umbrella_clearance_m": round(minimum_clearance, 4),
        "closest_pedestrian_pair": closest_pair,
        "minimum_tree_or_street_furniture_clearance_m": round(
            minimum_obstacle_clearance, 4
        ),
        "closest_obstacle_pair": closest_obstacle,
        "continuous_minimum_body_or_umbrella_clearance_m": round(
            continuous_clearance, 4
        ),
        "continuous_closest_pedestrian_pair": continuous_pair,
        "continuous_minimum_tree_or_street_furniture_clearance_m": round(
            continuous_obstacle_clearance, 4
        ),
        "continuous_closest_obstacle_pair": continuous_obstacle_pair,
        "hidden_vehicle_objects": hidden_count,
        "hidden_vehicle_roots": vehicle_roots,
        "camera": {
            "name": camera.name,
            "lens_mm": camera.data.lens,
            "location": [round(float(v), 4) for v in camera.location],
            "minimum_walker_distance_m_at_frame_1": round(float(camera_distance), 4),
            "sampled_projection_bounds": {
                "minimum_x": round(min(point[0] for point in projected), 4),
                "maximum_x": round(max(point[0] for point in projected), 4),
                "minimum_y": round(min(point[1] for point in projected), 4),
                "maximum_y": round(max(point[1] for point in projected), 4),
            },
            "outside_safe_frame_samples": outside_projection,
            "containing_scene_mesh_bounds": camera_inside_mesh_bounds,
            "framing_claim": "wide environmental view, not a character close-up",
        },
        "violations": violations,
    }


def collection_name_for_object(obj: bpy.types.Object, expected: str) -> str | None:
    for collection in obj.users_collection:
        if collection.name == expected:
            return expected
    return None


def build(seed: int = 137, variant: str = "closure") -> dict[str, object]:
    if variant not in {"closure", "promenade"}:
        raise ValueError("supported variants are 'closure' and 'promenade'")
    extras = _load_extras()
    collection_name = (
        COLLECTION_NAME if variant == "closure" else PROMENADE_COLLECTION_NAME
    )
    camera_name = CAMERA_NAME if variant == "closure" else PROMENADE_CAMERA_NAME
    _remove_previous(collection_name, camera_name)
    collection = _new_collection(collection_name)
    hidden_count, vehicle_roots = _hide_vehicles()

    skin = [
        extras.mat(f"Crowd complexion {value}", value)
        for value in ("754634", "B87D63", "C5927B", "C29776", "5F3828")
    ]
    cloth = [
        extras.mat(f"Crowd trouser {value}", value)
        for value in ("303C4C", "453F3E", "303032", "4E5347", "212329", "53616B")
    ]
    coats = [
        extras.mat(f"Crowd outerwear {value}", value)
        for value in (
            "264255",
            "A56842",
            "753831",
            "D29931",
            "242731",
            "425456",
            "79818E",
            "292929",
            "6D503C",
            "3F6657",
        )
    ]
    shoes = extras.mat("Crowd walking shoes", "251F21")
    iron = extras.mat("Crowd umbrella iron", "273138", 0.44, 0.65)

    rng = random.Random(seed + 4_901)
    walkers = []
    accepted = []
    lane_y0 = CLOSURE_CENTRE_Y - (LANE_COUNT - 1) * LANE_SPACING / 2.0
    x_centres = [-30.0 + 6.0 * column for column in range(PEDESTRIANS_PER_LANE)]
    for index in range(PEDESTRIAN_COUNT):
        person_index = 100 + index
        objects_before = set(bpy.data.objects)
        root = extras.walk(person_index, 0.0, 0.0, rng, skin, cloth, coats, shoes, iron)
        created = set(bpy.data.objects) - objects_before
        _move_to_collection(created, collection)
        for obj in created:
            obj.pass_index = index + 1
        root.pass_index = index + 1
        if variant == "closure":
            lane = index // PEDESTRIANS_PER_LANE
            column = index % PEDESTRIANS_PER_LANE
            direction = 1 if lane % 2 == 0 else -1
            lane_y = lane_y0 + lane * LANE_SPACING
            centre_x = x_centres[column] + rng.uniform(-0.36, 0.36)
            group = min(column // 2, 4)
        else:
            centre_x, lane_y, direction, group = _promenade_placement(
                root, person_index, index, rng, accepted
            )
            lane = -1
        speed, scale = _retarget_walker(root, centre_x, lane_y, direction)
        root["crowd_group"] = group
        root["crowd_lane"] = lane
        root["crowd_direction"] = direction
        walkers.append(
            {
                "root": root,
                "index": person_index,
                "scale": scale,
                "speed_mps": speed,
                "direction": direction,
            }
        )

    if len(walkers) != PEDESTRIAN_COUNT:
        raise RuntimeError(
            f"expected {PEDESTRIAN_COUNT} pedestrians, built {len(walkers)}"
        )
    _closure_furniture(extras, collection)
    camera = _camera(collection, variant)
    scene = bpy.context.scene
    scene.frame_start = FRAME_START
    scene.frame_end = FRAME_END
    scene.render.fps = FPS
    scene.render.resolution_x = 1920
    scene.render.resolution_y = 1080
    scene.render.resolution_percentage = 100
    layout = {
        "lanes": LANE_COUNT if variant == "closure" else None,
        "pedestrians_per_lane": PEDESTRIANS_PER_LANE if variant == "closure" else None,
        "lane_spacing_m": LANE_SPACING if variant == "closure" else None,
        "groups": 5 if variant == "closure" else 22,
    }
    audit = _audit(
        walkers,
        hidden_count,
        vehicle_roots,
        seed,
        variant,
        camera,
        collection_name,
        layout,
    )
    if audit["violations"]:
        raise RuntimeError("crowd audit failed: " + "; ".join(audit["violations"]))
    return audit


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--log", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=137)
    parser.add_argument(
        "--variant", default="closure", choices=("closure", "promenade")
    )
    args = parser.parse_args()

    bpy.ops.wm.open_mainfile(filepath=str(args.input.resolve()))
    source_path = str(args.input.resolve())
    audit = build(seed=args.seed, variant=args.variant)
    audit["source_scene"] = source_path
    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(output), check_existing=False)
    audit["output_scene"] = str(output)
    audit["output_bytes"] = output.stat().st_size
    args.log.resolve().parent.mkdir(parents=True, exist_ok=True)
    args.log.resolve().write_text(
        json.dumps(audit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(audit, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
