"""Validate the tracked source, placement and camera convention without CUDA."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np

from district import ASSET_PATH, DEFAULT_PLACEMENT, blender_camera_packet, load_placed_numpy


HERE = Path(__file__).resolve().parent
EXPECTED_SHA256 = "0ff291002b062d3aaf0b6d77ded8fc62f441d9a9c149860e8159ae9b14c40016"


def digest(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def camera_matrix(location: tuple[float, float, float]) -> np.ndarray:
    # Blender camera looking along +Y, with +Z as image up.  Its local -Z axis
    # is world +Y, local +Y is world +Z and local +X is world +X.
    matrix = np.eye(4, dtype=np.float64)
    matrix[:3, :3] = np.array(
        [[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]], dtype=np.float64
    )
    matrix[:3, 3] = location
    return matrix


def project(points: np.ndarray, view: np.ndarray, intrinsics: np.ndarray) -> np.ndarray:
    homogeneous = np.column_stack((points, np.ones(len(points), dtype=np.float32)))
    camera = np.einsum("ij,nj->ni", view, homogeneous)[:, :3]
    pixels = np.einsum("ij,nj->ni", intrinsics, camera)
    return pixels[:, :2] / pixels[:, 2:3]


def main() -> None:
    source_hash = digest(ASSET_PATH)
    if source_hash != EXPECTED_SHA256:
        raise AssertionError(f"Unexpected district hash {source_hash}")
    arrays = load_placed_numpy()
    count = len(arrays["p"])
    if count < 600_000:
        raise AssertionError(f"Placement retained too few Gaussians: {count}")
    if not np.all(np.abs(arrays["p"][:, 0]) >= DEFAULT_PLACEMENT.road_half_width_m):
        raise AssertionError("A Gaussian entered the protected road corridor")
    if not all(np.isfinite(array).all() for array in arrays.values()):
        raise AssertionError("Placed asset contains a non-finite value")
    quat_norm = np.linalg.norm(arrays["q"].astype(np.float32), axis=1)
    if float(np.max(np.abs(quat_norm - 1.0))) > 0.01:
        raise AssertionError("Stored Gaussian rotations are not unit quaternions")

    width, height = 1280, 560
    first_view, intrinsics = blender_camera_packet(
        camera_matrix((0.0, 1110.0, 3.0)), 30.0, width, height
    )
    second_view, _ = blender_camera_packet(
        camera_matrix((4.0, 1110.0, 3.0)), 30.0, width, height
    )
    points = np.array([[-24.0, 1240.0, 9.0], [25.0, 1300.0, 18.0]], dtype=np.float32)
    first_pixels = project(points, first_view, intrinsics)
    second_pixels = project(points, second_view, intrinsics)
    parallax = np.linalg.norm(second_pixels - first_pixels, axis=1)
    if float(np.min(parallax)) < 20.0:
        raise AssertionError(f"Expected visible parallax, measured {parallax}")

    report = {
        "schema": "breakline-helsinki-3dgs-validation-v1",
        "source_sha256": source_hash,
        "source_gaussians": {
            "helsinki_aerial_survey": 1_185_143,
            "pandaset_019_street_cameras": 145_044,
            "pandaset_024_street_cameras": 164_302,
            "total": 1_494_489,
        },
        "placed_gaussians": count,
        "retained_fraction": round(count / 1_494_489, 6),
        "world_extent_m": {
            "minimum": arrays["p"].min(axis=0).round(4).tolist(),
            "maximum": arrays["p"].max(axis=0).round(4).tolist(),
        },
        "protected_road_half_width_m": DEFAULT_PLACEMENT.road_half_width_m,
        "camera_convention": "OpenCV +Z forward, +X right, +Y down",
        "test_parallax_pixels": parallax.round(3).tolist(),
        "cuda_raster": "not run on the local Mac; run render.py in the gsplat CUDA environment",
    }
    (HERE / "validation.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
