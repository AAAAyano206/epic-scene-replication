from __future__ import annotations

import unittest
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent


class GeometryTargetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.data = np.load(HERE / "target.npz", allow_pickle=False)

    def test_interface(self) -> None:
        data = self.data
        self.assertEqual(data["xyz"].shape, (96, 29, 3))
        self.assertEqual(data["uv"].shape, (96, 29, 2))
        self.assertEqual(data["visible"].shape, (96, 29))
        self.assertEqual(data["name"].shape, (29,))
        self.assertTrue(np.isfinite(data["xyz"]).all())
        self.assertTrue(np.isfinite(data["uv"]).all())

    def test_frozen_local_damage(self) -> None:
        local = self.data["local_xyz"]
        self.assertLess(float(np.ptp(local[47:, 4:], axis=0).max()), 1e-6)
        self.assertGreater(float(np.linalg.norm(np.diff(self.data["xyz"], axis=0), axis=2).max()), 0.01)
        self.assertGreater(float(np.ptp(self.data["wheel_spin"])), 10.0)

    def test_edges_and_projection(self) -> None:
        edge = self.data["edge"]
        self.assertTrue(((edge >= 0) & (edge < len(self.data["name"]))).all())
        self.assertGreater(int(self.data["visible"].sum()), 1)
        self.assertTrue((self.data["depth"] > 0).all())

    def test_mesh_occlusion(self) -> None:
        path = HERE / "occlusion.npz"
        if not path.is_file():
            self.skipTest("run occlusion.py to validate mesh visibility")
        data = np.load(path, allow_pickle=False)
        self.assertEqual(data["score"].shape, (96, 29))
        self.assertEqual(data["visibility"].shape, (96, 29))
        self.assertEqual(data["edge_visibility"].shape, (96, 31))
        self.assertEqual(data["wheel_radius_px"].shape, (96, 4))
        self.assertTrue(((data["score"] >= 0) & (data["score"] <= 1)).all())
        self.assertGreater(float(data["wheel_radius_px"].min()), 1.0)


if __name__ == "__main__":
    unittest.main()
