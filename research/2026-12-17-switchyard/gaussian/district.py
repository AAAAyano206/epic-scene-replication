"""Measured 3D Gaussian outskirts for the Switchyard street grid.

The procedural city occupies X=-185..865 m and Y=-165..825 m. The calibrated
Helsinki reconstruction is split into two unique geographic halves. One half
forms a northern skyline and the other is rigidly rotated into an eastern
skyline. PandaSet 019 and 024 provide two street-height facade strips. No
source point is duplicated and every retained Gaussian stays outside the live
street grid plus a safety margin.
"""
from __future__ import annotations

from dataclasses import dataclass
import json
import math
import os
from pathlib import Path
from typing import Mapping

import numpy as np


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
ASSET_PATH = Path(os.environ.get(
    "SWITCHYARD_GAUSSIAN_ASSET",
    PROJECT / "research/2026-12-16-keel/city/district.npz",
))
STREET_ROOT = Path(os.environ.get(
    "SWITCHYARD_GAUSSIAN_STREET_ROOT",
    PROJECT / "research/2026-12-17-slipstream/street",
))
FACADE_PATHS = (STREET_ROOT / "019.npz", STREET_ROOT / "024.npz")


@dataclass(frozen=True)
class Placement:
    """Rigid/similarity transforms measured in the Switchyard metre frame."""

    protected_x_min_m: float = -205.0
    protected_x_max_m: float = 885.0
    protected_y_min_m: float = -185.0
    protected_y_max_m: float = 845.0
    minimum_world_z_m: float = -1.25
    maximum_scale_m: float = 1.2

    north_x_offset_m: float = 500.0
    north_y_offset_m: float = 950.0
    north_z_offset_m: float = 0.0

    east_x_offset_m: float = 1295.0
    east_y_offset_m: float = 660.0
    east_z_offset_m: float = 0.0
    east_yaw_deg: float = -90.0

    facade_019_x_m: float = 300.0
    facade_019_y_m: float = 866.0
    facade_019_z_m: float = 0.0
    facade_019_scale: float = 1.8
    facade_024_x_m: float = 900.0
    facade_024_y_m: float = 500.0
    facade_024_z_m: float = 0.0
    facade_024_scale: float = 1.8


DEFAULT_PLACEMENT = Placement()


def _require_keys(data: Mapping[str, np.ndarray]) -> None:
    expected = {"p": (3,), "q": (4,), "scale": (3,), "a": (), "rgb": (3,)}
    missing = sorted(set(expected).difference(data))
    if missing:
        raise ValueError(f"Gaussian archive is missing arrays: {missing}")
    count = int(data["p"].shape[0])
    for name, tail in expected.items():
        if data[name].shape != (count, *tail):
            raise ValueError(
                f"Gaussian array {name!r} has shape {data[name].shape}, expected {(count, *tail)}"
            )


def _yaw_points(points: np.ndarray, yaw: float) -> np.ndarray:
    cosine, sine = math.cos(yaw), math.sin(yaw)
    result = points.astype(np.float32, copy=True)
    x, y = result[:, 0].copy(), result[:, 1].copy()
    result[:, 0] = cosine * x - sine * y
    result[:, 1] = sine * x + cosine * y
    return result


def _yaw_quaternions(quaternions: np.ndarray, yaw: float) -> np.ndarray:
    """Premultiply WXYZ Gaussian rotations by a world-space Z yaw."""
    source = quaternions.astype(np.float32, copy=False)
    half_cosine, half_sine = math.cos(0.5 * yaw), math.sin(0.5 * yaw)
    w, x, y, z = source.T
    result = np.column_stack((
        half_cosine * w - half_sine * z,
        half_cosine * x - half_sine * y,
        half_cosine * y + half_sine * x,
        half_cosine * z + half_sine * w,
    ))
    result /= np.maximum(np.linalg.norm(result, axis=1, keepdims=True), 1.0e-8)
    return result.astype(np.float16)


def _outside_protected(points: np.ndarray, placement: Placement) -> np.ndarray:
    inside_x = (points[:, 0] >= placement.protected_x_min_m) & (
        points[:, 0] <= placement.protected_x_max_m
    )
    inside_y = (points[:, 1] >= placement.protected_y_min_m) & (
        points[:, 1] <= placement.protected_y_max_m
    )
    return ~(inside_x & inside_y)


def _valid(points: np.ndarray, scales: np.ndarray, placement: Placement) -> np.ndarray:
    return (
        _outside_protected(points, placement)
        & (points[:, 2] >= placement.minimum_world_z_m)
        & (np.max(scales.astype(np.float32), axis=1) <= placement.maximum_scale_m)
        & np.isfinite(points).all(axis=1)
        & np.isfinite(scales).all(axis=1)
    )


def _select(source: Mapping[str, np.ndarray], points: np.ndarray,
            quaternions: np.ndarray, mask: np.ndarray) -> dict[str, np.ndarray]:
    return {
        "p": points[mask].astype(np.float32, copy=False),
        "q": quaternions[mask].astype(np.float16, copy=False),
        "scale": source["scale"][mask].copy(),
        "a": source["a"][mask].copy(),
        "rgb": source["rgb"][mask].copy(),
    }


def _helsinki_banks(path: Path, placement: Placement) -> list[dict[str, np.ndarray]]:
    with np.load(path, allow_pickle=False) as source:
        _require_keys(source)
        original = source["p"].astype(np.float32, copy=False)
        original_scale = source["scale"]

        north_source = original[:, 0] < 0.0
        north_points = original.astype(np.float32, copy=True)
        north_points += np.array([
            placement.north_x_offset_m,
            placement.north_y_offset_m,
            placement.north_z_offset_m,
        ], dtype=np.float32)
        north_keep = north_source & _valid(north_points, original_scale, placement)
        north = _select(source, north_points, source["q"], north_keep)

        east_source = ~north_source
        yaw = math.radians(placement.east_yaw_deg)
        east_points = _yaw_points(original, yaw)
        east_points += np.array([
            placement.east_x_offset_m,
            placement.east_y_offset_m,
            placement.east_z_offset_m,
        ], dtype=np.float32)
        east_quaternions = _yaw_quaternions(source["q"], yaw)
        east_keep = east_source & _valid(east_points, original_scale, placement)
        east = _select(source, east_points, east_quaternions, east_keep)
    return [north, east]


def _facade(path: Path, target_xy: tuple[float, float], scale_factor: float,
            target: str, placement: Placement) -> dict[str, np.ndarray]:
    capture_path = path.with_name(path.stem + "-capture.json")
    if not path.is_file() or not capture_path.is_file():
        raise FileNotFoundError(f"Street-camera 3DGS input is missing: {path}")
    calibration = json.loads(capture_path.read_text(encoding="utf-8"))["calibration"]
    x0, slope, y0, y1, z0, _ = map(float, calibration)
    middle_y = 0.5 * (y0 + y1)
    reference = np.array([x0 + slope * middle_y, middle_y], dtype=np.float32)
    line_angle = math.atan2(1.0, slope)
    yaw = -line_angle if target == "north" else math.pi / 2.0 - line_angle
    with np.load(path, allow_pickle=False) as source:
        _require_keys(source)
        centred = source["p"].astype(np.float32, copy=True)
        centred[:, :2] -= reference
        centred[:, 2] -= np.float32(z0)
        points = _yaw_points(centred, yaw) * np.float32(scale_factor)
        points += np.array([target_xy[0], target_xy[1], 0.0], dtype=np.float32)
        quaternions = _yaw_quaternions(source["q"], yaw)
        scales = (source["scale"].astype(np.float32) * np.float32(scale_factor)).astype(np.float16)
        keep = _valid(points, scales, placement)
        return {
            "p": points[keep],
            "q": quaternions[keep],
            "scale": scales[keep],
            "a": source["a"][keep].copy(),
            "rgb": source["rgb"][keep].copy(),
        }


def load_placed_numpy(
    path: Path | str = ASSET_PATH,
    placement: Placement = DEFAULT_PLACEMENT,
    *,
    include_facades: bool = True,
) -> dict[str, np.ndarray]:
    """Load the unique measured outskirts in Switchyard world coordinates."""
    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(f"3DGS asset not found at {path}")
    parts = _helsinki_banks(path, placement)
    if include_facades:
        parts.extend((
            _facade(
                STREET_ROOT / "019.npz",
                (placement.facade_019_x_m, placement.facade_019_y_m),
                placement.facade_019_scale,
                "north",
                placement,
            ),
            _facade(
                STREET_ROOT / "024.npz",
                (placement.facade_024_x_m, placement.facade_024_y_m),
                placement.facade_024_scale,
                "east",
                placement,
            ),
        ))
    arrays = {
        name: np.concatenate([part[name] for part in parts], axis=0)
        for name in ("p", "q", "scale", "a", "rgb")
    }
    if not len(arrays["p"]):
        raise ValueError("Placement removed every Gaussian")
    return arrays


def blender_camera_packet(
    matrix_world: np.ndarray,
    lens_mm: float,
    width: int,
    height: int,
    *,
    sensor_width_mm: float = 36.0,
    shift_x: float = 0.0,
    shift_y: float = 0.0,
    pixel_aspect_x: float = 1.0,
    pixel_aspect_y: float = 1.0,
) -> tuple[np.ndarray, np.ndarray]:
    """Convert Blender camera world space to gsplat's OpenCV convention."""
    matrix_world = np.asarray(matrix_world, dtype=np.float64)
    if matrix_world.shape != (4, 4):
        raise ValueError(f"matrix_world must be 4x4, got {matrix_world.shape}")
    if width <= 0 or height <= 0 or lens_mm <= 0 or sensor_width_mm <= 0:
        raise ValueError("Camera dimensions, focal length and sensor width must be positive")
    if pixel_aspect_x <= 0 or pixel_aspect_y <= 0:
        raise ValueError("Pixel aspect values must be positive")
    blender_to_cv = np.diag([1.0, -1.0, -1.0, 1.0])
    view = blender_to_cv @ np.linalg.inv(matrix_world)
    focal_x = float(lens_mm) * float(width) / float(sensor_width_mm)
    focal_y = focal_x * float(pixel_aspect_x) / float(pixel_aspect_y)
    intrinsics = np.array([
        [focal_x, 0.0, float(width) * (0.5 - float(shift_x))],
        [0.0, focal_y, float(height) * (0.5 + float(shift_y))],
        [0.0, 0.0, 1.0],
    ], dtype=np.float32)
    return view.astype(np.float32), intrinsics


def write_camera_packet(camera: object, scene: object, path: Path | str, frame: int) -> Path:
    """Write the live Blender camera after scene frame evaluation."""
    scale = float(scene.render.resolution_percentage) / 100.0
    width = int(round(scene.render.resolution_x * scale))
    height = int(round(scene.render.resolution_y * scale))
    data = camera.data
    view, intrinsics = blender_camera_packet(
        np.asarray(camera.matrix_world, dtype=np.float64),
        float(data.lens),
        width,
        height,
        sensor_width_mm=float(data.sensor_width),
        shift_x=float(data.shift_x),
        shift_y=float(data.shift_y),
        pixel_aspect_x=float(scene.render.pixel_aspect_x),
        pixel_aspect_y=float(scene.render.pixel_aspect_y),
    )
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        output,
        frame=np.int32(frame),
        width=np.int32(width),
        height=np.int32(height),
        view=view,
        K=intrinsics,
        matrix_world=np.asarray(camera.matrix_world, dtype=np.float32),
        lens_mm=np.float32(data.lens),
    )
    return output


class GaussianDistrict:
    """CUDA-backed gsplat renderer with a NumPy-only construction path."""

    def __init__(self, path: Path | str = ASSET_PATH,
                 placement: Placement = DEFAULT_PLACEMENT,
                 device: str = "cuda", *, include_facades: bool = True) -> None:
        try:
            import torch
            from gsplat import rasterization
        except ImportError as exc:
            raise RuntimeError(
                "GaussianDistrict requires PyTorch and gsplat 1.5.3 in the render environment"
            ) from exc
        arrays = load_placed_numpy(path, placement, include_facades=include_facades)
        self.torch = torch
        self.rasterization = rasterization
        self.device = device
        self.count = int(arrays["p"].shape[0])
        self.means = torch.as_tensor(arrays["p"], dtype=torch.float32, device=device)
        self.quats = torch.as_tensor(arrays["q"], dtype=torch.float32, device=device)
        self.scales = torch.as_tensor(arrays["scale"], dtype=torch.float32, device=device)
        self.opacities = torch.as_tensor(arrays["a"], dtype=torch.float32, device=device)
        self.colors = torch.as_tensor(arrays["rgb"], dtype=torch.float32, device=device)

    def render(self, view: np.ndarray, intrinsics: np.ndarray, width: int, height: int,
               *, near_plane_m: float = 0.5, far_plane_m: float = 1100.0):
        torch = self.torch
        view_tensor = torch.as_tensor(view, dtype=torch.float32, device=self.device)[None]
        k_tensor = torch.as_tensor(intrinsics, dtype=torch.float32, device=self.device)[None]
        with torch.inference_mode():
            result, alpha, _ = self.rasterization(
                self.means, self.quats, self.scales, self.opacities, self.colors,
                view_tensor, k_tensor, int(width), int(height),
                near_plane=float(near_plane_m), far_plane=float(far_plane_m),
                packed=True, render_mode="RGB+ED", rasterize_mode="antialiased",
            )
        rgba_depth = result[0].float().cpu().numpy()
        coverage = alpha[0, ..., 0].float().cpu().numpy()
        return rgba_depth[..., :3], coverage, rgba_depth[..., 3]
