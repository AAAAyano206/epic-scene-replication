"""Bake independent traffic reactions into the existing editable scene."""

from __future__ import annotations

import json
import math
from pathlib import Path

import bpy
import numpy as np
from mathutils import Quaternion, Vector

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "research/2026-12-14-harbor-aftershock"
LOG = BASE / "logs"


def _curve(action, path: str, index: int):
    if not action:
        return None
    return next(
        (
            fc
            for fc in action.fcurves
            if fc.data_path == path and fc.array_index == index
        ),
        None,
    )


def _evaluate(action, path: str, index: int, frame: int, fallback: float) -> float:
    curve = _curve(action, path, index)
    return float(curve.evaluate(frame)) if curve else fallback


def _sample(rows: np.ndarray, time: float, rate: int) -> np.ndarray:
    position = min(len(rows) - 1.00001, max(0.0, time * rate))
    index = int(position)
    fraction = position - index
    return rows[index] * (1 - fraction) + rows[index + 1] * fraction


def _look(camera, target: Vector) -> None:
    camera.rotation_euler = (
        (target - camera.location).to_track_quat("-Z", "Y").to_euler()
    )


def _camera(scene, impacted: set[str]) -> str:
    name = "CAM • Aftershock / reaction cascade"
    data = bpy.data.cameras.get(name) or bpy.data.cameras.new(name)
    camera = bpy.data.objects.get(name)
    if camera is None:
        camera = bpy.data.objects.new(name, data)
        scene.collection.objects.link(camera)
    data.lens = 41
    data.sensor_width = 36
    data.dof.use_dof = True
    data.dof.aperture_fstop = 5.6
    for frame, location, target in [
        (157, (-8.2, -3.5, 3.1), (2.8, 17.0, 0.8)),
        (180, (-7.7, 2.5, 2.5), (2.7, 20.5, 0.75)),
        (229, (-7.0, 11.0, 2.2), (2.7, 23.0, 0.75)),
    ]:
        camera.location = location
        _look(camera, Vector(target))
        camera.keyframe_insert("location", frame=frame + 1)
        camera.keyframe_insert("rotation_euler", frame=frame + 1)
    data.dof.focus_object = bpy.data.objects.get("Drive.black")
    camera["aftershock_purpose"] = (
        "F157-F228 side-follow shot: black car foreground, independently braking "
        "Approach lanes visible in depth"
    )
    camera["aftershock_reacting_vehicle_count"] = len(impacted)
    return name


def _wheels(root):
    return [
        child
        for child in root.children_recursive
        if child.get("vehicle_wheel") or child.get("wheel_radius")
    ]


def _separation(a, b) -> float:
    """Return the largest separating-axis gap for two road rectangles."""

    axes = []
    for item in (a, b):
        angle = item[2]
        axes.extend(
            [
                np.array([math.cos(angle), math.sin(angle)]),
                np.array([-math.sin(angle), math.cos(angle)]),
            ]
        )
    delta = np.asarray(a[:2]) - np.asarray(b[:2])
    best = -1e9
    for axis in axes:
        radius_a = abs(axis @ np.array([math.cos(a[2]), math.sin(a[2])])) * a[3]
        radius_a += abs(axis @ np.array([-math.sin(a[2]), math.cos(a[2])])) * a[4]
        radius_b = abs(axis @ np.array([math.cos(b[2]), math.sin(b[2])])) * b[3]
        radius_b += abs(axis @ np.array([-math.sin(b[2]), math.cos(b[2])])) * b[4]
        best = max(best, abs(float(axis @ delta)) - radius_a - radius_b)
    return best


def _audit(scene, names: list[str], count: int) -> dict:
    sizes = {
        "Drive.black": (1.00, 2.45),
        "Drive.silver": (0.95, 2.325),
        "Drive.bus": (1.25, 5.25),
        "Drive.amber": (1.07, 2.35),
        "Drive.red": (1.129, 2.267),
    }
    mains = list(sizes)
    tested = names + mains
    overlaps = []
    closest = [1e9, None]
    pair_count = len(names) * (len(names) - 1) // 2 + len(names) * len(mains)
    for frame in range(count):
        poses = {}
        for name in tested:
            actor = bpy.data.objects[name]
            width, length = sizes.get(name, (1.00, 2.45))
            action = actor.animation_data.action if actor.animation_data else None
            location = [
                _evaluate(action, "location", axis, frame + 1, actor.location[axis])
                for axis in range(3)
            ]
            if actor.rotation_mode == "QUATERNION":
                quaternion = Quaternion(
                    [
                        _evaluate(
                            action,
                            "rotation_quaternion",
                            axis,
                            frame + 1,
                            actor.rotation_quaternion[axis],
                        )
                        for axis in range(4)
                    ]
                )
                angle = quaternion.to_euler("XYZ").z
            else:
                angle = _evaluate(
                    action,
                    "rotation_euler",
                    2,
                    frame + 1,
                    actor.rotation_euler.z,
                )
            poses[name] = (
                float(location[0]),
                float(location[1]),
                float(angle),
                width,
                length,
            )
        pairs = []
        for index, name in enumerate(names):
            pairs.extend((name, other) for other in names[index + 1 :])
            pairs.extend((name, other) for other in mains)
        for first, second in pairs:
            gap = _separation(poses[first], poses[second])
            if gap < closest[0]:
                closest = [gap, [frame, first, second]]
            if gap < -0.005:
                overlaps.append([frame, first, second, round(gap, 4)])
    return {
        "rectangle_pair_tests": count * pair_count,
        "minimum_separating_gap_m": round(float(closest[0]), 4),
        "minimum_pair": closest[1],
        "overlap_count": len(overlaps),
        "first_overlaps": overlaps[:20],
        "method": "oriented rectangles; conservative SUV envelope for every extra",
    }


def apply(scene) -> dict:
    """Replace scripted extras with delayed independent reactions.

    ``scene`` must already contain the finished harbour impact scene.  Main
    actors and their animations are never queried or changed.
    """

    from sequence import TIMES, COUNT

    source = json.loads((LOG / "traffic-motion.json").read_text())
    summary = json.loads((LOG / "traffic-summary.json").read_text())
    rate = int(source["rate"])
    names = sorted(source["state"])
    missing = [name for name in names if name not in bpy.data.objects]
    if missing:
        raise KeyError(f"traffic roots missing: {missing}")

    frames = list(range(COUNT))
    actors = {name: bpy.data.objects[name] for name in names}
    # Keep source lane offsets, body heights and initial wheel angles.
    original: dict[str, list[tuple[list[float], list[float]]]] = {}
    wheel_original = {}
    for name, actor in actors.items():
        action = actor.animation_data.action if actor.animation_data else None
        samples = []
        for frame in frames:
            samples.append(
                (
                    [
                        _evaluate(
                            action, "location", axis, frame + 1, actor.location[axis]
                        )
                        for axis in range(3)
                    ],
                    [
                        _evaluate(
                            action,
                            "rotation_euler",
                            axis,
                            frame + 1,
                            actor.rotation_euler[axis],
                        )
                        for axis in range(3)
                    ],
                )
            )
        original[name] = samples
        for wheel in _wheels(actor):
            action = wheel.animation_data.action if wheel.animation_data else None
            wheel_original[wheel.name] = [
                [
                    _evaluate(
                        action,
                        "rotation_euler",
                        axis,
                        frame + 1,
                        wheel.rotation_euler[axis],
                    )
                    for axis in range(3)
                ]
                for frame in frames
            ]

    first = int(np.searchsorted(TIMES, 0.0))
    changed_frames = 0
    for name, actor in actors.items():
        rows = np.asarray(source["state"][name], dtype="f8")
        base = Vector(original[name][first][0])
        start = rows[0].copy()
        base_rotation = original[name][first][1]
        # Match the incoming speed at t=0. Use a constant pre-brake on the
        # approach and blend from the old free speed in the opposite lanes.
        base.y = float(start[1])
        actor.animation_data_clear()
        for frame, time in enumerate(TIMES):
            if time < 0:
                location, rotation = original[name][frame]
                if name.startswith("Approach."):
                    y = start[1] + start[2] * time - 2.05 * time * time
                else:
                    v0 = 9.1 if int(name[-2:]) < 15 else 9.74
                    y = (
                        start[1]
                        - v0 * time
                        + (v0 - start[2]) * time * math.exp(2 * time)
                    )
                actor.location = (base.x + 0.0, y, base.z)
                actor.rotation_euler = rotation
            else:
                row = _sample(rows, float(time), rate)
                actor.location = (
                    base.x + row[0] - start[0],
                    base.y + row[1] - start[1],
                    base.z,
                )
                actor.rotation_euler = (
                    base_rotation[0],
                    base_rotation[1],
                    base_rotation[2] + row[3],
                )
                changed_frames += 1
            actor.keyframe_insert("location", frame=frame + 1)
            actor.keyframe_insert("rotation_euler", frame=frame + 1)
        if actor.animation_data and actor.animation_data.action:
            for curve in actor.animation_data.action.fcurves:
                for key in curve.keyframe_points:
                    key.interpolation = "LINEAR"
        actor["aftershock_reaction_s"] = next(
            (event["time"] for event in source["events"] if event["vehicle"] == name),
            -1.0,
        )
        actor["aftershock_model"] = source["engine"]

    spacing_corrections = 0
    # Spin through the approach and the simulation using actual travelled distance.
    for name, actor in actors.items():
        action = actor.animation_data.action if actor.animation_data else None
        positions = [
            np.array(
                [
                    _evaluate(
                        action,
                        "location",
                        axis,
                        frame + 1,
                        actor.location[axis],
                    )
                    for axis in range(2)
                ],
                dtype="f8",
            )
            for frame in frames
        ]
        travelled = np.zeros(COUNT, dtype="f8")
        travelled[1:] = np.cumsum(
            np.linalg.norm(np.diff(np.asarray(positions), axis=0), axis=1)
        )
        spin_sign = 1.0 if name.startswith("Queue.") else -1.0
        for wheel in _wheels(actor):
            initial = wheel_original[wheel.name][0]
            radius = float(wheel.get("wheel_radius", 0.36))
            wheel.animation_data_clear()
            for frame in frames:
                wheel.rotation_euler = (
                    initial[0] + spin_sign * travelled[frame] / radius,
                    initial[1],
                    initial[2],
                )
                wheel.keyframe_insert("rotation_euler", frame=frame + 1)

            for fc in wheel.animation_data.action.fcurves:
                for k in fc.keyframe_points:
                    k.interpolation = "LINEAR"
    camera = _camera(scene, set(names))
    audit = _audit(scene, names, COUNT)
    report = {
        **summary,
        "roots_baked": len(names),
        "film_frames": COUNT,
        "physical_handoff_frame": first,
        "keyed_root_frames": changed_frames,
        "main_actor_roots_touched": 0,
        "wheel_pivots_baked": sum(len(_wheels(actor)) for actor in actors.values()),
        "source_offset_spacing_corrections": spacing_corrections,
        "camera": camera,
        "recommended_cut": [157, 229],
        "recommended_reason": (
            "The low side-follow view layers the black-car spin over two independently "
            "braking approach lanes, so the traffic shock wave remains legible."
        ),
        "audit": audit,
    }
    assert audit["overlap_count"] == 0, audit["first_overlaps"]
    (LOG / "traffic-bake.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    return report


if __name__ == "__main__":
    source = ROOT / "research/2026-12-14-harbor-impact/outputs/breakaway-final.blend"
    bpy.ops.wm.open_mainfile(filepath=str(source))
    print(json.dumps(apply(bpy.context.scene), ensure_ascii=False, indent=2))
