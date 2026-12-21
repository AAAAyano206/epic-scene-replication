from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]


class MaterialCacheTest(unittest.TestCase):
    def test_production_cache(self) -> None:
        output = ROOT / ".runtime/forge/material/material-shell.npz"
        self.assertTrue(output.is_file())
        report = json.loads(output.with_suffix(".json").read_text())
        self.assertTrue(report["passed"])
        self.assertEqual(report["hz"], 120)
        self.assertEqual(report["frames"], 1561)
        with np.load(output) as cache:
            self.assertEqual(cache["displacement"].shape, (1561, 2, 225, 3))
            self.assertEqual(cache["node_damage"].shape, (1561, 2, 225))
            self.assertTrue(np.isfinite(cache["displacement"]).all())
            self.assertTrue(np.all(cache["displacement"][0] == 0))
            magnitude = np.linalg.norm(cache["displacement"], axis=3).max(axis=2)
            self.assertEqual(np.flatnonzero(magnitude[:, 0] > 1e-4)[0], 664)
            self.assertEqual(np.flatnonzero(magnitude[:, 1] > 1e-4)[0], 944)
            self.assertGreater(float(np.max(np.abs(cache["displacement"]))), 0.20)
            self.assertLess(float(np.max(np.abs(cache["displacement"]))), 0.70)
            # The solver stores permanent set at the end of the shot.
            self.assertGreater(float(np.max(np.abs(cache["displacement"][-1]))), 0.08)
            self.assertEqual((cache["spotweld_break_frame"] >= 0).sum(axis=1).tolist(), [4, 2])


if __name__ == "__main__":
    unittest.main()
