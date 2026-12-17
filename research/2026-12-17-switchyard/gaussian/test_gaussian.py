"""Focused tests for Switchyard 3DGS camera and packet math."""

from __future__ import annotations

import unittest
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from gaussian.district import blender_camera_packet
from gaussian.packets import camera_matrix, packet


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

    def test_packet_optical_axis_projects_to_principal_point(self) -> None:
        eye = np.array([12.0, -7.0, 2.5])
        target = np.array([22.0, 9.0, 1.0])
        matrix = camera_matrix(eye, target, 4.5)
        view, intrinsics = blender_camera_packet(matrix, 27.0, 1280, 560)
        camera_point = view @ np.r_[target, 1.0]
        pixel = np.array([
            camera_point[0] * intrinsics[0, 0] / camera_point[2] + intrinsics[0, 2],
            camera_point[1] * intrinsics[1, 1] / camera_point[2] + intrinsics[1, 2],
        ])
        self.assertTrue(np.allclose(pixel, [640.0, 280.0], atol=1.0e-4))
        self.assertTrue(np.allclose(matrix[:3, 3], eye))

    def test_locked_a_camera_packet_is_finite(self) -> None:
        state = np.load(ROOT / "physics/state.npz", allow_pickle=False)["state"]
        values = packet(state, [], 861, 1280, 560)
        self.assertEqual(int(values["frame"]), 861)
        self.assertEqual(values["view"].shape, (4, 4))
        self.assertTrue(np.isfinite(values["view"]).all())
        self.assertTrue(np.isfinite(values["K"]).all())
        self.assertTrue(np.allclose(values["K"][2], [0.0, 0.0, 1.0]))


if __name__ == "__main__":
    unittest.main()
