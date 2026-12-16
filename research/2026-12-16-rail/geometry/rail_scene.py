#!/usr/bin/env python3
"""Temporal 3DGS geometry for the six-second port railway near miss.

World coordinates follow the project renderer convention: X points screen-right,
Y points down and Z points forward.  The road runs along X.  The railway runs
along Z.  Every dynamic group has a stable row count and ordering so DLSS can
derive true per-splat current-to-previous motion.

The scanned Toyota Camry and Dodge Durango are visual stand-ins.  They are not
claimed to be the story's Porsche or Mercedes.  Their geometry is retained to
test contact, wheel motion, occlusion and temporal reconstruction before a
licensed hero-car asset is introduced.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import ctypes as ct
import math
import os
import sys

import numpy as np
from scipy.spatial.transform import Rotation


ROOT = Path(__file__).resolve().parents[3]
VEHICLE_SKILL = ROOT / "skills/vehicle-splats"
if str(VEHICLE_SKILL) not in sys.path:
    sys.path.insert(0, str(VEHICLE_SKILL))

from field import K0, camera, load_ply, rigid  # noqa: E402


FRAMES = 144
WIDTH, HEIGHT = 1344, 756
GROUND_Y = 2.0
CAMERA_EYE = np.array((10.6, -6.4, -12.0), np.float32)
CAMERA_AIM = np.array((-0.2, 0.25, 9.2), np.float32)
CAMERA = camera(
    WIDTH,
    HEIGHT,
    eye=CAMERA_EYE,
    aim=CAMERA_AIM,
    zoom=1.13,
    principal=(836.0, 470.0),
)
CAR_FILES = {
    "blue-standin": ROOT / ".runtime/splats/toyota-camry.ply",
    "black-standin": ROOT / ".runtime/splats/dodge-durango.ply",
}
CAR_LENGTH = {"blue-standin": 4.81, "black-standin": 5.11}


def _ease(t: float) -> float:
    t = float(np.clip(t, 0.0, 1.0))
    return t * t * (3.0 - 2.0 * t)


def _rgb(value) -> np.ndarray:
    return (np.asarray(value, np.float32) - 0.5) / K0


def _rows(xyz, scale, color, opacity=0.96, rotation=None) -> np.ndarray:
    xyz = np.asarray(xyz, np.float32).reshape(-1, 3)
    n = len(xyz)
    out = np.zeros((n, 14), np.float32)
    out[:, :3] = xyz
    out[:, 3] = opacity
    out[:, 4:7] = np.broadcast_to(np.asarray(scale, np.float32), (n, 3))
    out[:, 7] = 1.0
    if rotation is not None:
        out[:, 7:11] = np.broadcast_to(np.asarray(rotation, np.float32), (n, 4))
    out[:, 11:14] = np.broadcast_to(_rgb(color), (n, 3))
    return out


def _plane_xz(x0, x1, z0, z1, step, y, color, scale_y=0.025, opacity=0.97):
    x = np.arange(x0, x1 + step * 0.4, step, dtype=np.float32)
    z = np.arange(z0, z1 + step * 0.4, step, dtype=np.float32)
    xx, zz = np.meshgrid(x, z)
    yy = np.full_like(xx, y)
    return _rows(
        np.c_[xx.ravel(), yy.ravel(), zz.ravel()],
        (step * 0.72, scale_y, step * 0.72),
        color,
        opacity,
    )


def _plane_xy(x0, x1, y0, y1, step, z, color, opacity=0.97):
    x = np.arange(x0, x1 + step * 0.4, step, dtype=np.float32)
    y = np.arange(y0, y1 + step * 0.4, step, dtype=np.float32)
    xx, yy = np.meshgrid(x, y)
    zz = np.full_like(xx, z)
    return _rows(
        np.c_[xx.ravel(), yy.ravel(), zz.ravel()],
        (step * 0.72, step * 0.72, 0.035),
        color,
        opacity,
    )


def _plane_yz(y0, y1, z0, z1, step, x, color, opacity=0.97):
    y = np.arange(y0, y1 + step * 0.4, step, dtype=np.float32)
    z = np.arange(z0, z1 + step * 0.4, step, dtype=np.float32)
    yy, zz = np.meshgrid(y, z)
    xx = np.full_like(yy, x)
    return _rows(
        np.c_[xx.ravel(), yy.ravel(), zz.ravel()],
        (0.035, step * 0.72, step * 0.72),
        color,
        opacity,
    )


def _box(center, size, step, color, opacity=0.97) -> np.ndarray:
    x, y, z = np.asarray(center, np.float32)
    sx, sy, sz = np.asarray(size, np.float32)
    return np.vstack(
        [
            _plane_xz(x - sx / 2, x + sx / 2, z - sz / 2, z + sz / 2, step, y - sy / 2, color, opacity=opacity),
            _plane_xy(x - sx / 2, x + sx / 2, y - sy / 2, y + sy / 2, step, z - sz / 2, color, opacity),
            _plane_yz(y - sy / 2, y + sy / 2, z - sz / 2, z + sz / 2, step, x - sx / 2, color, opacity),
            _plane_yz(y - sy / 2, y + sy / 2, z - sz / 2, z + sz / 2, step, x + sx / 2, color, opacity),
        ]
    )


def _line(a, b, step, radius, color, opacity=0.98) -> np.ndarray:
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    n = max(2, int(np.linalg.norm(b - a) / step) + 1)
    u = np.linspace(0, 1, n, dtype=np.float32)[:, None]
    return _rows(a + (b - a) * u, (radius, radius, step * 0.72), color, opacity)


@lru_cache(maxsize=1)
def _static() -> np.ndarray:
    rng = np.random.default_rng(120216)
    chunks = [
        _plane_xz(-22, 22, -4, 25, 0.34, GROUND_Y + 0.07, (0.058, 0.069, 0.074), opacity=0.995),
        _plane_xz(-22, 22, 5.1, 12.9, 0.24, GROUND_Y - 0.015, (0.115, 0.128, 0.13), opacity=0.995),
    ]
    # Wet road highlights remain static and subtle.  Their stretched Gaussians
    # preserve elongated reflections without adding a flat image plate.
    for _ in range(3200):
        x = rng.uniform(-20, 20)
        z = rng.uniform(5.2, 12.8)
        y = GROUND_Y - 0.045
        lum = rng.uniform(0.12, 0.31)
        chunks.append(_rows(((x, y, z),), (rng.uniform(0.12, 0.42), 0.009, rng.uniform(0.025, 0.06)), (lum * 0.79, lum * 0.91, lum), rng.uniform(0.15, 0.4)))
    # Two steel rails and timber sleepers establish the exact crossing point.
    for x in (-1.18, 1.18):
        chunks.append(_box((x, GROUND_Y - 0.11, 10.1), (0.15, 0.16, 28), 0.14, (0.32, 0.34, 0.34), 0.995))
    for z in np.arange(-2.5, 24.2, 0.54):
        chunks.append(_box((0, GROUND_Y - 0.015, z), (3.2, 0.09, 0.20), 0.15, (0.17, 0.125, 0.085), 0.99))
    # Stop lines and crossing hatch.
    chunks.extend(
        [
            _box((3.25, GROUND_Y - 0.075, 9.0), (0.14, 0.018, 7.3), 0.11, (0.82, 0.79, 0.62), 0.96),
            _box((-3.25, GROUND_Y - 0.075, 9.0), (0.14, 0.018, 7.3), 0.11, (0.82, 0.79, 0.62), 0.96),
        ]
    )
    # Signal posts, crossbucks and red lamps.
    for x, z in ((3.8, 5.3), (-3.8, 12.6)):
        chunks.append(_line((x, GROUND_Y, z), (x, -2.0, z), 0.10, 0.065, (0.55, 0.58, 0.55)))
        chunks.append(_line((x - 0.66, -1.44, z), (x + 0.66, -0.87, z), 0.09, 0.045, (0.82, 0.79, 0.64)))
        chunks.append(_line((x + 0.66, -1.44, z), (x - 0.66, -0.87, z), 0.09, 0.045, (0.82, 0.79, 0.64)))
        for dx in (-0.20, 0.20):
            chunks.append(_rows(((x + dx, -0.50, z - 0.03),), (0.12, 0.12, 0.045), (0.92, 0.025, 0.012), 1.0))
            chunks.append(_rows(((x + dx, -0.50, z - 0.05),), (0.30, 0.30, 0.035), (0.72, 0.015, 0.008), 0.21))
    # Container stacks and sodium-vapour port lamps give the shot depth.
    colors = ((0.16, 0.29, 0.37), (0.42, 0.18, 0.12), (0.33, 0.31, 0.19))
    for side in (-1, 1):
        for j in range(6):
            x = side * (11.2 + (j % 2) * 2.7)
            z = 4.0 + j * 3.8
            chunks.append(_box((x, 0.62, z), (2.35, 2.68, 5.6), 0.27, colors[(j + (side > 0)) % 3], 0.96))
    for x, z in ((-8.8, 3.2), (9.4, 2.8), (-10.2, 17.0), (10.5, 18.2)):
        chunks.append(_line((x, GROUND_Y, z), (x, -4.0, z), 0.17, 0.07, (0.28, 0.31, 0.31)))
        chunks.append(_rows(((x, -4.0, z),), (0.28, 0.28, 0.15), (1.0, 0.62, 0.24), 0.92))
        chunks.append(_rows(((x, -3.98, z),), (0.72, 0.72, 0.22), (0.9, 0.35, 0.08), 0.16))
    # Distant fog is represented by low-opacity, large scene-space Gaussians.
    fog = rng.uniform((-18, -3.2, 16), (18, 1.4, 37), (1700, 3)).astype(np.float32)
    chunks.append(_rows(fog, (0.72, 0.38, 0.72), (0.23, 0.32, 0.39), 0.055))
    return np.ascontiguousarray(np.vstack(chunks), np.float32)


def _load_scan(name: str) -> np.ndarray:
    path = CAR_FILES[name]
    if not path.is_file():
        raise FileNotFoundError(f"missing licensed scan input: {path}")
    a = load_ply(path)
    lo, hi = np.percentile(a[:, :3], (0.1, 99.9), axis=0)
    center = (lo + hi) * 0.5
    center[1] = 0
    scale = CAR_LENGTH[name] / (hi[2] - lo[2])
    a[:, :3] = (a[:, :3] - center) * scale
    a[:, 4:7] *= scale
    return np.ascontiguousarray(a, np.float32)


def _resolve_scan(name: str, origin, yaw: float, tint) -> np.ndarray:
    a = _load_scan(name)
    # Convert scan Y-up to world Y-down, then aim the vehicle nose along -X.
    rot = Rotation.from_euler("yxz", (yaw, 0.0, math.pi))
    rel = rot.inv().apply(CAMERA_EYE - np.asarray(origin))
    library = Path(os.environ.get("SPLAT_LIB", ROOT / ".runtime/splats/render.dylib"))
    dll = ct.CDLL(str(library))
    fp = np.ctypeslib.ndpointer(dtype="f", flags="C_CONTIGUOUS")
    dll.resolve3.argtypes = (ct.c_int, fp, fp, fp)
    dll.resolve3.restype = ct.c_int
    out = np.zeros((len(a), 14), np.float32)
    if dll.resolve3(len(a), a, np.ascontiguousarray(rel, np.float32), out):
        raise RuntimeError("spherical-harmonic color resolution failed")
    color = (out[:, 11:14] * K0 + 0.5).clip(0, 1)
    # Preserve scan luminance and detail while giving each stand-in a readable identity.
    lum = (0.21 * color[:, :1] + 0.72 * color[:, 1:2] + 0.07 * color[:, 2:3])
    tint = np.asarray(tint, np.float32)
    color = np.clip(0.27 * color + (0.42 + 0.58 * lum) * tint, 0.006, 0.96)
    out[:, 11:14] = (color - 0.5) / K0
    return rigid(
        out,
        np.asarray(origin, np.float32),
        rotation=rot.as_quat(scalar_first=True).astype(np.float32),
        pivot=np.zeros(3, np.float32),
    )


@lru_cache(maxsize=2)
def _car_template(name: str) -> np.ndarray:
    tint = (0.22, 0.57, 0.78) if name == "blue-standin" else (0.025, 0.03, 0.032)
    return _resolve_scan(name, (0, GROUND_Y, 0), math.pi / 2, tint)


def _car(name: str, x: float, z: float, wheel_angle: float, braking=0.0) -> np.ndarray:
    v = _car_template(name).copy()
    v[:, 0] += x
    v[:, 2] += z
    # A small pitch around the center makes the SUV's braking load visible.
    if braking:
        q = Rotation.from_euler("z", -0.028 * braking).as_quat(scalar_first=True).astype(np.float32)
        v = rigid(v, (0, 0, 0), q, np.array((x, GROUND_Y - 0.73, z), np.float32))
    # Four dark rotating wheel discs and silver spokes make angular motion legible.
    length = CAR_LENGTH[name]
    width = 1.86 if name == "blue-standin" else 2.08
    radius = 0.34 if name == "blue-standin" else 0.39
    wheel_rows = []
    for dx in (-length * 0.31, length * 0.31):
        for dz in (-width * 0.505, width * 0.505):
            hub = np.array((x + dx, GROUND_Y - radius, z + dz), np.float32)
            wheel_rows.append(_rows((hub,), (radius, radius, 0.085), (0.018, 0.019, 0.02), 0.99))
            for spoke in range(6):
                a = wheel_angle + spoke * math.pi / 3
                end = hub + (math.cos(a) * radius * 0.78, math.sin(a) * radius * 0.78, 0)
                wheel_rows.append(_line(hub, end, 0.055, 0.025, (0.48, 0.5, 0.49), 0.96))
    if name == "black-standin":
        # The story identifies this pursuer by two amber auxiliary lamps.  Keep
        # them attached to the scan in world space so their motion vectors are
        # part of the same persistent temporal group.
        for dz in (-0.48, 0.48):
            lamp = (x - length * 0.51, GROUND_Y - 0.89, z + dz)
            wheel_rows.append(_rows((lamp,), (0.13, 0.13, 0.08), (1.0, 0.52, 0.055), 1.0))
            wheel_rows.append(_rows((lamp,), (0.38, 0.38, 0.13), (0.94, 0.30, 0.018), 0.16))
    return np.ascontiguousarray(np.vstack([v, *wheel_rows]), np.float32)


@lru_cache(maxsize=1)
def _train_template() -> np.ndarray:
    chunks = [
        _box((0, -0.05, 0), (3.45, 3.55, 7.6), 0.16, (0.082, 0.105, 0.122), 0.99),
        _box((0, -1.75, -2.18), (3.12, 0.86, 2.12), 0.13, (0.11, 0.14, 0.16), 0.99),
        _box((0, -0.45, -3.86), (3.2, 2.28, 0.52), 0.10, (0.62, 0.56, 0.36), 0.99),
        _box((0, 1.47, 0.0), (3.2, 0.26, 7.1), 0.13, (0.06, 0.065, 0.07), 0.995),
    ]
    # Cab windows, running lights and ribbed side panels.
    chunks.append(_plane_xy(-1.23, 1.23, -1.86, -0.84, 0.10, -3.91, (0.015, 0.035, 0.055), 0.99))
    for x in (-1.08, 1.08):
        chunks.append(_rows(((x, -0.30, -4.15),), (0.19, 0.19, 0.06), (0.98, 0.78, 0.39), 1.0))
        chunks.append(_rows(((x, -0.30, -4.18),), (0.52, 0.52, 0.08), (0.88, 0.48, 0.12), 0.15))
    for z in np.arange(-3.2, 3.5, 0.42):
        chunks.append(_line((-1.69, -1.65, z), (-1.69, 1.25, z), 0.12, 0.025, (0.21, 0.23, 0.23), 0.85))
        chunks.append(_line((1.69, -1.65, z), (1.69, 1.25, z), 0.12, 0.025, (0.21, 0.23, 0.23), 0.85))
    for x in (-1.23, 1.23):
        for z in (-2.2, 2.1):
            chunks.append(_rows(((x, 1.72, z),), (0.48, 0.48, 0.16), (0.025, 0.028, 0.03), 0.995))
    return np.ascontiguousarray(np.vstack(chunks), np.float32)


def _train(z: float) -> np.ndarray:
    v = _train_template().copy()
    v[:, 2] += z
    return v


def _positions(frame: int):
    # Blue stand-in clears the far rail at frame 61.  The locomotive nose enters
    # the same crossing plane at frame 69, an eight-frame (0.333 s) gap.
    # Constant travel through the crossing. The original ease curve stopped
    # the lead vehicle just beyond the rail and restarted it in a single frame.
    blue_x = -4.32 - (frame-61)*0.69
    blue_z = 9.15
    train_z = 13.2999 - (frame-69)*0.42
    # SUV position, velocity and braking pitch are continuous at both ends.
    u = np.clip((frame-29)/46.,0.,1.)
    if frame < 29:
        suv_x = 4.70+0.46*(23+29-frame)
    else:
        suv_x = 4.70+0.46*46*(0.5-u+u**3-0.5*u**4)
    brake = float(4*u*(1-u))
    return (blue_x, blue_z), train_z, (suv_x, 7.03), brake


@lru_cache(maxsize=8)
def _groups(frame: int) -> dict[str, np.ndarray]:
    (blue_x, blue_z), train_z, (suv_x, suv_z), brake = _positions(frame)
    previous = max(0, frame - 1)
    (old_blue, _), old_train, (old_suv, _), _ = _positions(previous)
    return {
        "static": _static(),
        "blue-standin": _car("blue-standin", blue_x, blue_z, -blue_x / 0.34, 0),
        "train": _train(train_z),
        "black-standin": _car("black-standin", suv_x, suv_z, -suv_x / 0.39, brake),
    }


def _previous_positions(current: dict[str, np.ndarray], previous: dict[str, np.ndarray], reset: bool):
    out = []
    for name, value in current.items():
        old = previous.get(name)
        persistent = not reset and name != "static" and old is not None and len(old) == len(value)
        out.append(old[:, :3] if persistent else value[:, :3])
    return np.ascontiguousarray(np.vstack(out), np.float32)


def scene(frame: int):
    """Return the stable temporal geometry contract used by splat-dlss."""
    if isinstance(frame, bool) or not isinstance(frame, (int, np.integer)):
        raise TypeError("frame must be an integer")
    frame = int(frame)
    if not 0 <= frame < FRAMES:
        raise ValueError(f"frame must be in [0, {FRAMES - 1}]")
    reset = frame == 0
    current = _groups(frame)
    previous = current if reset else _groups(frame - 1)
    splats = np.ascontiguousarray(np.vstack(list(current.values())), np.float32)
    old = _previous_positions(current, previous, reset)
    if splats.shape[1] != 14 or old.shape != (len(splats), 3):
        raise RuntimeError("temporal row identity changed")
    if not np.isfinite(splats).all() or not np.isfinite(old).all():
        raise RuntimeError("scene contains non-finite values")
    return (
        "railway/high-oblique",
        CAMERA.copy(),
        WIDTH,
        HEIGHT,
        splats,
        old,
        CAMERA.copy(),
        reset,
    )


def inspect(frames=(0, 38, 61, 69, 75, 100, 143)):
    for frame in frames:
        label, cam, w, h, splats, old, previous_cam, reset = scene(frame)
        moving = np.linalg.norm(splats[:, :3] - old, axis=1) > 1e-5
        print(frame, label, f"{w}x{h}", len(splats), int(moving.sum()), reset, _positions(frame))
        assert np.array_equal(cam, previous_cam)


if __name__ == "__main__":
    inspect(tuple(map(int, sys.argv[1:])) or (0, 38, 61, 69, 75, 100, 143))
