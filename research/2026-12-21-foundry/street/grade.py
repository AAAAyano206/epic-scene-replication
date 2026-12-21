"""Conservative measured-street composite for the Foundry cameras.

The function accepts one already projected RGBA/depth pair.  It never moves a
measured point and never writes over a foreground surface.  The tighter
depth-edge guard is deliberately paired with a less wasteful density gate so
dense, locally coherent facade pixels survive more often than in Forge.
"""
from __future__ import annotations

import cv2 as cv
import numpy as np


HEIGHT, WIDTH = 588, 1344
Y, X = np.mgrid[-293.5:294, -671.5:672].astype(np.float32)


def smooth(value: np.ndarray) -> np.ndarray:
    value = np.clip(value, 0.0, 1.0)
    return value * value * (3.0 - 2.0 * value)


def compose(i: int, im: np.ndarray, dist: np.ndarray, mat: np.ndarray, f: float,
            data: np.ndarray, dep: np.ndarray) -> tuple[np.ndarray, dict[str, float | int]]:
    """Blend a measured projection into a Blender negative.

    ``dist`` and ``dep`` are axial metres.  ``mat`` is the camera world matrix,
    and ``f`` is focal length in pixels.  The return image is BGR uint8.
    """
    if im.shape != (HEIGHT, WIDTH, 3) or im.dtype != np.uint8:
        raise ValueError((im.shape, im.dtype))
    if data.shape != (HEIGHT, WIDTH, 4) or dep.shape != (HEIGHT, WIDTH):
        raise ValueError((data.shape, dep.shape))
    if not np.isfinite(dist).all() or not np.isfinite(dep).all():
        raise ValueError("non-finite street depth")

    alpha = data[..., 3].astype(np.float32) / 255.0
    matrix = np.asarray(mat, np.float32)

    def world(axis: int) -> np.ndarray:
        ray = (matrix[axis, 0] * X - matrix[axis, 1] * Y) / np.float32(f)
        return matrix[axis, 3] + dep * (ray - matrix[axis, 2])

    wx, wy, wz = world(0), world(1), world(2)
    # Retain measured buildings outside both carriageways.  A soft 2.8 m
    # transition absorbs projector uncertainty without covering the road.
    outside_road = smooth((np.abs(wx - 340.0) - 13.82) / 2.8)
    outside_road *= smooth((np.abs(wy - 640.0) - 13.82) / 2.8)
    above_ground = smooth((wz - 0.28) / 1.85)

    # Use an eroded nearest surface so a vehicle, cable, fragment or its depth
    # edge wins even when anti-aliasing places the measured pixel beside it.
    hold = cv.erode(dist.astype(np.float32), np.ones((7, 7), np.uint8))
    separation = hold - dep
    visible = smooth((separation - 0.18) / 1.28)
    visible *= smooth((hold - 15.8) / 8.0)
    visible *= smooth((dep - 8.5) / 6.5)

    # Dense local support is a more useful confidence measure than raw alpha.
    # The closing fills sub-pixel splat holes, then the eroded core downweights
    # isolated halos at roofs and lamp posts.
    closed = cv.morphologyEx(alpha, cv.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    density = cv.GaussianBlur(closed, (17, 17), 3.6)
    core = cv.erode(closed, np.ones((5, 5), np.uint8))
    support = smooth((density - 0.105) / 0.54) * (0.48 + 0.52 * core)

    haze = np.minimum(0.84, 0.198 + dep * 0.00275)[..., None]
    measured = data[..., :3].astype(np.float32) * (1.0 - haze)
    measured += np.array([217.0, 216.0, 214.0], np.float32) * haze
    delta = measured - im.astype(np.float32)
    divergence = np.mean(np.abs(delta), axis=2)
    coherent = 1.0 - 0.68 * smooth((divergence - 30.0) / 70.0)

    weight = alpha * outside_road * above_ground * visible * support * coherent
    weight *= 0.67 * smooth((dist - 15.8) / 8.5)
    # A final local-support gate removes sub-threshold edge wisps without the
    # broad 9x9 attenuation that discarded many valid Forge facade pixels.
    stable = cv.GaussianBlur(weight, (7, 7), 1.45)
    weight *= smooth((stable - 0.006) / 0.047)

    result = np.clip(im.astype(np.float32) + weight[..., None] * delta + 0.5,
                     0.0, 255.0).astype(np.uint8)
    stats: dict[str, float | int] = {
        "frame": int(i),
        "raw": int(np.count_nonzero(alpha > 0.015)),
        "visible": int(np.count_nonzero(weight > 0.015)),
        "fraction": round(float(np.mean(weight > 0.015)), 6),
        "weight": round(float(np.mean(weight)), 6),
        "maximum": round(float(np.max(weight)), 6),
        "near_leaks": int(np.count_nonzero((hold < 15.8) & (weight > 0.001))),
    }
    return result, stats


__all__ = ["compose"]
