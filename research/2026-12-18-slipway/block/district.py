"""Camera-calibrated measured Gaussian block for the Slipway collision.

The live collision remains in Blender.  This module places three licensed,
measured Gaussian sources around it and exports premultiplied colour, alpha and
expected depth from the exact animated Blender camera.  The central road is
kept clear so a camera plate cannot cover a vehicle or a physics contact.
"""
from __future__ import annotations

from dataclasses import dataclass
import math
from pathlib import Path
from typing import Mapping

import numpy as np


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
HELSINKI = PROJECT / "research/2026-12-16-keel/city/district.npz"
PANDASET = PROJECT / "research/2026-12-17-slipstream/street"


@dataclass(frozen=True)
class Placement:
    """Transforms into the Switchyard metre frame around the final junction."""

    junction_x_m: float = 350.0
    junction_y_m: float = 640.0
    helsinki_scale: float = 0.82
    helsinki_yaw_deg: float = -7.0
    # Robust source references recorded from the immutable measured archive.
    helsinki_reference_x_m: float = -66.32152557
    helsinki_reference_y_m: float = 184.24330139
    helsinki_ground_z_m: float = -11.91397228
    maximum_axis_m: float = 1.55
    minimum_opacity: float = 0.025

    # Physics foreground clearance.  Low measured surfaces are removed from a
    # wider rectangle while upper facade points are kept only outside the core.
    clear_x_min_m: float = 294.0
    clear_x_max_m: float = 430.0
    clear_y_min_m: float = 594.0
    clear_y_max_m: float = 676.0
    # The high camera crosses this rectangle after frame 7446.  Clearing the
    # complete vertical column removes the whole photogrammetry building rather
    # than letting its upper storeys sweep across the lens.
    clear_height_m: float = 1000.0

    facade_019_x_m: float = 348.0
    # Sequence 019 closes the distant southern street opening seen during both
    # contacts.  It is not duplicated on the rear/northern side.
    # Keep it beyond the complete animated camera envelope.  The first camera
    # travels through y=574, so an earlier 574 m placement put the lens inside
    # the facade during frames 6169--6211.
    facade_019_y_m: float = 525.0
    facade_019_z_m: float = -0.4
    facade_019_yaw_deg: float = 0.0
    facade_019_scale: float = 0.78
    facade_024_x_m: float = 404.0
    facade_024_y_m: float = 638.0
    facade_024_z_m: float = -0.2
    facade_024_yaw_deg: float = 90.0
    facade_024_scale: float = 0.82


DEFAULT = Placement()


def _require(data: Mapping[str, np.ndarray]) -> None:
    shapes = {"p": (3,), "q": (4,), "scale": (3,), "a": (), "rgb": (3,)}
    count = len(data["p"])
    for key, tail in shapes.items():
        if key not in data or data[key].shape != (count, *tail):
            raise ValueError(f"invalid Gaussian array {key}: {data.get(key, None)}")


def _yaw_points(points: np.ndarray, angle: float) -> np.ndarray:
    result = points.astype(np.float32, copy=True)
    cosine, sine = math.cos(angle), math.sin(angle)
    x, y = result[:, 0].copy(), result[:, 1].copy()
    result[:, 0] = cosine * x - sine * y
    result[:, 1] = sine * x + cosine * y
    return result


def _yaw_quaternions(quaternions: np.ndarray, angle: float) -> np.ndarray:
    source = quaternions.astype(np.float32, copy=False)
    cosine, sine = math.cos(angle * 0.5), math.sin(angle * 0.5)
    w, x, y, z = source.T
    result = np.column_stack((
        cosine * w - sine * z,
        cosine * x - sine * y,
        cosine * y + sine * x,
        cosine * z + sine * w,
    ))
    result /= np.maximum(np.linalg.norm(result, axis=1, keepdims=True), 1.0e-8)
    return result.astype(np.float16)


def _part(data: Mapping[str, np.ndarray], points: np.ndarray,
          quaternions: np.ndarray, scales: np.ndarray, keep: np.ndarray,
          source_id: int) -> dict[str, np.ndarray]:
    return {
        "p": points[keep].astype(np.float32),
        "q": quaternions[keep].astype(np.float16),
        "scale": scales[keep].astype(np.float16),
        "a": data["a"][keep].astype(np.float16),
        "rgb": data["rgb"][keep].astype(np.float16),
        "source": np.full(int(keep.sum()), source_id, dtype=np.uint8),
    }


def _helsinki(path: Path, placement: Placement) -> dict[str, np.ndarray]:
    with np.load(path, allow_pickle=False) as data:
        _require(data)
        points = data["p"].astype(np.float32, copy=True)
        points -= np.array([
            placement.helsinki_reference_x_m,
            placement.helsinki_reference_y_m,
            placement.helsinki_ground_z_m,
        ], dtype=np.float32)
        angle = math.radians(placement.helsinki_yaw_deg)
        points = _yaw_points(points, angle) * np.float32(placement.helsinki_scale)
        points += np.array([
            placement.junction_x_m,
            placement.junction_y_m,
            0.0,
        ], dtype=np.float32)
        scales = data["scale"].astype(np.float32) * placement.helsinki_scale
        quaternions = _yaw_quaternions(data["q"], angle)
        in_core = (
            (points[:, 0] >= placement.clear_x_min_m)
            & (points[:, 0] <= placement.clear_x_max_m)
            & (points[:, 1] >= placement.clear_y_min_m)
            & (points[:, 1] <= placement.clear_y_max_m)
            & (points[:, 2] <= placement.clear_height_m)
        )
        keep = (
            ~in_core
            & (points[:, 2] >= -1.2)
            & (np.max(scales, axis=1) <= placement.maximum_axis_m)
            & (data["a"].astype(np.float32) >= placement.minimum_opacity)
            & np.isfinite(points).all(axis=1)
        )
        return _part(data, points, quaternions, scales, keep, 0)


def _facade(path: Path, *, anchor: tuple[float, float, float], yaw_deg: float,
            scale_factor: float, source_id: int, placement: Placement,
            calibration: tuple[float, float, float, float, float, float]) -> dict[str, np.ndarray]:
    x0, slope, y0, y1, z0, _ = calibration
    middle_y = 0.5 * (y0 + y1)
    reference = np.array([x0 + slope * middle_y, middle_y, z0], dtype=np.float32)
    # Source facade tangent is (slope, 1).  Rotate it onto the requested world
    # tangent, preserving the trained metric aspect with a similarity scale.
    source_angle = math.atan2(1.0, slope)
    angle = math.radians(yaw_deg) - source_angle
    with np.load(path, allow_pickle=False) as data:
        _require(data)
        points = data["p"].astype(np.float32, copy=True) - reference
        points = _yaw_points(points, angle) * np.float32(scale_factor)
        points += np.asarray(anchor, dtype=np.float32)
        scales = data["scale"].astype(np.float32) * scale_factor
        quaternions = _yaw_quaternions(data["q"], angle)
        keep = (
            (points[:, 2] >= -0.8)
            & (np.max(scales, axis=1) <= placement.maximum_axis_m)
            & (data["a"].astype(np.float32) >= placement.minimum_opacity)
            & np.isfinite(points).all(axis=1)
        )
        return _part(data, points, quaternions, scales, keep, source_id)


def load_placed_numpy(placement: Placement = DEFAULT) -> dict[str, np.ndarray]:
    """Return the measured block in the exact Switchyard world frame."""

    parts = [
        _helsinki(HELSINKI, placement),
        _facade(
            PANDASET / "019.npz",
            anchor=(placement.facade_019_x_m, placement.facade_019_y_m, placement.facade_019_z_m),
            yaw_deg=placement.facade_019_yaw_deg,
            scale_factor=placement.facade_019_scale,
            source_id=1,
            placement=placement,
            calibration=(22.43, 0.049, 19.0, 97.0, 0.65, 14.0),
        ),
        _facade(
            PANDASET / "024.npz",
            anchor=(placement.facade_024_x_m, placement.facade_024_y_m, placement.facade_024_z_m),
            yaw_deg=placement.facade_024_yaw_deg,
            scale_factor=placement.facade_024_scale,
            source_id=2,
            placement=placement,
            calibration=(13.09, 0.038, 2.0, 111.0, 0.75, 9.2),
        ),
    ]
    return {
        key: np.concatenate([part[key] for part in parts], axis=0)
        for key in ("p", "q", "scale", "a", "rgb", "source")
    }


def blender_camera_packet(matrix_world: np.ndarray, lens_mm: float, width: int,
                          height: int, sensor_width_mm: float = 36.0) -> tuple[np.ndarray, np.ndarray]:
    """Convert Blender -Z-forward camera pose to OpenCV +Z-forward view/K."""

    matrix_world = np.asarray(matrix_world, dtype=np.float64)
    if matrix_world.shape != (4, 4):
        raise ValueError(f"matrix_world must be 4x4, got {matrix_world.shape}")
    blender_to_cv = np.diag([1.0, -1.0, -1.0, 1.0])
    view = blender_to_cv @ np.linalg.inv(matrix_world)
    focal = float(lens_mm) * float(width) / float(sensor_width_mm)
    intrinsics = np.array([
        [focal, 0.0, width * 0.5],
        [0.0, focal, height * 0.5],
        [0.0, 0.0, 1.0],
    ], dtype=np.float32)
    return view.astype(np.float32), intrinsics


class GaussianBlock:
    """CUDA gsplat renderer with a CPU-only placement path."""

    def __init__(self, device: str = "cuda", placement: Placement = DEFAULT) -> None:
        try:
            import torch
            from gsplat import rasterization
        except ImportError as exc:
            raise RuntimeError("PyTorch and gsplat 1.5.3 are required for rendering") from exc
        arrays = load_placed_numpy(placement)
        self.torch = torch
        self.rasterization = rasterization
        self.device = device
        self.count = len(arrays["p"])
        self.means = torch.as_tensor(arrays["p"], dtype=torch.float32, device=device)
        self.quats = torch.as_tensor(arrays["q"], dtype=torch.float32, device=device)
        self.scales = torch.as_tensor(arrays["scale"], dtype=torch.float32, device=device)
        self.opacities = torch.as_tensor(arrays["a"], dtype=torch.float32, device=device)
        self.colors = torch.as_tensor(arrays["rgb"], dtype=torch.float32, device=device)

    def render(self, view: np.ndarray, intrinsics: np.ndarray, width: int, height: int):
        torch = self.torch
        with torch.inference_mode():
            result, alpha, _ = self.rasterization(
                self.means, self.quats, self.scales, self.opacities, self.colors,
                torch.as_tensor(view, dtype=torch.float32, device=self.device)[None],
                torch.as_tensor(intrinsics, dtype=torch.float32, device=self.device)[None],
                int(width), int(height), near_plane=0.25, far_plane=900.0,
                packed=True, render_mode="RGB+ED", rasterize_mode="antialiased",
            )
        values = result[0].float().cpu().numpy()
        coverage = alpha[0, ..., 0].float().cpu().numpy()
        return values[..., :3], coverage, values[..., 3]


class TorchPointBlock:
    """CUDA fallback when the gsplat extension is unavailable.

    It keeps trained Gaussian centres, opacity, colour and projected scale, then
    performs a depth-aware 3x3 Gaussian forward splat with native torch CUDA
    operations.  It is intentionally labelled as a fallback because it does
    not evaluate full anisotropic covariance.
    """

    def __init__(self, device: str = "cuda", placement: Placement = DEFAULT) -> None:
        import torch
        arrays = load_placed_numpy(placement)
        self.torch = torch
        self.device = device
        self.count = len(arrays["p"])
        self.means = torch.as_tensor(arrays["p"], dtype=torch.float32, device=device)
        self.scales = torch.as_tensor(
            arrays["scale"].astype(np.float32).max(axis=1), dtype=torch.float32, device=device
        )
        self.opacities = torch.as_tensor(arrays["a"], dtype=torch.float32, device=device)
        self.colors = torch.as_tensor(arrays["rgb"], dtype=torch.float32, device=device)

    def render(self, view: np.ndarray, intrinsics: np.ndarray, width: int, height: int):
        torch = self.torch
        pixels = int(width) * int(height)
        with torch.inference_mode():
            rotation = torch.as_tensor(view[:3, :3], dtype=torch.float32, device=self.device)
            translation = torch.as_tensor(view[:3, 3], dtype=torch.float32, device=self.device)
            camera = self.means @ rotation.T + translation
            z = camera[:, 2]
            k = torch.as_tensor(intrinsics, dtype=torch.float32, device=self.device)
            u = camera[:, 0] * k[0, 0] / z + k[0, 2]
            v = camera[:, 1] * k[1, 1] / z + k[1, 2]
            base_x, base_y = torch.floor(u).long(), torch.floor(v).long()
            visible = (
                (z > .25) & (z < 900.0) & (base_x >= -2) & (base_x < width + 2)
                & (base_y >= -2) & (base_y < height + 2)
            )
            source = torch.nonzero(visible, as_tuple=False)[:, 0]
            radius = torch.clamp(self.scales[source] * k[0, 0] / z[source], .65, 3.2)
            offsets = torch.tensor(
                [[-1, -1], [0, -1], [1, -1], [-1, 0], [0, 0], [1, 0], [-1, 1], [0, 1], [1, 1]],
                dtype=torch.long, device=self.device,
            )
            source = source[:, None].expand(-1, 9).reshape(-1)
            x = base_x[source] + offsets[:, 0].repeat(len(radius))
            y = base_y[source] + offsets[:, 1].repeat(len(radius))
            inside = (x >= 0) & (x < width) & (y >= 0) & (y < height)
            source, x, y = source[inside], x[inside], y[inside]
            index = y * width + x
            dx = (x.float() + .5) - u[source]
            dy = (y.float() + .5) - v[source]
            spread = radius.repeat_interleave(9)[inside]
            weight = self.opacities[source] * torch.exp(-.5 * (dx * dx + dy * dy) / (spread * spread))
            depth_min = torch.full((pixels,), float("inf"), dtype=torch.float32, device=self.device)
            depth_min.scatter_reduce_(0, index, z[source], reduce="amin", include_self=True)
            tolerance = torch.maximum(torch.full_like(z[source], .22), z[source] * .0025)
            front = z[source] <= depth_min[index] + tolerance
            source, index, weight = source[front], index[front], weight[front]
            sum_weight = torch.zeros(pixels, dtype=torch.float32, device=self.device)
            sum_weight.scatter_add_(0, index, weight)
            colour = torch.zeros((pixels, 3), dtype=torch.float32, device=self.device)
            colour.scatter_add_(0, index[:, None].expand(-1, 3), self.colors[source] * weight[:, None])
            depth = torch.zeros(pixels, dtype=torch.float32, device=self.device)
            depth.scatter_add_(0, index, z[source] * weight)
            safe = torch.clamp(sum_weight, min=1e-6)
            alpha = 1.0 - torch.exp(-sum_weight)
            straight = colour / safe[:, None]
            premultiplied = straight * alpha[:, None]
            return (
                premultiplied.reshape(height, width, 3).cpu().numpy(),
                alpha.reshape(height, width).cpu().numpy(),
                (depth / safe).reshape(height, width).cpu().numpy(),
            )
