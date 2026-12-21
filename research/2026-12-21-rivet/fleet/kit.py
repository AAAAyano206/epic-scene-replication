"""Unified Rivet vehicle assets for the native chase renderer.

``upgrade`` adds a fixed, recognisable equipment package to both hero pickups.
``traffic`` loads one of the three CC0 Tevy traffic cars and returns the same
16-float expanded vertex layout consumed by ``stage/project.py``.
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import numpy as np

from glbmesh import load


ROOT = Path(__file__).resolve().parents[3]
CACHE = ROOT / ".runtime/rivet/fleet"
TRAFFIC = {
    "van": "delivery-van-plain.glb",
    "city_taxi": "city-taxi-plain.glb",
    "yellow_taxi": "yellow-taxi-plain.glb",
}


def _row(xyz: np.ndarray, normal: np.ndarray, material: int) -> np.ndarray:
    count = len(xyz)
    return np.column_stack((xyz, normal, np.zeros((count, 2)),
                            np.full(count, material), np.zeros((count, 7)))).astype("f4")


def _quad(a, b, c, d, material=7) -> np.ndarray:
    xyz = np.asarray([a, b, c, a, c, d], np.float32)
    normal = np.cross(xyz[1] - xyz[0], xyz[2] - xyz[0])
    normal /= max(float(np.linalg.norm(normal)), 1e-8)
    return _row(xyz, np.tile(normal, (6, 1)), material)


def _box(center, size, material=7) -> np.ndarray:
    x, y, z = np.asarray(center, float)
    w, l, h = np.asarray(size, float) / 2
    p = np.asarray([[x-w, y-l, z-h], [x+w, y-l, z-h], [x+w, y+l, z-h], [x-w, y+l, z-h],
                    [x-w, y-l, z+h], [x+w, y-l, z+h], [x+w, y+l, z+h], [x-w, y+l, z+h]])
    faces = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4),
             (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    return np.vstack([_quad(*(p[i] for i in face), material) for face in faces])


def _tube(a, b, radius, material=6, sides=12) -> np.ndarray:
    a, b = np.asarray(a, float), np.asarray(b, float)
    axis = b - a
    axis /= np.linalg.norm(axis)
    helper = np.array([0., 0., 1.]) if abs(axis[2]) < .91 else np.array([0., 1., 0.])
    u = np.cross(axis, helper); u /= np.linalg.norm(u)
    v = np.cross(axis, u)
    angle = np.arange(sides) * (2 * np.pi / sides)
    n = np.cos(angle)[:, None] * u + np.sin(angle)[:, None] * v
    rings = [a + radius * n, b + radius * n]
    parts = []
    for i in range(sides):
        j = (i + 1) % sides
        xyz = np.asarray([rings[0][i], rings[0][j], rings[1][j],
                          rings[0][i], rings[1][j], rings[1][i]], np.float32)
        normals = np.asarray([n[i], n[j], n[j], n[i], n[j], n[i]], np.float32)
        parts.append(_row(xyz, normals, material))
    return np.vstack(parts)


def upgrade(data: np.ndarray) -> np.ndarray:
    """Add the same hero package without altering any source vehicle vertex."""
    data = np.asarray(data, np.float32)
    if data.ndim != 2 or data.shape[1] != 16 or len(data) % 3:
        raise ValueError("expected expanded N x 16 vehicle triangles")
    pieces = []

    # Cab-height bed hoop and diagonal braces. It sits immediately behind the
    # cab and stays inside the body width, leaving lamps and rope hooks visible.
    for side in (-1, 1):
        pieces += [
            _tube((side*.86, -.78, -.26), (side*.86, -.72, .88), .037),
            _tube((side*.86, -.72, .88), (side*.76, -1.22, .23), .033),
            _tube((side*1.03, -2.38, .19), (side*1.03, -.88, .19), .026),
            _tube((side*1.10, -1.43, -.56), (side*1.10, .82, -.56), .035, 7),
        ]
    pieces += [_tube((-.86, -.72, .88), (.86, -.72, .88), .037)]

    # Low front protection, three grille slats and two exposed tow eyes.
    pieces += [_box((0, 2.775, -.48), (1.42, .045, .15), 7)]
    for z in (-.26, -.12, .02):
        pieces += [_box((0, 2.807, z), (1.17, .028, .028), 6)]
    for side in (-1, 1):
        pieces += [_tube((side*.62, -2.81, -.55), (side*.62, -2.89, -.55), .052, 6)]

    # Tailgate frame avoids the outer lamp areas. The centre bar survives crop
    # and rain reflections, giving both hero cars the same rear identity.
    pieces += [
        _box((0, -2.792, .10), (1.21, .025, .040), 7),
        _box((0, -2.792, -.42), (1.21, .025, .040), 7),
        _box((-.585, -2.792, -.16), (.040, .025, .56), 7),
        _box((.585, -2.792, -.16), (.040, .025, .56), 7),
        _tube((.74, -2.67, -.63), (.74, -2.90, -.66), .054, 6),
    ]

    # Five compact roof markers add long-shot identity without forming a light
    # bar or covering the cab silhouette.
    for index, x in enumerate(np.linspace(-.48, .48, 5)):
        pieces += [_box((x, -.03, .982), (.095, .13, .038), 13 if index in (0, 4) else 10)]
    result = np.vstack([data, *pieces]).astype(np.float32)
    if not np.isfinite(result).all() or np.min(result[:, 2]) < -1.01:
        raise ValueError("invalid hero package")
    return result


@lru_cache(maxsize=3)
def _traffic(name: str) -> tuple[np.ndarray, dict]:
    if name not in TRAFFIC:
        raise KeyError(f"traffic asset must be one of {sorted(TRAFFIC)}")
    path = CACHE / TRAFFIC[name]
    if not path.is_file():
        raise FileNotFoundError(path)
    return load(path)


def traffic(name: str) -> np.ndarray:
    """Return an independent copy of a decoded CC0 traffic mesh."""
    return _traffic(name)[0].copy()


def spec(name: str) -> dict:
    report = dict(_traffic(name)[1])
    report["ground_origin_z_m"] = 0.0
    report["wheel_radius_m"] = {"van": .352, "city_taxi": .305,
                                "yellow_taxi": .335}[name]
    return report
