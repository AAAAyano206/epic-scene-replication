import json
from pathlib import Path
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from interior import build  # noqa: E402


class CabinTest(unittest.TestCase):
    def test_contract_and_budget(self):
        parts = build(HERE.parent)
        self.assertEqual(len(parts), 2)
        total = 0
        for mesh, transforms in parts:
            self.assertEqual(mesh.dtype, np.float32)
            self.assertEqual(mesh.shape[1], 10)
            self.assertEqual(len(mesh) % 3, 0)
            self.assertTrue(np.isfinite(mesh).all())
            self.assertTrue(set(np.unique(mesh[:, 9])).issubset({40.0, 41.0, 42.0, 43.0}))
            total += len(mesh) // 3
            if transforms is not None:
                self.assertEqual(transforms.shape, (2150, 4, 4))
                self.assertTrue(np.isfinite(transforms).all())
        self.assertLess(total, 160_000)

    def test_left_hand_drive_and_clearances(self):
        report = json.loads((HERE / "validation.json").read_text())
        self.assertEqual(report["driver_seat"], "left, x < 0")
        self.assertLess(report["steering_wheel_centre_m"][0], 0)
        self.assertGreater(report["motion"]["roof_clearance_m"], 0.045)
        self.assertGreater(report["motion"]["motion_bounds_m"][0][2], 0.11)
        self.assertGreater(report["motion"]["left_window_clearance_m"], 0.015)
        self.assertGreater(report["motion"]["centreline_clearance_m"], 0.03)
        self.assertGreaterEqual(report["motion"]["motion_bounds_m"][0][2], .396)
        self.assertGreaterEqual(report["footwell_floor_minimum_z_m"], .365)
        self.assertEqual(
            report["motion_sha256"],
            "c59fd27a1c58724b938116027f0be6cbe1088d605b31db96d9cc67e2473b4ae8",
        )

    def test_side_windows_are_open(self):
        fixed = build(HERE.parent)[0][0].reshape(-1, 3, 10)
        centroids = fixed[:, :, :3].mean(axis=1)
        colours = fixed[:, :, 6:9].mean(axis=1)
        door_material = np.all(np.isclose(colours, (.14, .15, .16), atol=1e-5), axis=1)
        blocked = door_material & (np.abs(centroids[:, 0]) > .78) & (centroids[:, 2] >= 1.20)
        self.assertFalse(blocked.any())

    def test_live_motion_matches_baked_final_motion(self):
        with np.load(HERE / "cabin.npz", allow_pickle=False) as source:
            cached = source["driver_transforms"]
        live = build(HERE.parent)[1][1]
        self.assertLess(float(np.max(np.abs(live - cached))), 3e-7)


if __name__ == "__main__":
    unittest.main()
