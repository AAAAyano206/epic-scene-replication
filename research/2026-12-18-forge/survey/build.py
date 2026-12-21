"""Place one continuous measured Helsinki block around the Forge junction.

The source field was reconstructed from the licensed Helsinki 3D+ reality
mesh.  This pass changes only its rigid placement and visibility envelope.  It
does not duplicate facades or mix Blender RGBD into the measured field.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import numpy as np


SOURCE = Path("research/2026-12-16-keel/city/district.npz")
STREET = Path("research/2026-12-17-slipstream/street")
CAMERA = Path("research/2026-12-18-slipway/solve/camera.npz")
REFERENCE = np.array([82.0, 389.0, -11.91397228], np.float32)
ANCHOR = np.array([350.0, 640.0, 0.0], np.float32)
SCALE = np.float32(0.82)
YAW_DEGREES = -7.0


def digest(path: Path) -> str:
    result = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            result.update(block)
    return result.hexdigest()


def yaw_points(points: np.ndarray, angle: float) -> np.ndarray:
    result = points.astype(np.float32, copy=True)
    cosine, sine = math.cos(angle), math.sin(angle)
    x, y = result[:, 0].copy(), result[:, 1].copy()
    result[:, 0] = cosine * x - sine * y
    result[:, 1] = sine * x + cosine * y
    return result


def yaw_quaternions(source: np.ndarray, angle: float) -> np.ndarray:
    cosine, sine = math.cos(angle * 0.5), math.sin(angle * 0.5)
    w, x, y, z = source.astype(np.float32).T
    result = np.column_stack((
        cosine * w - sine * z,
        cosine * x - sine * y,
        cosine * y + sine * x,
        cosine * z + sine * w,
    ))
    result /= np.maximum(np.linalg.norm(result, axis=1, keepdims=True), 1e-8)
    return result.astype(np.float16)


def nearest_camera_distance_xy(points: np.ndarray, cameras: np.ndarray,
                               batch: int = 100_000) -> np.ndarray:
    """Distance to the sampled physical camera route, used only as a guard."""
    route = cameras[::12, :2]
    result = np.empty(len(points), np.float32)
    for start in range(0, len(points), batch):
        stop = min(len(points), start + batch)
        delta = points[start:stop, None, :2] - route[None]
        result[start:stop] = np.sqrt(np.min(np.sum(delta * delta, axis=2), axis=1))
    return result


def street_facade(path: Path, anchor: tuple[float, float, float], yaw_degrees: float,
                  scale_factor: float, calibration: tuple[float, float, float, float, float, float],
                  source_id: int) -> dict[str, np.ndarray]:
    """Rigidly place one independently reconstructed PandaSet facade once."""
    x0, slope, y0, y1, z0, _ = calibration
    reference = np.array([x0 + slope * .5 * (y0 + y1), .5 * (y0 + y1), z0], np.float32)
    angle = math.radians(yaw_degrees) - math.atan2(1.0, slope)
    with np.load(path, allow_pickle=False) as data:
        points = yaw_points(data["p"].astype(np.float32) - reference, angle) * scale_factor
        points += np.asarray(anchor, np.float32)
        scales = data["scale"].astype(np.float32) * scale_factor
        keep = (
            (points[:, 2] >= -.8) & (points[:, 2] <= 45.0)
            & (np.max(scales, axis=1) <= 1.55)
            & (data["a"].astype(np.float32) >= .025)
            & np.isfinite(points).all(axis=1)
        )
        return {
            "p": points[keep].astype(np.float32),
            "q": yaw_quaternions(data["q"][keep], angle),
            "scale": scales[keep].astype(np.float16),
            "a": data["a"][keep].astype(np.float16),
            "rgb": data["rgb"][keep].astype(np.float16),
            "source": np.full(int(keep.sum()), source_id, np.uint8),
        }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--binary", type=Path)
    parser.add_argument("--reference-x", type=float, default=float(REFERENCE[0]))
    parser.add_argument("--reference-y", type=float, default=float(REFERENCE[1]))
    parser.add_argument("--without-street-facades", action="store_true")
    args = parser.parse_args()
    with np.load(SOURCE, allow_pickle=False) as data, np.load(CAMERA, allow_pickle=False) as cam:
        angle = math.radians(YAW_DEGREES)
        reference = REFERENCE.copy()
        reference[:2] = (args.reference_x, args.reference_y)
        points = yaw_points((data["p"] - reference) * SCALE, angle) + ANCHOR
        quaternions = yaw_quaternions(data["q"], angle)
        scales = data["scale"].astype(np.float32) * SCALE
        opacity = data["a"].astype(np.float32)
        camera_xyz = cam["world"][:, :3, 3].astype(np.float32)
        route_clearance = nearest_camera_distance_xy(points, camera_xyz)

        # The measured block already contains a real street canyon.  Clear its
        # road volume using a cross rather than deleting the complete city block.
        # Dynamic road, contact shadows and all moving objects remain in Blender.
        carriageway = (
            (np.abs(points[:, 0] - 340.0) < 13.7)
            | (np.abs(points[:, 1] - 640.0) < 13.7)
        )
        camera_tube = route_clearance < 5.5
        keep = (
            ~carriageway & ~camera_tube
            & (points[:, 2] >= -1.2) & (points[:, 2] <= 95.0)
            & (np.max(scales, axis=1) <= 1.55)
            & (opacity >= .025)
            & np.isfinite(points).all(axis=1)
        )
        base = {
            "p": points[keep].astype(np.float32),
            "q": quaternions[keep],
            "scale": scales[keep].astype(np.float16),
            "a": data["a"][keep].astype(np.float16),
            "rgb": data["rgb"][keep].astype(np.float16),
            "source": np.zeros(int(keep.sum()), np.uint8),
        }
    parts = [base]
    if not args.without_street_facades:
        parts.extend((
            street_facade(
                STREET / "019.npz", (378.0, 616.0, -.4), 90.0, .78,
                (22.43, .049, 19.0, 97.0, .65, 14.0), 1,
            ),
            street_facade(
                STREET / "024.npz", (354.0, 675.0, -.2), 0.0, .82,
                (13.09, .038, 2.0, 111.0, .75, 9.2), 2,
            ),
        ))
    arrays = {key: np.concatenate([part[key] for part in parts]) for key in base}
    args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(args.output, **arrays)
    if args.binary:
        packed = np.column_stack((
            arrays["p"], arrays["scale"].astype(np.float32),
            arrays["q"].astype(np.float32), arrays["rgb"].astype(np.float32),
            arrays["a"].astype(np.float32),
        )).astype(np.float32)
        args.binary.parent.mkdir(parents=True, exist_ok=True)
        packed.tofile(args.binary)
    report = {
        "schema": "forge-continuous-measured-block-v1",
        "source": str(SOURCE),
        "source_sha256": digest(SOURCE),
        "source_gaussians": int(len(keep)),
        "kept_gaussians": int(len(arrays["p"])),
        "kept_by_source": {str(i): int((arrays["source"] == i).sum()) for i in np.unique(arrays["source"])},
        "removed_carriageway": int(carriageway.sum()),
        "removed_camera_tube": int((camera_tube & ~carriageway).sum()),
        "camera_route_minimum_clearance_m": round(float(route_clearance[keep].min()), 4),
        "world_bounds_m": {
            "minimum": arrays["p"].min(0).round(3).tolist(),
            "maximum": arrays["p"].max(0).round(3).tolist(),
        },
        "transform": {"scale": float(SCALE), "yaw_degrees": YAW_DEGREES,
                      "anchor_xyz_m": ANCHOR.tolist(),
                      "source_reference_xyz_m": reference.tolist()},
        "license": "CC BY 4.0, City of Helsinki, Helsinki 3D+ 2017",
        "classification": "measured photogrammetry field plus two unique measured ground-camera facades; no synthetic RGBD",
        "limitations": [
            "Source observations are aerial-photogrammetry derived, not a complete ground-level street-camera capture.",
            "The two ground-level facades come from different PandaSet streets, so the release is a measured-source composite rather than one physical intersection.",
            "The collision carriageway is rendered by Blender so measured static road pixels cannot cover moving objects or tyre marks.",
        ],
    }
    args.output.with_suffix(".json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False))


if __name__ == "__main__":
    main()
