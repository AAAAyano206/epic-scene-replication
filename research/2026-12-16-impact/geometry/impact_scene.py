#!/usr/bin/env python3
"""Deterministic temporal 3DGS geometry for one continuous SUV rollover.

The scene is a kinematic contact previs.  It is deliberately described as a
previs rather than a finite-element or rigid-body crash solver.  World axes use
the project convention: X follows the road, Y points down, and Z points to the
road shoulder.  Every group keeps a stable row count and order for temporal
rendering and DLSS motion-vector reconstruction.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
import math
import sys

import numpy as np
from scipy.spatial.transform import Rotation


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
VEHICLE_SKILL = ROOT / "skills/vehicle-splats"
if str(VEHICLE_SKILL) not in sys.path:
    sys.path.insert(0, str(VEHICLE_SKILL))

from field import K0, camera, load_ply, rigid  # noqa: E402


FRAMES = 144
FPS = 24
WIDTH, HEIGHT = 1344, 756
GROUND_Y = 1.72
CONTACT_FRAME = 28
GLASS_BREAK_FRAME = 52
ROOF_CONTACT_FRAME = 78
SETTLE_FRAME = 112
CAR_LENGTH = 5.11
SCAN = ROOT / ".runtime/splats/dodge-durango.ply"


def _smooth(value: float) -> float:
    value = float(np.clip(value, 0.0, 1.0))
    return value * value * (3.0 - 2.0 * value)


def _rgb(value) -> np.ndarray:
    return (np.asarray(value, np.float32) - 0.5) / K0


def _rows(xyz, scale, color, opacity=0.97, rotation=None) -> np.ndarray:
    xyz = np.asarray(xyz, np.float32).reshape(-1, 3)
    rows = np.zeros((len(xyz), 14), np.float32)
    rows[:, :3] = xyz
    rows[:, 3] = np.broadcast_to(np.asarray(opacity, np.float32), len(xyz))
    rows[:, 4:7] = np.broadcast_to(np.asarray(scale, np.float32), (len(xyz), 3))
    rows[:, 7] = 1.0
    if rotation is not None:
        rows[:, 7:11] = np.broadcast_to(np.asarray(rotation, np.float32), (len(xyz), 4))
    rows[:, 11:14] = np.broadcast_to(_rgb(color), (len(xyz), 3))
    return rows


def _box(center, size, step, color, opacity=0.97) -> np.ndarray:
    center = np.asarray(center, np.float32)
    size = np.asarray(size, np.float32)
    chunks = []
    for axis in range(3):
        other = [item for item in range(3) if item != axis]
        a = np.arange(-size[other[0]] / 2, size[other[0]] / 2 + step * 0.4, step)
        b = np.arange(-size[other[1]] / 2, size[other[1]] / 2 + step * 0.4, step)
        aa, bb = np.meshgrid(a, b)
        for sign in (-1, 1):
            xyz = np.zeros((aa.size, 3), np.float32)
            xyz[:, axis] = sign * size[axis] / 2
            xyz[:, other[0]] = aa.ravel()
            xyz[:, other[1]] = bb.ravel()
            xyz += center
            scale = np.full(3, step * 0.68, np.float32)
            scale[axis] = 0.025
            chunks.append(_rows(xyz, scale, color, opacity))
    return np.ascontiguousarray(np.vstack(chunks), np.float32)


def _curb_edge(x) -> np.ndarray:
    """Inside shoulder edge, angled so the front-right wheel arrives first."""
    return 1.20 + 0.015 * np.asarray(x)


@lru_cache(maxsize=1)
def _static() -> np.ndarray:
    chunks = []
    road_x = np.arange(-30, 25.01, 0.38, dtype=np.float32)
    # Keep the first road splat more than six metres from the follow camera.
    # Dense, near-camera ground Gaussians project to very large ellipses and
    # can overflow half-precision motion-vector buffers even when their world
    # positions are valid.
    road_z = np.arange(-3.2, 6.01, 0.38, dtype=np.float32)
    xx, zz = np.meshgrid(road_x, road_z)
    chunks.append(_rows(np.c_[xx.ravel(), np.full(xx.size, GROUND_Y), zz.ravel()], (0.28, 0.022, 0.28), (0.067, 0.073, 0.075), 0.995))
    # Wet highlights are static world points, not a moving image plate.
    rng = np.random.default_rng(121608)
    shine = np.c_[rng.uniform(-30, 25, 1800), np.full(1800, GROUND_Y - 0.018), rng.uniform(-3.0, 5.5, 1800)]
    chunks.append(_rows(shine, (0.22, 0.008, 0.045), (0.18, 0.21, 0.22), rng.uniform(0.08, 0.25, 1800)))
    # A 22 cm shoulder follows a gentle diagonal.  It stays low enough for the
    # front wheel to climb before the body begins to roll.
    for x in np.arange(-24, 18.01, 0.34):
        edge = float(_curb_edge(x))
        chunks.append(_box((x, GROUND_Y - 0.11, edge + 0.18), (0.36, 0.22, 0.36), 0.16, (0.64, 0.56, 0.29), 0.995))
    # Solid shoulder barrier and lamps anchor the camera motion in world space.
    for x in np.arange(-26, 24, 2.6):
        edge = float(_curb_edge(x)) + 0.75
        chunks.append(_box((x, GROUND_Y - 0.53, edge), (2.35, 1.02, 0.20), 0.24, (0.31, 0.34, 0.33), 0.985))
    for x in np.arange(-25, 22, 7.5):
        # Lamps stay on the far side of the barrier so no post can mask the
        # roof-contact phase from this single review camera.
        chunks.append(_box((x, -0.20, 4.35), (0.10, 3.8, 0.10), 0.12, (0.35, 0.38, 0.37), 0.98))
        chunks.append(_rows(((x, -2.15, 4.35),), (0.32, 0.22, 0.22), (0.98, 0.64, 0.29), 0.91))
    return np.ascontiguousarray(np.vstack(chunks), np.float32)


@lru_cache(maxsize=1)
def _body_local() -> np.ndarray:
    if not SCAN.is_file():
        raise FileNotFoundError(f"missing scan input: {SCAN}")
    source = load_ply(SCAN)[:, :14].copy()
    lo, hi = np.percentile(source[:, :3], (0.1, 99.9), axis=0)
    center = (lo + hi) * 0.5
    center[1] = 0
    scale = CAR_LENGTH / (hi[2] - lo[2])
    source[:, :3] = (source[:, :3] - center) * scale
    source[:, 4:7] *= scale
    # The source scan contains a handful of covariance outliers larger than a
    # metre.  They render as translucent veils and produce unstable projected
    # bounds.  Preserve the scan points and color while limiting only those
    # unsupported covariance tails.
    source[:, 4:7] = np.clip(source[:, 4:7], 0.0008, 0.30)
    orient = Rotation.from_euler("yxz", (math.pi / 2, 0.0, math.pi)).as_quat(scalar_first=True).astype(np.float32)
    source = rigid(source, (0, 0, 0), orient, np.zeros(3, np.float32))
    # Recenter around an approximate centre of mass.  The maximum local Y is
    # the tyre contact plane before rollover.
    y_mid = (np.percentile(source[:, 1], 0.1) + np.percentile(source[:, 1], 99.9)) * 0.5
    source[:, 1] -= y_mid
    color = (source[:, 11:14] * K0 + 0.5).clip(0, 1)
    luminance = color @ np.array((0.21, 0.72, 0.07), np.float32)
    tint = np.array((0.065, 0.072, 0.078), np.float32)
    color = np.clip(0.32 * color + (0.44 + 0.56 * luminance[:, None]) * tint, 0.008, 0.88)
    source[:, 11:14] = (color - 0.5) / K0
    return np.ascontiguousarray(source, np.float32)


@lru_cache(maxsize=1)
def _stripe_local() -> np.ndarray:
    x = np.arange(-2.18, 2.19, 0.09, dtype=np.float32)
    z = np.arange(-0.34, 0.35, 0.075, dtype=np.float32)
    xx, zz = np.meshgrid(x, z)
    # The broad white stripe is attached to the roof and hood.  Its row order
    # never changes and it receives exactly the same pose and crush map.
    yy = -0.84 + 0.055 * (xx / 2.18) ** 2
    return _rows(np.c_[xx.ravel(), yy.ravel(), zz.ravel()], (0.055, 0.025, 0.052), (0.84, 0.85, 0.80), 0.985)


@lru_cache(maxsize=1)
def _wheels_local() -> np.ndarray:
    chunks = []
    for x in (-1.58, 1.58):
        for z in (-1.04, 1.04):
            hub = np.array((x, 0.45, z), np.float32)
            chunks.append(_rows((hub,), (0.39, 0.39, 0.10), (0.012, 0.013, 0.014), 0.995))
            for spoke in range(8):
                angle = spoke * math.pi / 4
                for radius in np.linspace(0.08, 0.32, 6):
                    point = hub + (math.cos(angle) * radius, math.sin(angle) * radius, 0)
                    chunks.append(_rows((point,), (0.026, 0.026, 0.045), (0.51, 0.52, 0.50), 0.97))
    return np.ascontiguousarray(np.vstack(chunks), np.float32)


@lru_cache(maxsize=1)
def _glass_attachment() -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(52164)
    left = np.c_[rng.uniform(-1.6, 1.28, 240), rng.uniform(-0.56, -0.08, 240), rng.normal(-1.08, 0.018, 240)]
    windshield = np.c_[rng.uniform(-2.12, -1.35, 100), rng.uniform(-0.61, -0.04, 100), rng.uniform(-0.66, 0.66, 100)]
    points = np.vstack((left, windshield)).astype(np.float32)
    velocity = np.c_[rng.normal(-3.8, 1.4, len(points)), rng.uniform(-2.2, -0.2, len(points)), rng.normal(-1.5, 2.8, len(points))].astype(np.float32)
    return points, velocity


@lru_cache(maxsize=1)
def _debris_attachment() -> tuple[np.ndarray, np.ndarray]:
    rng = np.random.default_rng(113208)
    points = np.c_[rng.normal(-1.35, 0.18, 72), rng.normal(-0.30, 0.11, 72), rng.normal(-1.12, 0.06, 72)].astype(np.float32)
    velocity = np.c_[rng.normal(-2.0, 1.1, 72), rng.uniform(-1.8, -0.4, 72), rng.normal(-2.2, 1.2, 72)].astype(np.float32)
    return points, velocity


def _state(frame: int) -> dict[str, float]:
    # Longitudinal speed falls continuously after the wheel climbs the curb.
    if frame <= CONTACT_FRAME:
        x = 16.0 - 0.34 * frame
    else:
        t = frame - CONTACT_FRAME
        # The quadratic term decelerates the inverted slide but never reverses
        # it during this shot.  A reversal would read as a temporal jump even
        # though all Gaussian identities remained stable.
        x = 16.0 - 0.34 * CONTACT_FRAME - 0.34 * t + 0.00135 * t * t
    z = -0.46 + 0.57 * _smooth(frame / CONTACT_FRAME)
    z += 0.22 * _smooth((frame - CONTACT_FRAME) / 22)
    roll = math.pi * _smooth((frame - CONTACT_FRAME) / (ROOF_CONTACT_FRAME - CONTACT_FRAME))
    if frame > ROOF_CONTACT_FRAME:
        t = frame - ROOF_CONTACT_FRAME
        roll = math.pi + 0.055 * math.exp(-t / 18.0) * math.sin(t * 0.36)
    gap = 0.0
    if 42 <= frame <= 73:
        gap = 0.24 * math.sin(math.pi * (frame - 42) / 31.0) ** 2
    return {
        "x": x,
        "z": z,
        "roll": roll,
        "gap": gap,
        "front_crush": _smooth((frame - CONTACT_FRAME) / 24),
        "side_crush": _smooth((frame - 47) / 18),
        "roof_crush": _smooth((frame - 68) / 23),
    }


def _damage(local: np.ndarray, state: dict[str, float]) -> np.ndarray:
    out = local.copy()
    xyz = out[:, :3]
    front = np.clip((-1.28 - xyz[:, 0]) / 1.25, 0, 1) * np.clip((xyz[:, 2] + 0.20) / 1.1, 0, 1)
    xyz[:, 0] += state["front_crush"] * front * (-1.28 - xyz[:, 0]) * 0.40
    xyz[:, 2] -= state["front_crush"] * front * 0.15
    side = np.clip((-0.44 - xyz[:, 2]) / 0.72, 0, 1)
    xyz[:, 2] += state["side_crush"] * side * (-0.44 - xyz[:, 2]) * 0.28
    roof = np.clip((-0.50 - xyz[:, 1]) / 0.50, 0, 1)
    xyz[:, 1] += state["roof_crush"] * roof * (-0.50 - xyz[:, 1]) * 0.30
    return out


def _wheel_phase(frame: int) -> float:
    moving = min(frame, CONTACT_FRAME) + 0.68 * max(0, min(frame, ROOF_CONTACT_FRAME) - CONTACT_FRAME)
    moving += 0.16 * max(0, frame - ROOF_CONTACT_FRAME)
    return -moving * 0.34 / 0.39


def _wheel_rotated(local: np.ndarray, frame: int) -> np.ndarray:
    """Return wheel rows after local spin, preserving their stable row order."""
    value = local.copy()
    phase = _wheel_phase(frame)
    for start in (0, 49, 98, 147):
        hub = value[start, :3].copy()
        block = value[start + 1:start + 49, :3] - hub
        c, s = math.cos(phase), math.sin(phase)
        value[start + 1:start + 49, 0] = hub[0] + block[:, 0] * c - block[:, 1] * s
        value[start + 1:start + 49, 1] = hub[1] + block[:, 0] * s + block[:, 1] * c
    return value


@lru_cache(maxsize=16)
def _vehicle_transform(frame: int) -> tuple[dict[str, float], np.ndarray, float]:
    """Return the one shared rigid pose used by every attached vehicle group.

    The vertical translation is derived from the union of body, stripe and
    wheels.  Deriving it once is important: independently grounding each group
    would let the white stripe and windows float relative to the scan.
    """
    state = _state(frame)
    rotation = Rotation.from_euler("x", state["roll"])
    support_groups = (
        _damage(_body_local(), state),
        _damage(_stripe_local(), state),
        _wheel_rotated(_wheels_local(), frame),
    )
    support_y = max(float(rotation.apply(group[:, :3])[:, 1].max()) for group in support_groups)
    center_y = GROUND_Y - support_y - state["gap"]
    quat = rotation.as_quat(scalar_first=True).astype(np.float32)
    return state, quat, center_y


def _pose_local(local: np.ndarray, frame: int, damage=True, wheels=False) -> np.ndarray:
    state, quat, center_y = _vehicle_transform(frame)
    value = _damage(local, state) if damage else local.copy()
    if wheels:
        value = _wheel_rotated(value, frame)
    return rigid(value, (state["x"], center_y, state["z"]), quat, np.zeros(3, np.float32))


def _world_attachment(points: np.ndarray, frame: int) -> np.ndarray:
    local = _rows(points, (0.034, 0.022, 0.034), (0.37, 0.60, 0.68), 0.80)
    return _pose_local(local, frame, damage=False)[:, :3]


def _fragments(frame: int, glass=True) -> np.ndarray:
    points, velocity = _glass_attachment() if glass else _debris_attachment()
    break_frame = GLASS_BREAK_FRAME if glass else 47
    color = (0.33, 0.57, 0.65) if glass else (0.045, 0.05, 0.052)
    scale = (0.038, 0.014, 0.025) if glass else (0.055, 0.025, 0.042)
    if frame < break_frame:
        xyz = _world_attachment(points, frame)
        opacity = np.full(len(points), 0.002, np.float32)
    else:
        origin = _world_attachment(points, break_frame)
        seconds = (frame - break_frame) / FPS
        xyz = origin + velocity * seconds
        xyz[:, 1] += 4.905 * seconds * seconds
        grounded = xyz[:, 1] > GROUND_Y - 0.012
        xyz[grounded, 1] = GROUND_Y - 0.012
        # Grounded fragments continue sliding in the original direction while
        # their lateral spread remains fixed.
        xyz[grounded, 0] = origin[grounded, 0] + velocity[grounded, 0] * seconds * 0.48
        opacity = np.full(len(points), 0.80 if glass else 0.92, np.float32)
    return _rows(xyz, scale, color, opacity)


def _body_group(frame: int, which: str) -> np.ndarray:
    source = {
        "body": _body_local(),
        "stripe": _stripe_local(),
        "wheels": _wheels_local(),
    }[which]
    return _pose_local(source, frame, damage=which != "wheels", wheels=which == "wheels")


def _camera(frame: int) -> np.ndarray:
    state = _state(frame)
    # One uninterrupted rear three-quarter follow.  The camera follows the
    # longitudinal slide but retains visible world parallax from road fixtures.
    eye = np.array((state["x"] + 10.8, -5.0, state["z"] - 10.6), np.float32)
    aim = np.array((state["x"] - 0.8, 0.35, state["z"]), np.float32)
    value = camera(WIDTH, HEIGHT, eye=eye, aim=aim, zoom=2.02, principal=(760.0, 430.0))
    # A conservative near plane is required by the FP16 NGX motion path.
    # Nothing in the scene approaches closer than six metres.
    value[16] = 1.5
    return value


@lru_cache(maxsize=8)
def _groups(frame: int) -> dict[str, np.ndarray]:
    return {
        "static": _static(),
        "body": _body_group(frame, "body"),
        "stripe": _body_group(frame, "stripe"),
        "wheels": _body_group(frame, "wheels"),
        "glass": _fragments(frame, True),
        "debris": _fragments(frame, False),
    }


def _previous_positions(current: dict[str, np.ndarray], previous: dict[str, np.ndarray], reset: bool) -> np.ndarray:
    rows = []
    for name, value in current.items():
        old = previous.get(name)
        persistent = not reset and name != "static" and old is not None and len(old) == len(value)
        rows.append(old[:, :3] if persistent else value[:, :3])
    return np.ascontiguousarray(np.vstack(rows), np.float32)


def scene(frame: int):
    """Return the stable temporal contract consumed by splat-dlss/input.py."""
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
    current_camera = _camera(frame)
    previous_camera = current_camera.copy() if reset else _camera(frame - 1)
    if splats.shape[1] != 14 or old.shape != (len(splats), 3):
        raise RuntimeError("temporal row identity changed")
    if not np.isfinite(splats).all() or not np.isfinite(old).all():
        raise RuntimeError("scene contains non-finite values")
    return (
        "impact/three-quarter-follow",
        current_camera,
        WIDTH,
        HEIGHT,
        splats,
        old,
        previous_camera,
        reset,
    )


def inspect(frames=(0, CONTACT_FRAME, 47, GLASS_BREAK_FRAME, 65, ROOF_CONTACT_FRAME, SETTLE_FRAME, 143)):
    for frame in frames:
        label, _, width, height, splats, old, _, reset = scene(frame)
        moving = np.linalg.norm(splats[:, :3] - old, axis=1) > 1e-5
        state = _state(frame)
        print(frame, label, f"{width}x{height}", len(splats), int(moving.sum()), reset, {key: round(value, 4) for key, value in state.items()})


if __name__ == "__main__":
    inspect(tuple(map(int, sys.argv[1:])) or (0, CONTACT_FRAME, 47, GLASS_BREAK_FRAME, 65, ROOF_CONTACT_FRAME, SETTLE_FRAME, 143))
