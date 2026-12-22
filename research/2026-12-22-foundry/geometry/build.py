#!/usr/bin/env python3
"""Export persistent vehicle landmarks from the frozen 3-D collision state.

This deliberately exports geometry rather than painted guide pixels.  Every
point is either a centroid of vertices belonging to one wheel or an actual
vertex from the deformable Taurus shell.  The 120 Hz state is sampled at the
24 Hz delivery instants.  After the configured hold tick, the local body
surface and structure state are kept fixed while rigid pose and wheel spin
continue.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sys

import cv2 as cv
import numpy as np

cv.setNumThreads(1)

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BEARING = ROOT / "research/2026-12-22-bearing"
KEELSON = ROOT / "research/2026-12-22-keelson"
RUNTIME = ROOT / ".runtime/bearing-refit"
HIT = 6433 * 5
W, H = 1344, 624
TICKS = np.arange(0, 480, 5, dtype=np.int32)


def sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def nearest(points: np.ndarray, target: tuple[float, float, float], mask: np.ndarray) -> int:
    ids = np.flatnonzero(mask)
    if not len(ids):
        raise ValueError(f"empty mesh selection for {target}")
    return int(ids[np.argmin(np.linalg.norm(points[ids] - target, axis=1))])


def project(points: np.ndarray, eye: np.ndarray, aim: np.ndarray, lens: float) -> tuple[np.ndarray, np.ndarray]:
    forward = aim - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, np.asarray([0.0, 0.0, 1.0]))
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    relative = points - eye
    depth = relative @ forward
    focal_px = W * float(lens) / 36.0
    uv = (relative @ np.stack([right, -up], axis=1)) * (focal_px / depth[:, None])
    return (uv + np.asarray([W / 2, H / 2])).astype("f4"), depth.astype("f4")


def main() -> None:
    sys.path.insert(0, str(BEARING / "dynamics"))
    import solve  # type: ignore  # local research module

    hold_path = KEELSON / "physics/hold-input.npz"
    surface_path = RUNTIME / "buckle-feedback.npz"
    structure_path = RUNTIME / "structure-feedback.npz"
    camera_path = ROOT / ".runtime/rivet/camera.npz"
    id_path = BEARING / "inputs/ids-24.npz"
    for path in (hold_path, surface_path, structure_path, camera_path, id_path):
        if not path.is_file():
            raise FileNotFoundError(path)

    hold = np.load(hold_path, allow_pickle=False)
    surface = np.load(surface_path, allow_pickle=False)["offset"]
    structure = np.load(structure_path, allow_pickle=False)["state"]
    camera = np.load(camera_path, allow_pickle=False)
    ids = np.load(id_path, allow_pickle=False)["ids"]
    position = hold["position_m"].astype("f4")
    rotation = hold["rotation"].astype("f4")
    hold_tick = int(hold["hold_tick"])
    support = np.asarray(
        [float(row["support_z_m"]) for row in csv.DictReader((KEELSON / "physics/hold.csv").open())],
        dtype="f4",
    )

    shell = solve.Shell()
    world = solve.base_world()
    # `Shell.evaluate` also reads these world channels.  The geometry contract
    # freezes them together with the surface lattice and reduced structure.
    start = solve.HIT
    for key in ("crush", "damage"):
        world[key][start + hold_tick + 1:start + 480] = world[key][start + hold_tick]
    rest = shell.vertices[:, :3]
    material = shell.vertices[:, 8].astype(np.int16)
    paint = np.isin(material, (0, 1, 2))

    # Actual wheel meshes.  Their centroids remain separate from the deformable
    # sheet and provide stable axle endpoints through the complete roll.
    wheel_groups: list[np.ndarray] = []
    wheel_centres_local: list[np.ndarray] = []
    names: list[str] = []
    for side, sx in (("left", -1), ("right", 1)):
        for end, sy in (("rear", -1), ("front", 1)):
            group = (material == 4) & (np.sign(rest[:, 0]) == sx) & (np.sign(rest[:, 1]) == sy)
            wheel_groups.append(np.flatnonzero(group))
            wheel_centres_local.append(rest[group].mean(axis=0))
            names.append(f"wheel_{side}_{end}")

    # Persistent sheet vertices.  Rear corners, two roof rails and the damaged
    # left-door crease are selected once in the undeformed mesh and retain their
    # vertex identity for every evaluated state.
    targets: list[tuple[str, tuple[float, float, float], np.ndarray]] = []
    for label, x, z in (
        ("rear_plate_ll", -0.36, -0.12), ("rear_plate_lr", 0.36, -0.12),
        ("rear_plate_ul", -0.36, 0.20), ("rear_plate_ur", 0.36, 0.20),
    ):
        targets.append((label, (x, -2.43, z), paint))
    roof_mask = shell.top_paint
    for side, x in (("left", -0.64), ("right", 0.64)):
        for index, y in enumerate(np.linspace(-1.45, 0.35, 7)):
            targets.append((f"roof_{side}_{index}", (x, float(y), 0.67), roof_mask))
    door_mask = shell.left
    for index, y in enumerate(np.linspace(-1.30, 1.05, 7)):
        targets.append((f"left_door_crease_{index}", (-0.93, float(y), 0.02), door_mask))
    vertex_ids = np.asarray([nearest(rest, target, mask) for _, target, mask in targets], dtype=np.int32)
    names.extend(label for label, _, _ in targets)

    count = len(names)
    xyz = np.empty((len(TICKS), count, 3), dtype="f4")
    uv = np.empty((len(TICKS), count, 2), dtype="f4")
    depth = np.empty((len(TICKS), count), dtype="f4")
    visible = np.zeros((len(TICKS), count), dtype=np.uint8)
    local_xyz = np.empty_like(xyz)
    try:
        for frame, tick in enumerate(TICKS):
            source_tick = min(int(tick), hold_tick)
            field = surface[source_tick] if tick <= hold_tick else hold["frozen_surface"].astype("f4")
            state = structure[source_tick] if tick <= hold_tick else hold["frozen_structure"].astype("f4")
            panel = shell.evaluate(int(tick), field, state, world)
            # This asset has no suspension hardpoints.  Use each real tyre
            # mesh's rest centroid as the axle endpoint and carry spin as a
            # separate state.  Rotating a slightly asymmetric triangulation
            # must not make its axle centre wander.
            wheel_centres = np.stack(wheel_centres_local)
            local = np.concatenate([wheel_centres, panel[vertex_ids]], axis=0).astype("f4")
            points = local @ rotation[tick].T + position[tick]
            points[:, 2] += support[tick]
            frame_uv, frame_depth = project(
                points, camera["eye"][HIT + tick], camera["aim"][HIT + tick], camera["lens"][HIT + tick]
            )
            inside = (
                (frame_depth > 0) & (frame_uv[:, 0] >= 0) & (frame_uv[:, 0] < W)
                & (frame_uv[:, 1] >= 0) & (frame_uv[:, 1] < H)
            )
            # The object-ID pass is an occlusion observation.  Class 4 is the
            # police sedan; a small neighbourhood tolerates raster boundaries.
            for point in np.flatnonzero(inside):
                x, y = np.rint(frame_uv[point]).astype(int)
                patch = ids[frame, max(0, y - 3):min(H, y + 4), max(0, x - 3):min(W, x + 4)]
                visible[frame, point] = int(np.any(patch == 4))
            local_xyz[frame], xyz[frame], uv[frame], depth[frame] = local, points, frame_uv, frame_depth
    finally:
        shell.context.release()

    edges: list[tuple[int, int]] = [(0, 1), (2, 3)]
    edges += [(4, 5), (5, 7), (7, 6), (6, 4)]
    roof_start = 8
    for start in (roof_start, roof_start + 7):
        edges.extend((start + i, start + i + 1) for i in range(6))
    edges.extend((roof_start + i, roof_start + 7 + i) for i in range(7))
    crease_start = roof_start + 14
    edges.extend((crease_start + i, crease_start + i + 1) for i in range(6))

    np.savez_compressed(
        HERE / "target.npz",
        frame=TICKS // 5,
        physics_tick=TICKS,
        name=np.asarray(names),
        local_xyz=local_xyz,
        xyz=xyz,
        uv=uv,
        depth=depth,
        visible=visible,
        edge=np.asarray(edges, dtype=np.int32),
        wheel_spin=hold["police_spin"][TICKS].astype("f4"),
        support_z=support[TICKS],
    )
    report = {
        "schema": "foundry-geometry-target-v1",
        "frames": len(TICKS),
        "fps": 24,
        "physical_fps": 120,
        "dimensions": [W, H],
        "landmarks": count,
        "edges": len(edges),
        "hold_tick": hold_tick,
        "mean_visible_fraction": round(float(visible.mean()), 6),
        "finite": bool(np.isfinite(xyz).all() and np.isfinite(uv).all() and np.isfinite(depth).all()),
        "body_local_shape_max_change_after_hold_m": round(float(np.ptp(local_xyz[47:, 4:], axis=0).max()), 9),
        "wheel_centroid_local_drift_after_hold_m": round(float(np.ptp(local_xyz[47:, :4], axis=0).max()), 9),
        "sources": {str(p.relative_to(ROOT)): sha256(p) for p in (hold_path, surface_path, structure_path, camera_path, id_path)},
        "limits": [
            "The shell is the existing reduced-order Taurus-shaped asset, not a manufacturer CAD model.",
            "Wheel landmarks are centroids of the rendered tyre mesh; suspension hardpoints are not available.",
            "Visibility uses the frozen object-ID render and a seven-pixel raster tolerance.",
            "Projection uses the locked CG camera. Registration to the generated Light picture is a separate stage.",
        ],
    }
    if not report["finite"] or report["body_local_shape_max_change_after_hold_m"] > 1e-6:
        raise AssertionError(report)
    (HERE / "report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
