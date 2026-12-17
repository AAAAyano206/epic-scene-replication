"""Place and rasterise the licensed Helsinki Gaussian district.

The asset and the Twinspan world both use metres, +Y as travel, +X to camera
right and +Z up.  Placement therefore keeps all Gaussian scales and rotations
intact.  Only the two surveyed banks receive independent rigid translations.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
from pathlib import Path
from typing import Mapping

import numpy as np


HERE = Path(__file__).resolve().parent
PROJECT = HERE.parents[2]
ASSET_PATH = Path(
    os.environ.get(
        "BREAKLINE_GAUSSIAN_ASSET",
        PROJECT / "research/2026-12-16-keel/city/district.npz",
    )
)
STREET_ROOT = Path(
    os.environ.get(
        "BREAKLINE_GAUSSIAN_STREET_ROOT",
        PROJECT / "research/2026-12-17-slipstream/street",
    )
)
FACADE_PATHS = (STREET_ROOT / "019.npz", STREET_ROOT / "024.npz")


@dataclass(frozen=True)
class Placement:
    """Rigid placement of the two surveyed sides in Twinspan coordinates."""

    y_offset_m: float = 1000.0
    z_offset_m: float = 0.0
    left_x_offset_m: float = -45.0
    right_x_offset_m: float = 20.0
    skyline_inner_edge_m: float = 75.0
    road_half_width_m: float = 18.0
    minimum_world_z_m: float = -1.25
    maximum_scale_m: float = 1.2
    facade_y_offset_m: float = 1020.0
    facade_z_offset_m: float = 5.5
    facade_left_x_offset_m: float = 10.0
    facade_right_x_offset_m: float = -18.0


DEFAULT_PLACEMENT = Placement()


def _require_keys(data: Mapping[str, np.ndarray]) -> None:
    expected = {
        "p": (3,),
        "q": (4,),
        "scale": (3,),
        "a": (),
        "rgb": (3,),
    }
    missing = sorted(set(expected).difference(data))
    if missing:
        raise ValueError(f"Gaussian archive is missing arrays: {missing}")
    count = int(data["p"].shape[0])
    for name, tail in expected.items():
        if data[name].shape != (count, *tail):
            raise ValueError(
                f"Gaussian array {name!r} has shape {data[name].shape}, "
                f"expected {(count, *tail)}"
            )


def load_placed_numpy(
    path: Path | str = ASSET_PATH,
    placement: Placement = DEFAULT_PLACEMENT,
    *,
    include_facades: bool = True,
) -> dict[str, np.ndarray]:
    """Load the district and return a road-safe, rigidly placed copy.

    The source reconstruction contains two waterfront banks with an open
    centre.  Translating each bank inward makes it a roadside district.  A
    final world-space corridor clip prevents large anti-aliased splats from
    entering the live road volume.
    """

    path = Path(path)
    if not path.is_file():
        raise FileNotFoundError(
            f"3DGS asset not found at {path}. Restore the tracked Keel city asset first."
        )
    with np.load(path, allow_pickle=False) as source:
        _require_keys(source)
        original_p = source["p"]
        side = np.where(original_p[:, 0] < 0.0, -1, 1)
        world_x = original_p[:, 0] + np.where(
            side < 0, placement.left_x_offset_m, placement.right_x_offset_m
        )
        world_z = original_p[:, 2] + placement.z_offset_m
        keep = (
            (np.abs(world_x) >= placement.skyline_inner_edge_m)
            & (world_z >= placement.minimum_world_z_m)
            & (np.max(source["scale"].astype(np.float32), axis=1) <= placement.maximum_scale_m)
            & np.isfinite(original_p).all(axis=1)
        )
        if not np.any(keep):
            raise ValueError("Placement removed every Gaussian")

        p = original_p[keep].astype(np.float32, copy=True)
        kept_side = side[keep]
        p[:, 0] += np.where(
            kept_side < 0,
            placement.left_x_offset_m,
            placement.right_x_offset_m,
        ).astype(np.float32)
        p[:, 1] += np.float32(placement.y_offset_m)
        p[:, 2] += np.float32(placement.z_offset_m)

        # Preserve the trained precision.  gsplat promotes these arrays to
        # float32 on upload, while the archive stays compact on disk.
        arrays = {
            "p": p,
            "q": source["q"][keep].copy(),
            "scale": source["scale"][keep].copy(),
            "a": source["a"][keep].copy(),
            "rgb": source["rgb"][keep].copy(),
        }
    facades = list(_placed_facades(placement)) if include_facades else []
    if facades:
        arrays = {
            name: np.concatenate([arrays[name], *(facade[name] for facade in facades)], axis=0)
            for name in arrays
        }
    return arrays


def _placed_facades(placement: Placement):
    """Yield two road-camera PandaSet façade reconstructions.

    Their first rigid transform is the calibrated Slipstream placement.  The
    second translation moves that intact result into the Breakline impact
    block.  Rotation and anisotropic scale are never approximated.
    """

    specs = (
        ("019", -1.0, 49.0, 220.0, 1.62, placement.facade_left_x_offset_m),
        ("024", 1.0, 57.0, 245.0, 1.86, placement.facade_right_x_offset_m),
    )
    for name, side, bank, yard, multiplier, x_offset in specs:
        path = STREET_ROOT / f"{name}.npz"
        capture = STREET_ROOT / f"{name}-capture.json"
        if not path.is_file() or not capture.is_file():
            raise FileNotFoundError(f"Street-camera 3DGS input is missing: {path}")
        import json

        calibration = json.loads(capture.read_text(encoding="utf-8"))["calibration"]
        x0, slope, y0, y1, z0, _ = calibration
        with np.load(path, allow_pickle=False) as source:
            _require_keys(source)
            p = source["p"].astype(np.float32, copy=True)
            q = source["q"].astype(np.float32, copy=True)
            scale = source["scale"].astype(np.float32, copy=True)
            alpha = source["a"].copy()
            rgb = source["rgb"].copy()

        middle_y = 0.5 * (y0 + y1)
        u = p[:, 0] - x0 - slope * middle_y
        v = p[:, 1] - middle_y
        radius = multiplier / np.hypot(1.0, slope)
        p[:, 0] = side * (bank + radius * (u - slope * v))
        p[:, 1] = yard + side * radius * (slope * u + v)
        p[:, 2] = -5.46 + multiplier * (p[:, 2] - z0)
        half_yaw = 0.5 * (np.arctan(slope) + (np.pi if side < 0 else 0.0))
        q = np.cos(half_yaw) * q + np.sin(half_yaw) * q[:, [3, 2, 1, 0]] * np.array(
            [-1.0, -1.0, 1.0, 1.0], dtype=np.float32
        )
        p[:, 0] += np.float32(x_offset)
        p[:, 1] += np.float32(placement.facade_y_offset_m)
        p[:, 2] += np.float32(placement.facade_z_offset_m)
        scale *= np.float32(multiplier)
        keep = (
            (np.abs(p[:, 0]) >= placement.road_half_width_m)
            & (p[:, 2] >= placement.minimum_world_z_m)
            & (np.max(scale, axis=1) <= placement.maximum_scale_m)
            & np.isfinite(p).all(axis=1)
        )
        yield {
            "p": p[keep],
            "q": q[keep].astype(np.float16),
            "scale": scale[keep].astype(np.float16),
            "a": alpha[keep],
            "rgb": rgb[keep],
        }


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
    """Convert a Blender camera pose to gsplat OpenCV view and intrinsics.

    Blender camera space is +X right, +Y up and -Z forward.  gsplat consumes
    OpenCV world-to-camera matrices with +X right, +Y down and +Z forward.
    The returned matrices are float32 and include camera shifts.
    """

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
    principal_x = float(width) * (0.5 - float(shift_x))
    principal_y = float(height) * (0.5 + float(shift_y))
    intrinsics = np.array(
        [
            [focal_x, 0.0, principal_x],
            [0.0, focal_y, principal_y],
            [0.0, 0.0, 1.0],
        ],
        dtype=np.float32,
    )
    return view.astype(np.float32), intrinsics


def write_camera_packet(camera: object, scene: object, path: Path | str, frame: int) -> Path:
    """Write one animated Blender camera as a standalone raster packet.

    This helper intentionally imports no Blender module.  It accepts the live
    `bpy` camera and scene objects by duck typing, which keeps validation and
    command-line rendering usable in a normal Python environment.
    """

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
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        path,
        frame=np.int32(frame),
        width=np.int32(width),
        height=np.int32(height),
        view=view,
        K=intrinsics,
        matrix_world=np.asarray(camera.matrix_world, dtype=np.float32),
        lens_mm=np.float32(data.lens),
    )
    return path


class GaussianDistrict:
    """CUDA-backed gsplat renderer with a NumPy-only construction path."""

    def __init__(
        self,
        path: Path | str = ASSET_PATH,
        placement: Placement = DEFAULT_PLACEMENT,
        device: str = "cuda",
        *,
        include_facades: bool = True,
    ) -> None:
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

    def render(
        self,
        view: np.ndarray,
        intrinsics: np.ndarray,
        width: int,
        height: int,
        *,
        near_plane_m: float = 0.5,
        far_plane_m: float = 900.0,
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
        """Return premultiplied RGB, alpha and expected depth as float32 arrays."""

        torch = self.torch
        view_tensor = torch.as_tensor(view, dtype=torch.float32, device=self.device)[None]
        k_tensor = torch.as_tensor(intrinsics, dtype=torch.float32, device=self.device)[None]
        with torch.inference_mode():
            result, alpha, _ = self.rasterization(
                self.means,
                self.quats,
                self.scales,
                self.opacities,
                self.colors,
                view_tensor,
                k_tensor,
                int(width),
                int(height),
                near_plane=float(near_plane_m),
                far_plane=float(far_plane_m),
                packed=True,
                render_mode="RGB+ED",
                rasterize_mode="antialiased",
            )
        rgba_depth = result[0].float().cpu().numpy()
        coverage = alpha[0, ..., 0].float().cpu().numpy()
        return rgba_depth[..., :3], coverage, rgba_depth[..., 3]
