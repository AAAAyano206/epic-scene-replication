#!/usr/bin/env python3
"""Focused ABI and numerical tests for the standalone CPU splat renderer."""

from __future__ import annotations

import ctypes
import subprocess
import unittest
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "skills/vehicle-splats/splat.cpp"
BUILD = ROOT / ".runtime/splats/engine"
LIBRARY = ROOT / ".runtime/splats/render.dylib"
C0 = 0.28209479177387814


def compile_renderer() -> None:
    BUILD.mkdir(parents=True, exist_ok=True)
    subprocess.run(
        [
            "clang++",
            "-std=c++17",
            "-O3",
            "-ffast-math",
            "-fPIC",
            "-dynamiclib",
            str(SOURCE),
            "-o",
            str(LIBRARY),
            "-pthread",
            "-Wall",
            "-Wextra",
            "-Werror",
        ],
        check=True,
    )


def camera(width: int, height: int, focal: float = 100.0) -> np.ndarray:
    return np.array(
        [
            1,
            0,
            0,
            0,
            0,
            1,
            0,
            0,
            0,
            0,
            1,
            0,
            focal,
            focal,
            width / 2,
            height / 2,
            0.1,
            100,
        ],
        dtype=np.float32,
    )


def splat(
    xyz=(0.0, 0.0, 3.0),
    opacity=0.8,
    scale=(0.1, 0.1, 0.1),
    quaternion=(1.0, 0.0, 0.0, 0.0),
    color=(0.25, 0.5, 0.75),
    degree=0,
) -> np.ndarray:
    stride = (14, 23, 38, 59)[degree]
    row = np.zeros(stride, dtype=np.float32)
    row[:11] = [*xyz, opacity, *scale, *quaternion]
    row[11:14] = (np.asarray(color) - 0.5) / C0
    return row


class Renderer:
    def __init__(self) -> None:
        self.library = ctypes.CDLL(str(LIBRARY))
        self.draw = self.library.draw
        pointer = ctypes.POINTER(ctypes.c_float)
        self.draw.argtypes = [
            ctypes.c_int,
            ctypes.c_int,
            pointer,
            ctypes.c_int,
            ctypes.c_int,
            pointer,
            pointer,
        ]
        self.draw.restype = ctypes.c_int

    def __call__(self, rows: np.ndarray, width=33, height=33, view=None) -> np.ndarray:
        rows = np.ascontiguousarray(np.atleast_2d(rows), dtype=np.float32)
        view = camera(width, height) if view is None else np.ascontiguousarray(view)
        output = np.zeros((height, width, 5), dtype=np.float32)
        pointer = ctypes.POINTER(ctypes.c_float)
        code = self.draw(
            len(rows),
            rows.shape[1],
            rows.ctypes.data_as(pointer),
            width,
            height,
            view.ctypes.data_as(pointer),
            output.ctypes.data_as(pointer),
        )
        if code:
            raise RuntimeError(f"renderer returned {code}")
        return output


class SplatTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        compile_renderer()
        cls.renderer = Renderer()

    def test_single_center_pixel_is_premultiplied_and_has_metric_depth(self) -> None:
        image = self.renderer(splat())
        center = image[16, 16]
        np.testing.assert_allclose(center[:4], [0.2, 0.4, 0.6, 0.8], atol=2e-5)
        self.assertAlmostEqual(float(center[4]), 3.0, places=5)
        self.assertLess(float(image[0, 0, 3]), 1e-8)

    def test_front_to_back_order_and_depth(self) -> None:
        front = splat(xyz=(0, 0, 2), opacity=0.5, color=(1, 0, 0))
        back = splat(xyz=(0, 0, 3), opacity=0.5, color=(0, 0, 1))
        # Reverse input order to ensure depth sorting is observable.
        center = self.renderer(np.stack([back, front]))[16, 16]
        np.testing.assert_allclose(center[:4], [0.5, 0, 0.25, 0.75], atol=2e-5)
        self.assertAlmostEqual(float(center[4]), 7 / 3, places=5)

    def test_near_and_far_clipping(self) -> None:
        rows = np.stack([splat(xyz=(0, 0, 0.05)), splat(xyz=(0, 0, 101))])
        self.assertEqual(float(self.renderer(rows)[..., 3].max()), 0.0)

    def test_anisotropic_quaternion_rotates_projected_footprint(self) -> None:
        horizontal = splat(xyz=(0, 0, 4), scale=(0.3, 0.03, 0.03))
        vertical = splat(
            xyz=(0, 0, 4),
            scale=(0.3, 0.03, 0.03),
            quaternion=(2**-0.5, 0, 0, 2**-0.5),
        )
        a = self.renderer(horizontal)
        b = self.renderer(vertical)
        self.assertGreater(float(a[16, 21, 3]), 100 * float(a[21, 16, 3]))
        self.assertGreater(float(b[21, 16, 3]), 100 * float(b[16, 21, 3]))

    def test_degree_one_color_changes_with_view_direction(self) -> None:
        positive = splat(xyz=(1, 0, 3), opacity=1, color=(0.5, 0.5, 0.5), degree=1)
        negative = splat(xyz=(-1, 0, 3), opacity=1, color=(0.5, 0.5, 0.5), degree=1)
        # l=1,m=1 is -C1*x in the reference real-SH convention.
        positive[20] = 0.7
        negative[20] = 0.7
        view = camera(1, 1, focal=0.001)
        image_a = self.renderer(positive, 1, 1, view)[0, 0]
        image_b = self.renderer(negative, 1, 1, view)[0, 0]
        self.assertLess(float(image_a[0]), float(image_b[0]))
        self.assertAlmostEqual(float(image_a[1]), float(image_b[1]), places=5)

    def test_zero_higher_bands_match_dc_for_all_supported_strides(self) -> None:
        expected = self.renderer(splat(degree=0))[16, 16]
        for degree in (1, 2, 3):
            with self.subTest(degree=degree):
                actual = self.renderer(splat(degree=degree))[16, 16]
                np.testing.assert_allclose(actual, expected, atol=1e-6)

    def test_rejects_bad_stride_and_oversized_count(self) -> None:
        pointer = ctypes.POINTER(ctypes.c_float)
        row = splat()
        view = camera(1, 1)
        output = np.zeros(5, np.float32)
        args = (
            row.ctypes.data_as(pointer),
            view.ctypes.data_as(pointer),
            output.ctypes.data_as(pointer),
        )
        self.assertEqual(self.renderer.draw(1, 15, args[0], 1, 1, args[1], args[2]), -2)
        self.assertEqual(
            self.renderer.draw(3_000_001, 14, args[0], 1, 1, args[1], args[2]), -3
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
