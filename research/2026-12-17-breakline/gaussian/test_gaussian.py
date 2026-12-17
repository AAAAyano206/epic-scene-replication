"""Focused tests for Breakline 3DGS camera and placement math."""

from __future__ import annotations

import unittest
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from district import blender_camera_packet


class CameraPacketTests(unittest.TestCase):
    def test_identity_blender_camera_faces_negative_world_z(self) -> None:
        view, intrinsics = blender_camera_packet(np.eye(4), 36.0, 1000, 500)
        point = np.array([0.0, 0.0, -10.0, 1.0])
        camera_point = view @ point
        self.assertTrue(np.allclose(camera_point[:3], [0.0, 0.0, 10.0]))
        self.assertTrue(np.allclose(intrinsics[0], [1000.0, 0.0, 500.0]))
        self.assertTrue(np.allclose(intrinsics[1], [0.0, 1000.0, 250.0]))

    def test_camera_shift_and_pixel_aspect(self) -> None:
        _, intrinsics = blender_camera_packet(
            np.eye(4),
            18.0,
            800,
            600,
            shift_x=0.1,
            shift_y=-0.05,
            pixel_aspect_x=2.0,
            pixel_aspect_y=1.0,
        )
        self.assertAlmostEqual(float(intrinsics[0, 0]), 400.0)
        self.assertAlmostEqual(float(intrinsics[1, 1]), 800.0)
        self.assertAlmostEqual(float(intrinsics[0, 2]), 320.0)
        self.assertAlmostEqual(float(intrinsics[1, 2]), 270.0)

    def test_rejects_bad_camera_matrix(self) -> None:
        with self.assertRaises(ValueError):
            blender_camera_packet(np.eye(3), 35.0, 640, 360)


if __name__ == "__main__":
    unittest.main()
