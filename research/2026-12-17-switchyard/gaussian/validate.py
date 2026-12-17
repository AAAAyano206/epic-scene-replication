"""Offline asset, placement and exact A-camera projection validation."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))
from gaussian.district import (
    ASSET_PATH,
    DEFAULT_PLACEMENT,
    STREET_ROOT,
    _facade,
    _helsinki_banks,
    load_placed_numpy,
)
from gaussian.packets import events, packet


EXPECTED_HASHES = {
    ASSET_PATH: "0ff291002b062d3aaf0b6d77ded8fc62f441d9a9c149860e8159ae9b14c40016",
    STREET_ROOT / "019.npz": "223f56b31230d4f3aaf693af10fccfb48a613b7e8da5ee8a960956a3514be44d",
    STREET_ROOT / "024.npz": "5b321bb103792d297763862b21f19fa976aeffb11798b84d7e99067407894d19",
}
SAMPLE_FRAMES = (0, 180, 354, 600, 861, 1100, 1373, 1500, 1535)


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def segment_distance(points: np.ndarray, route: np.ndarray) -> np.ndarray:
    best = np.full(len(points), np.inf, dtype=np.float32)
    for start, end in zip(route[:-1], route[1:]):
        edge = end - start
        amount = np.clip(((points - start) @ edge) / (edge @ edge), 0.0, 1.0)
        closest = start + amount[:, None] * edge
        best = np.minimum(best, np.linalg.norm(points - closest, axis=1))
    return best


def projected_count(points: np.ndarray, values: dict[str, np.ndarray]) -> int:
    homogeneous = np.column_stack((points, np.ones(len(points), dtype=np.float32)))
    camera = homogeneous @ values["view"].T
    depth = camera[:, 2]
    intrinsics = values["K"]
    x = camera[:, 0] * intrinsics[0, 0] / depth + intrinsics[0, 2]
    y = camera[:, 1] * intrinsics[1, 1] / depth + intrinsics[1, 2]
    visible = (
        (depth > 0.5)
        & (depth < 1100.0)
        & (x >= 0.0)
        & (x < int(values["width"]))
        & (y >= 0.0)
        & (y < int(values["height"]))
    )
    return int(visible.sum())


def main() -> None:
    hashes = {str(path.relative_to(HERE.parents[2])): digest(path) for path in EXPECTED_HASHES}
    for path, expected in EXPECTED_HASHES.items():
        if digest(path) != expected:
            raise AssertionError(f"Unexpected source hash for {path}")

    north, east = _helsinki_banks(ASSET_PATH, DEFAULT_PLACEMENT)
    facade_019 = _facade(
        STREET_ROOT / "019.npz",
        (DEFAULT_PLACEMENT.facade_019_x_m, DEFAULT_PLACEMENT.facade_019_y_m),
        DEFAULT_PLACEMENT.facade_019_scale,
        "north",
        DEFAULT_PLACEMENT,
    )
    facade_024 = _facade(
        STREET_ROOT / "024.npz",
        (DEFAULT_PLACEMENT.facade_024_x_m, DEFAULT_PLACEMENT.facade_024_y_m),
        DEFAULT_PLACEMENT.facade_024_scale,
        "east",
        DEFAULT_PLACEMENT,
    )
    arrays = load_placed_numpy()
    points = arrays["p"]
    if len(points) < 900_000:
        raise AssertionError(f"Placement retained too few Gaussians: {len(points)}")
    placement = DEFAULT_PLACEMENT
    inside = (
        (points[:, 0] >= placement.protected_x_min_m)
        & (points[:, 0] <= placement.protected_x_max_m)
        & (points[:, 1] >= placement.protected_y_min_m)
        & (points[:, 1] <= placement.protected_y_max_m)
    )
    if inside.any():
        raise AssertionError(f"{int(inside.sum())} Gaussians entered the protected city rectangle")
    if not all(np.isfinite(value).all() for value in arrays.values()):
        raise AssertionError("Placed asset contains non-finite values")
    quaternion_error = np.abs(np.linalg.norm(arrays["q"].astype(np.float32), axis=1) - 1.0)
    if float(quaternion_error.max()) > 0.002:
        raise AssertionError("Placed Gaussian rotations are not unit quaternions")

    route = np.array([
        [0.0, -120.0], [0.0, 300.0], [340.0, 300.0],
        [340.0, 640.0], [430.0, 640.0],
    ], dtype=np.float32)
    route_clearance = segment_distance(points[:, :2], route)
    if float(route_clearance.min()) < 180.0:
        raise AssertionError(f"Measured outskirts are too close to the route: {route_clearance.min()}")

    state = np.load(ROOT / "physics/state.npz", allow_pickle=False)["state"]
    action_events = events()
    projections = {}
    for frame in SAMPLE_FRAMES:
        values = packet(state, action_events, frame, 320, 140)
        count = projected_count(points, values)
        projections[str(frame)] = {
            "gaussians_in_frustum": count,
            "eye_m": values["eye"].round(3).tolist(),
            "lens_mm": round(float(values["lens_mm"]), 3),
        }
    # The GS is deliberately an *outlying* plate: nearby procedural buildings
    # fill a turn when the lens is pitched into the street, while measured
    # splats supply the open skyline on long axes.  Requiring splats in every
    # sample would encourage moving measured geometry inside the protected
    # physical grid.  Instead verify useful coverage on most representative
    # views and record every low-coverage turn explicitly in the report.
    coverage = np.asarray([
        value["gaussians_in_frustum"] for value in projections.values()
    ])
    if int(np.count_nonzero(coverage >= 10_000)) < 7 or float(np.median(coverage)) < 50_000:
        raise AssertionError(f"Insufficient A-camera skyline coverage: {projections}")

    component_counts = {
        "helsinki_unique_north_half": len(north["p"]),
        "helsinki_unique_east_half": len(east["p"]),
        "pandaset_019_north_facade": len(facade_019["p"]),
        "pandaset_024_east_facade": len(facade_024["p"]),
    }
    report = {
        "schema": "switchyard-measured-outskirts-validation-v1",
        "source_sha256": hashes,
        "source_gaussians": 1_494_489,
        "placed_gaussians": len(points),
        "placed_components": component_counts,
        "retained_fraction": round(len(points) / 1_494_489, 6),
        "world_extent_m": {
            "minimum": points.min(axis=0).round(4).tolist(),
            "maximum": points.max(axis=0).round(4).tolist(),
        },
        "protected_city_rectangle_m": {
            "x": [placement.protected_x_min_m, placement.protected_x_max_m],
            "y": [placement.protected_y_min_m, placement.protected_y_max_m],
        },
        "minimum_route_clearance_m": round(float(route_clearance.min()), 3),
        "maximum_gaussian_axis_m": round(float(arrays["scale"].astype(np.float32).max()), 4),
        "maximum_quaternion_norm_error": round(float(quaternion_error.max()), 7),
        "camera_convention": "OpenCV +Z forward, +X right, +Y down",
        "a_camera_projection_samples": projections,
        "a_camera_samples_at_least_10000": int(np.count_nonzero(coverage >= 10_000)),
        "a_camera_median_gaussians_in_frustum": int(np.median(coverage)),
        "cuda_raster": "pending remote 5090 render; offline validation covers placement and projection",
    }
    (HERE / "validation.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
