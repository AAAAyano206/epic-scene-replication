"""Minimal interface to the local differentiable Gaussian rasterizer."""

from __future__ import annotations

import ctypes as ct
import math
import os
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation


RUNTIME = Path(os.environ.get("SPLAT_RUNTIME", ".runtime/splats"))
K0 = 0.28209479177387814


def camera(
    width: int,
    height: int,
    eye: tuple[float, float, float],
    aim: tuple[float, float, float],
    focal: float,
) -> np.ndarray:
    eye_vector = np.asarray(eye, dtype=float)
    forward = np.asarray(aim, dtype=float) - eye_vector
    forward /= np.linalg.norm(forward)
    right = np.cross((0.0, 1.0, 0.0), forward)
    right /= np.linalg.norm(right)
    up = np.cross(forward, right)
    rotation = np.stack((right, up, forward))
    return np.array(
        [
            *np.column_stack((rotation, -rotation @ eye_vector)).ravel(),
            focal,
            focal,
            width / 2,
            height / 2,
            0.045,
            300.0,
        ],
        dtype="f",
    )


def draw(vertices: np.ndarray, width: int, height: int, cam: np.ndarray) -> np.ndarray:
    library = ct.CDLL(str(RUNTIME / "render.dylib"))
    pointer = np.ctypeslib.ndpointer(dtype="f", flags="C_CONTIGUOUS")
    library.draw.argtypes = [ct.c_int, ct.c_int, pointer, ct.c_int, ct.c_int, pointer, pointer]
    library.draw.restype = ct.c_int
    output = np.zeros((height, width, 5), dtype="f")
    vertices = np.ascontiguousarray(vertices, dtype="f")
    cam = np.ascontiguousarray(cam, dtype="f")
    result = library.draw(len(vertices), vertices.shape[1], vertices, width, height, cam, output)
    if result:
        raise RuntimeError(f"Gaussian rasterizer returned {result}")
    return output


def bgr(output: np.ndarray) -> np.ndarray:
    opacity = output[:, :, 3:4]
    rgb = (output[:, :, :3] / np.maximum(opacity, 0.03)).clip(0.0, 1.0)
    return np.uint8(rgb[:, :, ::-1] * 255.0 + 0.5)


__all__ = ["K0", "bgr", "camera", "draw"]
