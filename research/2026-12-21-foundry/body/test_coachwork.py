from __future__ import annotations

import unittest
import numpy as np

from coachwork import bind, wrinkle


class CoachworkMathTest(unittest.TestCase):
    def test_preimpact_is_bitwise_unchanged(self):
        rng = np.random.default_rng(20261221)
        original = rng.normal(size=(80, 3)).astype(np.float32)
        normal = rng.normal(size=(80, 3)).astype(np.float32)
        normal /= np.linalg.norm(normal, axis=1, keepdims=True)
        result, abrasion = wrinkle(original, normal, np.zeros_like(original), np.zeros(80), True)
        self.assertTrue(np.array_equal(result, original))
        self.assertTrue(np.array_equal(abrasion, np.zeros(80, dtype=np.float32)))

    def test_wrinkle_is_bounded_and_attached(self):
        rng = np.random.default_rng(4)
        original = rng.normal(size=(150, 3)).astype(np.float32)
        normal = np.zeros_like(original); normal[:, 2] = 1
        delta = np.zeros_like(original); delta[:, 0] = 0.13
        result, abrasion = wrinkle(original, normal, delta, np.ones(150), True)
        residual = result - original - delta
        self.assertLessEqual(float(np.linalg.norm(residual, axis=1).max()), 0.00751)
        self.assertGreater(float(abrasion.max()), 0.1)

    def test_binding_partitions_unity(self):
        rng = np.random.default_rng(9)
        points = rng.normal(size=(40, 3))
        cage = rng.normal(size=(225, 3))
        nodes, weights = bind(points, cage)
        self.assertEqual(nodes.shape, (40, 12))
        self.assertTrue(np.allclose(weights.sum(axis=1), 1.0))


if __name__ == "__main__":
    unittest.main()
