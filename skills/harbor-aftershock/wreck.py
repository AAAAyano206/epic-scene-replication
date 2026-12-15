"""Layered, event-timed vehicle damage for the harbour collision sequence.

The base vehicle meshes keep their motion and contact calibration.  This module
adds thin folded skins, exposed inner structure, cracked glazing, abrasion and
detached parts in each vehicle's local frame.  Detached pieces are baked in
world space after release so they do not follow the vehicle root.
"""

from __future__ import annotations

import argparse
import json
import math
import random
import time
from pathlib import Path

import bpy
from mathutils import Vector


ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "research/2026-12-14-harbor-aftershock"
LOG = BASE / "logs"
TMP = ROOT / ".runtime/aftershock/wreck"
SOURCE = ROOT / "research/2026-12-14-harbor-impact/outputs/breakaway-final.blend"


def _material(
    name: str,
    rgba: tuple[float, float, float, float],
    *,
    metallic: float = 0.0,
    roughness: float = 0.5,
    emission: float = 0.0,
) -> bpy.types.Material:
    material = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    material.use_nodes = True
    material.diffuse_color = rgba
    shader = material.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = rgba
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = roughness
    if "Coat Weight" in shader.inputs:
        shader.inputs["Coat Weight"].default_value = 0.0
    if emission:
        color = shader.inputs.get("Emission Color") or shader.inputs.get("Emission")
        if color:
            color.default_value = rgba
        shader.inputs["Emission Strength"].default_value = emission
    material["aftershock_damage"] = True
    return material


def _materials() -> dict[str, bpy.types.Material]:
    return {
        "fracture": _material(
            "Aftershock / torn edge",
            (0.025, 0.031, 0.035, 1),
            metallic=0.72,
            roughness=0.42,
        ),
        "steel": _material(
            "Aftershock / exposed steel",
            (0.21, 0.225, 0.235, 1),
            metallic=0.92,
            roughness=0.37,
        ),
        "primer": _material(
            "Aftershock / dark primer",
            (0.075, 0.066, 0.062, 1),
            metallic=0.08,
            roughness=0.74,
        ),
        "scrape": _material(
            "Aftershock / bright abrasion",
            (0.48, 0.45, 0.39, 1),
            metallic=0.74,
            roughness=0.53,
        ),
        "glass": _material(
            "Aftershock / glass fracture",
            (0.44, 0.59, 0.65, 1),
            roughness=0.18,
            emission=0.17,
        ),
        "glass_dark": _material(
            "Aftershock / glass void",
            (0.004, 0.009, 0.012, 1),
            metallic=0.05,
            roughness=0.18,
        ),
        "rubber": _material(
            "Aftershock / torn rubber", (0.008, 0.010, 0.011, 1), roughness=0.91
        ),
        "silver": _material(
            "Aftershock / silver skin",
            (0.40, 0.46, 0.52, 1),
            metallic=0.78,
            roughness=0.28,
        ),
        "black": _material(
            "Aftershock / black skin",
            (0.008, 0.012, 0.016, 1),
            metallic=0.79,
            roughness=0.24,
        ),
        "amber": _material(
            "Aftershock / amber skin",
            (0.58, 0.255, 0.025, 1),
            metallic=0.78,
            roughness=0.26,
        ),
        "bus": _material(
            "Aftershock / bus skin",
            (0.015, 0.22, 0.235, 1),
            metallic=0.62,
            roughness=0.31,
        ),
    }


def _reveal(obj: bpy.types.Object, film_frame: int, duration: int = 1) -> None:
    """Reveal on a film-frame index while Blender uses one-based frames."""
    target = tuple(obj.scale)
    obj.scale = (0.0001, 0.0001, 0.0001)
    obj.keyframe_insert("scale", frame=max(1, film_frame))
    obj.scale = target
    obj.keyframe_insert("scale", frame=film_frame + 1 + duration)
    if obj.animation_data and obj.animation_data.action:
        for curve in obj.animation_data.action.fcurves:
            for point in curve.keyframe_points:
                point.interpolation = "LINEAR"


def _track_axis(
    objects: list[bpy.types.Object],
    axis: int,
    film_offsets: list[tuple[int, float]],
) -> None:
    """Follow an existing shape-key edge without editing the source mesh."""
    for obj in objects:
        for film_frame, offset in film_offsets:
            obj.location[axis] = offset
            obj.keyframe_insert("location", index=axis, frame=film_frame + 1)
        if obj.animation_data and obj.animation_data.action:
            for curve in obj.animation_data.action.fcurves:
                if curve.data_path == "location" and curve.array_index == axis:
                    for point in curve.keyframe_points:
                        point.interpolation = "LINEAR"


def _mesh(
    name: str,
    root: bpy.types.Object | None,
    vertices: list[tuple[float, float, float]],
    faces: list[tuple[int, ...]],
    material: bpy.types.Material,
    film_frame: int,
    *,
    bevel: float = 0.0,
) -> bpy.types.Object:
    data = bpy.data.meshes.new(name + " mesh")
    data.from_pydata(vertices, [], faces)
    data.materials.append(material)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = root
    obj["damage_layer"] = True
    obj["damage_start_film_frame"] = film_frame
    if bevel:
        modifier = obj.modifiers.new("Crisp torn rim", "BEVEL")
        modifier.width = bevel
        modifier.segments = 2
    _reveal(obj, film_frame)
    return obj


def _curve(
    name: str,
    root: bpy.types.Object,
    paths: list[list[tuple[float, float, float]]],
    material: bpy.types.Material,
    film_frame: int,
    width: float,
) -> bpy.types.Object:
    data = bpy.data.curves.new(name + " curves", "CURVE")
    data.dimensions = "3D"
    data.resolution_u = 1
    data.bevel_depth = width
    data.bevel_resolution = 1
    data.materials.append(material)
    for path in paths:
        spline = data.splines.new("POLY")
        spline.points.add(len(path) - 1)
        for point, value in zip(spline.points, path):
            point.co = (*value, 1.0)
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.parent = root
    obj["damage_layer"] = True
    obj["damage_start_film_frame"] = film_frame
    _reveal(obj, film_frame)
    return obj


def _ragged_opening(
    name: str,
    root: bpy.types.Object,
    center: tuple[float, float, float],
    size: tuple[float, float],
    material: bpy.types.Material,
    frame: int,
    *,
    axis: str = "y",
) -> list[bpy.types.Object]:
    """Dark cavity plus an irregular metal lip, avoiding a flat decal look."""
    cx, cy, cz = center
    sx, sz = size
    if axis == "y":
        hole = [
            (cx - sx, cy, cz - sz * 0.7),
            (cx - sx * 0.86, cy, cz + sz),
            (cx + sx * 0.73, cy, cz + sz * 0.85),
            (cx + sx, cy, cz - sz),
        ]
        rim = [(x, y + 0.012, z) for x, y, z in hole]
    else:
        hole = [
            (cx, cy - sx, cz - sz * 0.7),
            (cx, cy - sx * 0.86, cz + sz),
            (cx, cy + sx * 0.73, cz + sz * 0.85),
            (cx, cy + sx, cz - sz),
        ]
        rim = [(x + 0.012, y, z) for x, y, z in hole]
    void = _mesh(name + " / void", root, hole, [(0, 1, 2, 3)], material, frame)
    edge = _curve(
        name + " / torn lip",
        root,
        [rim + [rim[0]]],
        _materials()["steel"],
        frame,
        0.018,
    )
    return [void, edge]


def _spiderweb(
    name: str,
    root: bpy.types.Object,
    center: tuple[float, float, float],
    plane: str,
    frame: int,
    radius: float,
    material: bpy.types.Material,
    seed: int,
) -> bpy.types.Object:
    rng = random.Random(seed)
    paths = []
    spokes = 13

    def point(angle: float, r: float) -> tuple[float, float, float]:
        x, y, z = center
        if plane == "windshield-black":
            px = x + math.cos(angle) * r
            pz = z + math.sin(angle) * r * 0.68
            return (px, 1.84 - pz + 0.009, pz)
        if plane == "windshield-silver":
            px = x + math.cos(angle) * r
            pz = z + math.sin(angle) * r * 0.58
            return (px, 2.91 - 1.98 * pz + 0.008, pz)
        if plane == "rear-bus":
            px = x + math.cos(angle) * r
            pz = z + math.sin(angle) * r * 0.72
            return (px, y - 0.008, pz)
        px = x + math.cos(angle) * r * 0.72
        py = y + math.sin(angle) * r
        return (px, py, z + 0.009)

    angles = [
        2 * math.pi * i / spokes + rng.uniform(-0.08, 0.08) for i in range(spokes)
    ]
    for angle in angles:
        path = [
            point(angle + rng.uniform(-0.025, 0.025), radius * i / 5) for i in range(6)
        ]
        paths.append(path)
    for ring in (0.19, 0.36, 0.58, 0.82):
        paths.append(
            [point(angle, radius * ring * rng.uniform(0.92, 1.08)) for angle in angles]
            + [point(angles[0], radius * ring)]
        )
    return _curve(name, root, paths, material, frame, 0.0015)


def _abrasion(
    name: str,
    root: bpy.types.Object,
    side: float,
    frame: int,
    material: bpy.types.Material,
    seed: int,
    *,
    roof: bool = False,
    extent: float = 0.9,
) -> bpy.types.Object:
    rng = random.Random(seed)
    paths = []
    for index in range(18 if roof else 12):
        if roof:
            x = rng.uniform(-0.61, 0.61)
            y = rng.uniform(-1.35, 0.65)
            length = rng.uniform(0.35, 1.12)
            paths.append(
                [(x, y, 1.762), (x + rng.uniform(-0.05, 0.05), y + length, 1.765)]
            )
        else:
            y = rng.uniform(-1.7, 1.25)
            z = rng.uniform(0.46, 1.38)
            length = rng.uniform(0.28, 0.88)
            paths.append(
                [
                    (side * extent, y, z),
                    (side * (extent + 0.003), y + length, z + rng.uniform(-0.05, 0.06)),
                ]
            )
    return _curve(name, root, paths, material, frame, 0.006 if roof else 0.005)


def _loose_shards(
    scene: bpy.types.Scene,
    root: bpy.types.Object,
    name: str,
    local_center: tuple[float, float, float],
    frame: int,
    count: int,
    materials: list[bpy.types.Material],
    seed: int,
) -> list[bpy.types.Object]:
    """Bake small detached pieces in world space after the release frame."""
    rng = random.Random(seed)
    scene.frame_set(frame + 1)
    matrix = root.matrix_world.copy()
    scene.frame_set(frame)
    previous = root.matrix_world.copy()
    linear = matrix.translation - previous.translation
    scene.frame_set(frame + 1)
    result = []
    for index in range(count):
        sx = rng.uniform(0.025, 0.11)
        sy = rng.uniform(0.035, 0.16)
        vertices = [
            (-sx, -sy, 0),
            (sx * rng.uniform(0.55, 1), -sy * 0.8, rng.uniform(-0.006, 0.008)),
            (sx * 0.75, sy, rng.uniform(-0.006, 0.008)),
            (-sx * 0.82, sy * 0.65, rng.uniform(-0.006, 0.008)),
        ]
        obj = _mesh(
            f"{name} / loose {index:02d}",
            None,
            vertices,
            [(0, 1, 2, 3)],
            rng.choice(materials),
            frame,
            bevel=0.003,
        )
        start = matrix @ Vector(local_center)
        start += matrix.to_3x3() @ Vector(
            (
                rng.uniform(-0.34, 0.34),
                rng.uniform(-0.09, 0.09),
                rng.uniform(-0.16, 0.25),
            )
        )
        velocity = linear * 24 + Vector(
            (rng.uniform(-3.3, 3.3), rng.uniform(-1.4, 2.5), rng.uniform(1.8, 5.5))
        )
        spin = Vector((rng.uniform(-8, 8), rng.uniform(-12, 12), rng.uniform(-10, 10)))
        obj.rotation_mode = "XYZ"
        for film in range(frame, min(384, frame + 50), 2):
            seconds = (film - frame) / 24
            position = (
                start + velocity * seconds + Vector((0, 0, -4.905 * seconds * seconds))
            )
            if position.z < 0.018:
                position.z = 0.018
                velocity *= 0.48
                velocity.z = abs(velocity.z) * 0.22
            obj.location = position
            obj.rotation_euler = spin * seconds
            obj.keyframe_insert("location", frame=film + 1)
            obj.keyframe_insert("rotation_euler", frame=film + 1)
        result.append(obj)
    return result


def apply(scene: bpy.types.Scene) -> dict:
    """Apply damage layers to an opened final harbour-impact scene."""
    started = time.monotonic()
    existing = [obj for obj in scene.objects if obj.get("damage_layer")]
    if existing:
        raise RuntimeError("aftershock damage is already present")
    mats = _materials()
    roots = {
        name: bpy.data.objects["Drive." + name]
        for name in ("black", "silver", "amber", "bus")
    }
    created: list[bpy.types.Object] = []

    # Thin, localised load paths preserve the detailed source lamps and grille.
    # They follow the shape-key edge from the initial touch to final compression.
    silver_rear = [
        _curve(
            "Damage / silver rear sharp creases",
            roots["silver"],
            [
                [(-0.62, -1.854, 0.55), (-0.31, -1.874, 0.82), (-0.05, -1.858, 1.02)],
                [(0.63, -1.856, 0.51), (0.30, -1.879, 0.78), (0.09, -1.861, 1.01)],
                [(-0.52, -1.859, 0.70), (0.03, -1.884, 0.62), (0.54, -1.861, 0.73)],
            ],
            mats["steel"],
            137,
            0.009,
        ),
        *_ragged_opening(
            "Damage / silver torn rear seam",
            roots["silver"],
            (0.42, -1.885, 0.70),
            (0.13, 0.085),
            mats["primer"],
            137,
        ),
    ]
    _track_axis(silver_rear, 1, [(137, -0.39), (141, -0.26), (144, 0.0)])
    silver_front = [
        _curve(
            "Damage / silver front sharp creases",
            roots["silver"],
            [
                [(-0.61, 1.891, 0.54), (-0.39, 1.875, 0.79), (-0.10, 1.887, 0.94)],
                [(0.64, 1.892, 0.55), (0.36, 1.873, 0.76), (0.08, 1.887, 0.93)],
                [(-0.57, 1.884, 0.69), (-0.07, 1.865, 0.64), (0.55, 1.884, 0.72)],
            ],
            mats["steel"],
            144,
            0.010,
        ),
        *_ragged_opening(
            "Damage / silver front lamp cavity",
            roots["silver"],
            (-0.53, 1.892, 0.68),
            (0.12, 0.07),
            mats["glass_dark"],
            144,
        ),
    ]
    _track_axis(silver_front, 1, [(144, 0.42), (147, 0.22), (149, 0.0)])
    created += silver_rear + silver_front
    created.append(
        _spiderweb(
            "Damage / silver windscreen star",
            roots["silver"],
            (-0.28, 0, 1.16),
            "windshield-silver",
            146,
            0.33,
            mats["glass"],
            4144,
        )
    )
    created.append(
        _abrasion(
            "Damage / silver side transfer",
            roots["silver"],
            -1,
            148,
            mats["scrape"],
            735,
            extent=0.904,
        )
    )

    # Black SUV.  Damage accumulates through the shunt, first roof strike and slide.
    black_front = [
        _curve(
            "Damage / black front crease edges",
            roots["black"],
            [
                [(-0.72, 2.014, 0.50), (-0.42, 1.998, 0.73), (-0.16, 2.009, 0.91)],
                [(0.70, 2.013, 0.48), (0.45, 1.996, 0.72), (0.18, 2.008, 0.92)],
            ],
            mats["steel"],
            138,
            0.009,
        ),
        *_ragged_opening(
            "Damage / black front cooling cavity",
            roots["black"],
            (0.48, 2.018, 0.61),
            (0.11, 0.07),
            mats["glass_dark"],
            138,
        ),
    ]
    _track_axis(black_front, 1, [(138, 0.41), (141, 0.18), (144, 0.0)])
    created += black_front
    created.append(
        _spiderweb(
            "Damage / black windscreen impact",
            roots["black"],
            (0.29, 0, 1.40),
            "windshield-black",
            188,
            0.38,
            mats["glass"],
            4188,
        )
    )
    created.append(
        _abrasion(
            "Damage / black right flank gouges",
            roots["black"],
            1,
            207,
            mats["scrape"],
            8207,
            extent=0.938,
        )
    )
    created.append(
        _abrasion(
            "Damage / black roof road rash",
            roots["black"],
            0,
            243,
            mats["scrape"],
            9243,
            roof=True,
        )
    )
    created.append(
        _spiderweb(
            "Damage / black roof fracture",
            roots["black"],
            (-0.14, -0.25, 1.758),
            "roof",
            243,
            0.51,
            mats["glass"],
            11243,
        )
    )

    # The yellow hero may be replaced by another 4.7 m car.  Keep its damage
    # narrow and centred so the integrator can retarget the bars to the new nose.
    amber_front = [
        _curve(
            "Damage / amber exposed radiator",
            roots["amber"],
            [
                [(-0.31 + i * 0.09, 1.923, 0.34), (-0.31 + i * 0.09, 1.929, 0.61)]
                for i in range(8)
            ],
            mats["steel"],
            186,
            0.008,
        ),
    ]
    _track_axis(amber_front, 1, [(186, 0.27), (188, 0.14), (190, 0.0)])
    created += amber_front

    # Bus.  Rear structure remains stiff.  Localised seam buckling and cracked
    # rear glass are used instead of deforming the entire large shell.
    created.append(
        _curve(
            "Damage / bus rear local buckles",
            roots["bus"],
            [
                [(-0.72, -5.237, 0.40), (-0.38, -5.252, 0.67), (-0.10, -5.238, 0.94)],
                [(0.75, -5.237, 0.42), (0.42, -5.250, 0.68), (0.17, -5.237, 0.96)],
            ],
            mats["steel"],
            145,
            0.010,
        )
    )
    created.append(
        _spiderweb(
            "Damage / bus rear glass",
            roots["bus"],
            (0.34, -5.236, 2.04),
            "rear-bus",
            147,
            0.48,
            mats["glass"],
            6147,
        )
    )
    created += _ragged_opening(
        "Damage / bus rear lamp pocket",
        roots["bus"],
        (-0.88, -5.27, 0.77),
        (0.09, 0.12),
        mats["glass_dark"],
        145,
    )

    detached = []
    detached += _loose_shards(
        scene,
        roots["silver"],
        "Damage / silver lamp and paint",
        (-0.45, 2.31, 0.67),
        144,
        13,
        [mats["glass"], mats["silver"], mats["fracture"]],
        1447,
    )
    detached += _loose_shards(
        scene,
        roots["amber"],
        "Damage / amber fascia",
        (-0.25, 2.34, 0.48),
        186,
        11,
        [mats["amber"], mats["steel"], mats["glass_dark"]],
        1867,
    )
    detached += _loose_shards(
        scene,
        roots["black"],
        "Damage / black roof trim",
        (0.45, 0.2, 1.73),
        243,
        8,
        [mats["black"], mats["steel"], mats["glass"]],
        2437,
    )
    created += detached

    scene.frame_set(1)
    report = {
        "objects_added": len(created),
        "detached_pieces": len(detached),
        "materials_added": len(mats),
        "vehicles": {
            "silver": {"damage_frames": [137, 144, 146, 148], "layers": 8},
            "black": {"damage_frames": [138, 188, 207, 243], "layers": 7},
            "amber": {"damage_frames": [186], "layers": 1},
            "bus": {"damage_frames": [145, 147], "layers": 4},
        },
        "contact_calibration_changed": False,
        "base_vehicle_meshes_edited": False,
        "root_animation_actions_changed": False,
        "seconds": round(time.monotonic() - started, 3),
        "limitations": [
            "Damage is event-timed visual geometry and does not feed forces back to MuJoCo.",
            "Crack curves lie just above the glass and do not split the source glass topology.",
            "Detached pieces use a deterministic ballistic bake with road-height clamping.",
        ],
    }
    LOG.mkdir(parents=True, exist_ok=True)
    (LOG / "wreck.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=SOURCE)
    parser.add_argument("--output", type=Path, default=TMP / "wreck.blend")
    args = parser.parse_args()
    args.output.parent.mkdir(parents=True, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=str(args.input.resolve()))
    result = apply(bpy.context.scene)
    bpy.ops.file.pack_all()
    bpy.ops.wm.save_as_mainfile(filepath=str(args.output.resolve()), compress=True)
    print(json.dumps(result, ensure_ascii=False, indent=2))
