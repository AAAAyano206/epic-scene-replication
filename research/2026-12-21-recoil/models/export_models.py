#!/usr/bin/env python3
"""Export Recoil vehicles as flat, material-labelled triangle streams.

Run with Blender's Python build::

    .runtime/gl/bin/python research/2026-12-21-recoil/models/export_models.py -- police
    .runtime/gl/bin/python research/2026-12-21-recoil/models/export_models.py -- pickup

The output coordinate system is X right, Y forward, Z up.  Geometry is
triangle-expanded so the renderer can use ``glDrawArrays`` and select wheel
groups without retaining Blender's object hierarchy.
"""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import importlib.util
import json
from pathlib import Path
import sys
from types import SimpleNamespace

import bpy
from mathutils import Matrix, Vector
import numpy as np


ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / ".runtime/recoil/models"
PICKUP_SOURCE = ROOT / "research/2026-12-18-harbor/trucks/pickup-legacy.glb"
POLICE_SOURCE = ROOT / "research/2026-12-17-switchyard/vehicles/assets/sedan.glb"

TARGETS = {
    "police": (1.94, 4.96, 1.52),
    "pickup": (2.12, 5.65, 1.92),
}

# Nominal metal-body envelopes in the assembled source hierarchy. Mirrors,
# push bars, tow points and Forge detail are intentionally allowed to exceed
# these dimensions, as requested by the renderer contract.
RAW_NOMINAL = {
    "police": (1.8397557735443115 * (1.98 / 2.102),
               4.84397554397583 * (5.05 / 4.902)),
    "pickup": (1.9149596691131592, 5.30),
}

MATERIALS = {
    0: "black paint",
    1: "white paint",
    2: "pickup main paint",
    3: "glass",
    4: "tyre rubber",
    5: "chrome",
    6: "silver rim",
    7: "underbody dark metal",
    8: "black plastic/interior",
    9: "rear lamp red",
    10: "headlamp white",
    11: "police light red",
    12: "police light blue",
    13: "indicator amber",
    14: "brake disc/caliper",
    15: "plate white",
}


@dataclass(frozen=True)
class Vehicle:
    kind: str
    root: bpy.types.Object
    wheels: tuple[bpy.types.Object, ...]


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


def _forge_module():
    switchyard = ROOT / "research/2026-12-17-switchyard"
    forge_vehicles = ROOT / "research/2026-12-18-forge/vehicles"
    for folder in (str(forge_vehicles), str(switchyard)):
        if folder not in sys.path:
            sys.path.insert(0, folder)
    return _load_module("recoil_forge_vehicle_detail", forge_vehicles / "vehicles.py")


def build_police() -> Vehicle:
    switchyard = ROOT / "research/2026-12-17-switchyard/vehicles"
    if str(switchyard) not in sys.path:
        sys.path.insert(0, str(switchyard))
    fleet = _load_module("recoil_switchyard_fleet", switchyard / "fleet.py")
    car = fleet.make("police", 0, with_damage=False)
    fleet.pose(car, travel=0.0, steer=0.0, t=0.0)
    _forge_module()._police_underside(car, car.root.name)
    # Forge's differential housing was authored around an earlier collision
    # floor and reaches below the live Tevy tyre contact plane when exported
    # standalone. Lift only the additive underside package into the chassis;
    # the source shell, wheel axes and contact patch remain untouched.
    for obj in _descendants(car.root):
        if ".precision." in obj.name.lower() and obj.parent == car.root:
            obj.location.z += 0.18
    bpy.context.view_layer.update()
    return Vehicle("police", car.root, tuple(car.wheels))


def build_pickup() -> Vehicle:
    if not PICKUP_SOURCE.is_file():
        raise FileNotFoundError(
            f"missing decoded CC0 pickup {PICKUP_SOURCE}; see README.md for reconstruction"
        )
    bpy.ops.import_scene.gltf(
        filepath=str(PICKUP_SOURCE), import_pack_images=True, merge_vertices=False
    )
    root = bpy.data.objects.get("pickup-truck")
    if root is None:
        raise RuntimeError("Tevy pickup root 'pickup-truck' is missing")
    # Forge's detail dimensions are authored in each source wheel mesh's local
    # unit sphere; parenting to the unscaled pivot would make 0.86 m rims.
    wheels = tuple(bpy.data.objects.get(f"wheel_{code}_mesh") for code in ("FL", "FR", "RL", "RR"))
    if any(wheel is None for wheel in wheels):
        raise RuntimeError("Tevy pickup does not contain four independent wheel pivots")
    # Reuse Forge's additive close-up detail pass.  It attaches bed ribs and
    # wheel hardware to the original hierarchy without touching the silhouette.
    proxy = SimpleNamespace(root=root, motion=root, wheels=list(wheels))
    _forge_module()._pickup(proxy, "recoil.pickup")
    bpy.context.view_layer.update()
    return Vehicle("pickup", root, wheels)  # type: ignore[arg-type]


def _descendants(root: bpy.types.Object) -> list[bpy.types.Object]:
    return [root, *root.children_recursive]


def _wheel_group(obj: bpy.types.Object, wheels: tuple[bpy.types.Object, ...]) -> int:
    current = obj
    while current is not None:
        for index, wheel in enumerate(wheels, 1):
            if current == wheel:
                return index
        current = current.parent
    return 0


def _source_part(obj: bpy.types.Object) -> str:
    return str(obj.get("source_part", obj.name)).lower()


def _skip(obj: bpy.types.Object) -> bool:
    name = obj.name.lower()
    return ".driver." in name or name.endswith(".driver")


def material_id(kind: str, obj: bpy.types.Object, material: bpy.types.Material | None) -> int:
    """Map source/Forge material semantics to the fixed Recoil palette."""
    obj_name = obj.name.lower()
    part = _source_part(obj)
    name = material.name.lower() if material else ""
    token = f"{obj_name} {part} {name}"

    if "lightbar-red" in token or (".red" in name and "fleet.police" in name):
        return 11
    if "lightbar-blue" in token or (".blue" in name and "fleet.police" in name):
        return 12
    if any(word in token for word in ("lamp_amber", "indicator", "repeater")):
        return 13
    if any(word in token for word in ("brake_disc", "rotor", "caliper")):
        return 14
    if "plate" in token and "plate-ink" not in token and "plate-text" not in token:
        return 15
    if any(word in token for word in ("tire", "tyre")) or name == "rubber":
        return 4
    if any(word in token for word in ("rim_", "rim-", "wheel-metal", "rim-well", "spoke", ".lug-")):
        return 6
    if any(word in token for word in ("lamp_red", "lens_red", "light_rear", "tail_lamp", "taillamp")):
        return 9
    if any(word in token for word in ("light_front", "headlamp", "projector")):
        return 10
    if "lens" in token and "red" not in token:
        return 10
    if any(word in token for word in ("glass", "windshield")):
        return 3
    if any(word in token for word in ("chrome", "exhaust")):
        return 5
    if any(word in token for word in (
        "underbody", "chassis", "frame-", "crossmember", "floor-pan", "floor-rib",
        "fuel-tank", "engine-sump", "differential", "driveshaft", "heatshield",
        "axle-", "control-arm", "damper", "spring-", "coated-steel", "cast-alloy",
        "stamped-floor", "precision.exhaust", "heat-shield",
    )):
        return 7
    if kind == "police" and any(word in token for word in ("white-door", ".white", "white.paint")):
        return 1
    if kind == "police" and (
        part.startswith("bonnet_body") or
        (part.startswith("door_") and part.endswith("_body") and "paint" in name)
    ):
        return 1
    if "paint" in name:
        return 0 if kind == "police" else 2
    if any(word in token for word in (
        "trim", "panel_gap", "bumper", "interior", "leather", "fabric", "belt",
        "screen", "liner", "bushing", "pushbar", "marking", "housing", "reflector",
    )):
        return 8
    return 0 if kind == "police" else 2


def _evaluated_mesh(obj: bpy.types.Object, depsgraph):
    evaluated = obj.evaluated_get(depsgraph)
    try:
        mesh = evaluated.to_mesh(preserve_all_data_layers=True, depsgraph=depsgraph)
    except RuntimeError:
        return None, None
    return evaluated, mesh


def extract(vehicle: Vehicle):
    depsgraph = bpy.context.evaluated_depsgraph_get()
    inverse = vehicle.root.matrix_world.inverted()
    points: list[tuple[float, float, float]] = []
    normals: list[tuple[float, float, float]] = []
    materials: list[int] = []
    groups: list[int] = []
    object_names: list[str] = []

    for obj in _descendants(vehicle.root):
        if obj.type not in {"MESH", "CURVE", "FONT", "SURFACE", "META"} or _skip(obj):
            continue
        evaluated, mesh = _evaluated_mesh(obj, depsgraph)
        if mesh is None:
            continue
        try:
            mesh.calc_loop_triangles()
            transform = inverse @ evaluated.matrix_world
            normal_transform = transform.to_3x3().inverted_safe().transposed()
            corner_normals = mesh.corner_normals
            group = _wheel_group(obj, vehicle.wheels)
            slots = [slot.material for slot in obj.material_slots]
            for triangle in mesh.loop_triangles:
                if triangle.area <= 1e-14:
                    continue
                mat = slots[triangle.material_index] if triangle.material_index < len(slots) else None
                mapped = material_id(vehicle.kind, obj, mat)
                face_normal = normal_transform @ triangle.normal
                if face_normal.length_squared > 0.0:
                    face_normal.normalize()
                for loop_index in triangle.loops:
                    vertex_index = mesh.loops[loop_index].vertex_index
                    point = transform @ mesh.vertices[vertex_index].co
                    normal = normal_transform @ corner_normals[loop_index].vector
                    if normal.length_squared > 0.0:
                        normal.normalize()
                    else:
                        normal = face_normal.copy()
                    points.append(tuple(point))
                    normals.append(tuple(normal))
                    materials.append(mapped)
                    groups.append(group)
                object_names.append(obj.name)
        finally:
            evaluated.to_mesh_clear()

    if not points or len(points) % 3:
        raise RuntimeError(f"invalid triangle stream: {len(points)} vertices")
    return (
        np.asarray(points, dtype=np.float64),
        np.asarray(normals, dtype=np.float64),
        np.asarray(materials, dtype=np.uint8),
        np.asarray(groups, dtype=np.uint8),
        object_names,
    )


def normalize(vehicle: Vehicle, vertices: np.ndarray, normals: np.ndarray, groups: np.ndarray):
    width, length, height = TARGETS[vehicle.kind]
    axis_sign = np.ones(3, dtype=np.float64)
    if vehicle.kind == "pickup":
        # Tevy's glTF labels left/right and front/rear before its Y-up to
        # Blender conversion. A half-turn restores X-right/Y-forward while
        # preserving Z-up and the documented FL,FR,RL,RR order.
        axis_sign[:2] = -1.0
        vertices = vertices * axis_sign
        normals = normals * axis_sign
    wheel_points = vertices[groups > 0]
    if not len(wheel_points):
        raise RuntimeError("wheel geometry did not receive wheel group labels")

    # Mirrors may exceed nominal width. Wheels provide a stable symmetric X
    # reference and the complete accessory envelope supplies geometric center.
    non_wheel = vertices[groups == 0]
    center_x = float((wheel_points[:, 0].min() + wheel_points[:, 0].max()) * 0.5)
    center_y = float((vertices[:, 1].min() + vertices[:, 1].max()) * 0.5)
    ground = float(wheel_points[:, 2].min())

    # Nominal extents deliberately ignore mirrors and accessories. Constants
    # are measured from the source body nodes before the additive detail pass.
    if vehicle.kind == "police":
        body_z = non_wheel[non_wheel[:, 2] < 1.50]
    else:
        body_z = non_wheel
    raw_width, raw_length = RAW_NOMINAL[vehicle.kind]
    raw_height = float(body_z[:, 2].max() - ground)
    scales = np.asarray((width / raw_width, length / raw_length, height / raw_height), dtype=np.float64)

    offset = np.asarray((center_x, center_y, ground), dtype=np.float64)
    vertices = (vertices - offset) * scales
    vertices[:, 2] -= height * 0.5

    # Inverse-transpose of the diagonal coordinate scale.
    normals = normals / scales
    lengths = np.linalg.norm(normals, axis=1)
    normals /= np.maximum(lengths[:, None], 1e-12)

    centers = np.zeros((5, 3), dtype=np.float32)
    for group in range(1, 5):
        wheel = vehicle.wheels[group - 1]
        source = vehicle.root.matrix_world.inverted() @ wheel.matrix_world
        point = (np.asarray(tuple(source.translation), dtype=np.float64) * axis_sign - offset) * scales
        point[2] -= height * 0.5
        centers[group] = point.astype(np.float32)
    centers[0] = np.zeros(3, dtype=np.float32)
    return vertices.astype(np.float32), normals.astype(np.float32), centers, scales


def validate(kind: str, vertices, normals, mat, wheel, centers):
    if vertices.dtype != np.float32 or normals.dtype != np.float32:
        raise AssertionError("vertices/normals must be float32")
    if vertices.shape != normals.shape or vertices.ndim != 2 or vertices.shape[1] != 3:
        raise AssertionError("vertices/normals must have shape (N,3)")
    if len(vertices) % 3 or mat.shape != (len(vertices),) or wheel.shape != (len(vertices),):
        raise AssertionError("flat attributes do not match triangle stream")
    if centers.shape != (5, 3) or not np.isfinite(vertices).all() or not np.isfinite(normals).all():
        raise AssertionError("invalid centers or non-finite geometry")
    if set(np.unique(wheel)) != {0, 1, 2, 3, 4}:
        raise AssertionError(f"wheel groups are incomplete: {np.unique(wheel)}")
    if not set(np.unique(mat)).issubset(MATERIALS):
        raise AssertionError(f"unknown material ids: {np.unique(mat)}")
    expected_height = TARGETS[kind][2]
    tyre_bottom = min(float(vertices[wheel == group, 2].min()) for group in range(1, 5))
    if abs(tyre_bottom + expected_height * 0.5) > 1e-4:
        raise AssertionError(f"tyre bottom {tyre_bottom} != {-expected_height * 0.5}")
    normal_error = float(np.abs(np.linalg.norm(normals, axis=1) - 1.0).max())
    if normal_error > 2e-4:
        raise AssertionError(f"normal length error {normal_error}")


def export(kind: str, output_dir: Path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    vehicle = build_police() if kind == "police" else build_pickup()
    vertices, normals, mat, wheel, names = extract(vehicle)
    vertices, normals, centers, scales = normalize(vehicle, vertices, normals, wheel)
    validate(kind, vertices, normals, mat, wheel, centers)
    output_dir.mkdir(parents=True, exist_ok=True)
    destination = output_dir / f"{kind}.npz"
    np.savez_compressed(
        destination,
        vertices=vertices,
        normals=normals,
        mat=mat,
        wheel=wheel,
        centers=centers,
    )
    report = {
        "kind": kind,
        "file": str(destination.relative_to(ROOT)),
        "vertices": int(len(vertices)),
        "triangles": int(len(vertices) // 3),
        "materials": {str(int(key)): int(value) for key, value in zip(*np.unique(mat, return_counts=True))},
        "wheel_vertices": {str(group): int(np.count_nonzero(wheel == group)) for group in range(5)},
        "centers": centers.round(6).tolist(),
        "bounds": [vertices.min(axis=0).round(6).tolist(), vertices.max(axis=0).round(6).tolist()],
        "normalization_scale": scales.round(8).tolist(),
        "source_objects": len(set(names)),
    }
    (output_dir / f"{kind}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2), flush=True)
    return destination


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("kind", choices=("police", "pickup", "all"))
    parser.add_argument("--output-dir", type=Path, default=OUTPUT)
    args = parser.parse_args(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:])
    for kind in (("police", "pickup") if args.kind == "all" else (args.kind,)):
        export(kind, args.output_dir.resolve())


if __name__ == "__main__":
    main()
