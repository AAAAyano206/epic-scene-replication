"""Two-car 3D Gaussian diagnostic scene driven by one 158-frame trajectory."""

from __future__ import annotations

import json
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from field import K0, camera


HERE = Path(__file__).resolve().parent
FRAMES = json.loads((HERE / "trajectory.json").read_text())["frames"]
assert len(FRAMES) == 158


def _rgb_to_dc(rgb: np.ndarray) -> np.ndarray:
    return (rgb - 0.5) / K0


def _tint(v: np.ndarray, rgb: tuple[float, float, float], strength: float) -> np.ndarray:
    out = v.copy()
    base = np.clip(out[:, 11:14] * K0 + 0.5, 0.0, 1.0)
    light = np.clip(base @ np.array([0.22, 0.68, 0.1]), 0.0, 1.0)
    target = np.asarray(rgb)[None] * (0.48 + 0.74 * light[:, None])
    mixed = base * (1.0 - strength) + target * strength
    out[:, 11:14] = _rgb_to_dc(np.clip(mixed, 0.004, 0.98))
    return out.astype("f")


@lru_cache(None)
def _assets() -> tuple[np.ndarray, np.ndarray]:
    data = np.load(Path(os.getenv("VEHICLE_NPZ", HERE / "vehicles.npz")))
    black = _tint(data["black"][:, :14], (0.035, 0.043, 0.052), 0.88)
    yellow = _tint(data["yellow"][:, :14], (0.94, 0.58, 0.035), 0.9)
    # The source Gaussians use +Y up. The renderer scene uses -Y up.
    black[:, 1] *= -1
    yellow[:, 1] *= -1
    for asset, scale in ((black, 1.48), (yellow, 1.39)):
        asset[:, :3] *= scale
        asset[:, 4:7] *= scale
    return black, yellow


def _quat_mul(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    w = a[:, 0] * b[0] - a[:, 1:] @ b[1:]
    xyz = a[:, 1:] * b[0] + a[:, 0:1] * b[1:] + np.cross(b[1:], a[:, 1:])
    return np.column_stack((w, xyz)).astype("f")


def _vehicle(asset: np.ndarray, state: dict, prior: bool = False) -> np.ndarray:
    out = asset.copy()
    x, z = state["position"]
    yaw = np.deg2rad(state["yaw_deg"])
    matrix = Rotation.from_euler("y", yaw).as_matrix().astype("f")
    # A controlled local displacement visualizes the solver's crush state. It is
    # intentionally small and remains a diagnostic, not a material fracture model.
    crush = float(state.get("crush_m", 0.0))
    if crush > 0:
        local = out[:, :3]
        point = np.asarray(state["crush_point_local"], dtype="f")
        direction = np.asarray(state["crush_direction_local"], dtype="f")
        direction /= np.linalg.norm(direction)
        distance = np.sqrt((local[:, 0] - point[0]) ** 2 + (local[:, 2] - point[1]) ** 2)
        displacement = crush * np.exp(-((distance / 0.72) ** 2))
        out[:, 0] += displacement * direction[0]
        out[:, 2] += displacement * direction[1]
    out[:, :3] = out[:, :3] @ matrix.T
    out[:, :3] += np.array([x, -0.045, z], "f")
    yaw_q = Rotation.from_euler("y", yaw).as_quat(scalar_first=True).astype("f")
    out[:, 7:11] = _quat_mul(out[:, 7:11], yaw_q)
    return out


@lru_cache(None)
def _road() -> np.ndarray:
    rows: list[np.ndarray] = []
    x, z = np.meshgrid(np.arange(-13.0, 13.01, 0.22), np.arange(-20.0, 190.01, 0.22))
    xyz = np.column_stack((x.ravel(), np.zeros(x.size), z.ravel())).astype("f")
    road = np.zeros((len(xyz), 14), "f")
    road[:, :3] = xyz
    road[:, 3] = 0.985
    road[:, 4:7] = (0.145, 0.012, 0.145)
    road[:, 7] = 1.0
    noise = np.random.default_rng(16169517).uniform(-0.025, 0.025, (len(xyz), 1))
    road[:, 11:14] = _rgb_to_dc(np.clip(np.array([0.115, 0.13, 0.145]) + noise, 0, 1))
    rows.append(road)

    for lane_x in (-4.0, 0.0, 4.0):
        z = np.arange(-20.0, 190.0, 0.12)
        keep = (np.floor((z + 20.0) / 2.4).astype(int) % 2) == 0
        z = z[keep]
        line = np.zeros((len(z), 14), "f")
        line[:, :3] = np.column_stack((np.full(len(z), lane_x), np.full(len(z), -0.014), z))
        line[:, 3] = 0.995
        line[:, 4:7] = (0.07, 0.009, 0.11)
        line[:, 7] = 1.0
        line[:, 11:14] = _rgb_to_dc(np.tile([0.78, 0.8, 0.72], (len(z), 1)))
        rows.append(line)
    return np.vstack(rows).astype("f")


def _camera(frame: int, view: str) -> np.ndarray:
    states = FRAMES[frame]
    black = np.asarray(states["black"]["position"], float)
    yellow = np.asarray(states["yellow"]["position"], float)
    center = 0.5 * (black + yellow)
    if view == "overhead":
        return camera(1344, 756, eye=(center[0] + 0.3, -15.5, center[1] - 0.8),
                      aim=(center[0], 0.0, center[1] + 0.2), zoom=1.65,
                      principal=(836, 470))
    return camera(1344, 756, eye=(center[0] + 7.4, -10.2, center[1] - 7.8),
                  aim=(center[0] - 0.25, -0.36, center[1] + 0.7), zoom=1.46,
                  principal=(836, 470))


def _state(i: int) -> dict:
    frame = FRAMES[i]
    return {
        "frame": i,
        "contact": bool(frame.get("contact", False)),
        "gap_m": frame.get("gap_m"),
        "black": frame["black"],
        "yellow": frame["yellow"],
        "contact_point": frame.get("contact_point"),
    }


def scene(i: int, view: str | None = None):
    assert 0 <= i < 158
    view = view or os.getenv("VIEW", "overhead")
    previous = max(0, i - 1)
    black, yellow = _assets()
    now = FRAMES[i]
    old = FRAMES[previous]
    env = _road() if view == "overhead" else np.empty((0, 14), dtype="f")
    current = np.vstack((_vehicle(black, now["black"]), _vehicle(yellow, now["yellow"])))
    prior = np.vstack((_vehicle(black, old["black"], True), _vehicle(yellow, old["yellow"], True)))
    vertices = np.vstack((env, current)).astype("f")
    old_vertices = np.vstack((env[:, :3], prior[:, :3])).astype("f")
    return view, _camera(i, view), 1344, 756, vertices, old_vertices, _camera(previous, view), i == 0

