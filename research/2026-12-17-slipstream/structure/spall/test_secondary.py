from __future__ import annotations

import unittest
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from secondary import SecondaryBreakup


def area(triangles: np.ndarray) -> float:
    cross = np.cross(triangles[:, 1] - triangles[:, 0], triangles[:, 2] - triangles[:, 0])
    return float(0.5 * np.linalg.norm(cross, axis=1).sum())


class SecondaryBreakupTest(unittest.TestCase):
    def setUp(self) -> None:
        count = 256
        departure = np.zeros((count, 3), dtype=np.float64)
        departure[:, 2] = -3.0
        landing = np.full(count, 0.32, dtype=np.float64)
        self.secondary = SecondaryBreakup(departure, landing, 120)
        selected = np.flatnonzero(self.secondary.selected)
        self.assertGreater(len(selected), 0)
        self.identity = selected[:1]
        self.triangle = np.asarray(
            [[[0.0, 0.0, 0.001], [0.03, 0.0, 0.001], [0.0, 0.02, 0.001]]],
            dtype=np.float64,
        )

    def test_subdivision_conserves_area_and_centroid_before_contact(self) -> None:
        landing = np.asarray((0.32,))
        fragments, mapping, active = self.secondary.expand(
            self.triangle,
            self.identity,
            np.asarray((0.10,)),
            landing,
        )
        self.assertEqual(fragments.shape, (3, 3, 3))
        self.assertTrue(np.array_equal(mapping, np.zeros(3, dtype=np.int64)))
        self.assertFalse(active.any())
        self.assertAlmostEqual(area(fragments), area(self.triangle), places=12)
        np.testing.assert_allclose(
            fragments.reshape(-1, 3).mean(axis=0),
            self.triangle.reshape(-1, 3).mean(axis=0),
            atol=1.0e-12,
        )

    def test_delayed_contact_separates_without_losing_area(self) -> None:
        identity = int(self.identity[0])
        landing = np.asarray((0.32,))
        onset = 0.32 + int(self.secondary.delay[identity]) / 120.0
        at_onset, _, active_at = self.secondary.expand(
            self.triangle, self.identity, np.asarray((onset,)), landing
        )
        after, _, active_after = self.secondary.expand(
            self.triangle, self.identity, np.asarray((onset + 0.04,)), landing
        )
        self.assertFalse(active_at.any())
        self.assertTrue(active_after.all())
        self.assertAlmostEqual(area(at_onset), area(self.triangle), places=12)
        self.assertAlmostEqual(area(after), area(self.triangle), places=12)
        self.assertGreater(
            np.linalg.norm(after.mean(axis=1) - at_onset.mean(axis=1), axis=1).max(),
            0.001,
        )


if __name__ == "__main__":
    unittest.main()
