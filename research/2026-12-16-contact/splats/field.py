"""Minimal Gaussian renderer interface without the PLY authoring dependency."""

from __future__ import annotations

import ctypes as ct
import math
import os
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation


D = Path(os.environ.get("SPLAT_RUNTIME", ".runtime/splats"))
W, H, F, CX, CY = 1672, 941, 1200.0, 836.0, 381.0
K0 = 0.28209479177387814


def camera(w, h, eye=(0, 0, 0), aim=None, zoom=1, roll=0, principal=(CX, CY)):
    eye = np.asarray(eye, dtype=float)
    if aim is None:
        rotation = np.eye(3)
    else:
        z = np.asarray(aim, dtype=float) - eye
        z /= np.linalg.norm(z)
        x = np.cross([0, 1, 0], z)
        x /= np.linalg.norm(x)
        y = np.cross(z, x)
        rotation = Rotation.from_euler("z", roll, degrees=True).as_matrix() @ np.stack([x, y, z])
    scale = zoom * w / W
    return np.array([
        *np.column_stack([rotation, -rotation @ eye]).ravel(),
        F * scale, F * scale,
        w / 2 + (principal[0] - W / 2) * scale,
        h / 2 + (principal[1] - H / 2) * scale,
        0.045, 300.0,
    ], "f")


def color(output):
    opacity = output[:, :, 3:4]
    return (output[:, :, :3] / np.maximum(opacity, 0.03)).clip(0, 1)


def draw(vertices, width, height, cam):
    library = ct.CDLL(str(D / os.getenv("SPLAT_LIB", "render.dylib")))
    pointer = np.ctypeslib.ndpointer(dtype="f", flags="C_CONTIGUOUS")
    library.draw.argtypes = [ct.c_int, ct.c_int, pointer, ct.c_int, ct.c_int, pointer, pointer]
    library.draw.restype = ct.c_int
    output = np.zeros((height, width, 5), "f")
    vertices = np.ascontiguousarray(vertices, dtype="f")
    cam = np.ascontiguousarray(cam, dtype="f")
    result = library.draw(len(vertices), vertices.shape[1], vertices, width, height, cam, output)
    if result:
        raise RuntimeError(result)
    return output
