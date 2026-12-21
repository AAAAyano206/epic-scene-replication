import unittest
import numpy as np

from hardening import E, FAILURE, HARDENING, ULTIMATE, YIELD, return_map


class ReturnMappingTest(unittest.TestCase):
    def test_tension_reversal_and_broken_force(self):
        p = np.zeros_like(E); a = np.zeros_like(E); broken = np.zeros(len(E), bool)
        history = []
        for strain in (0.0, 0.004, 0.010, 0.004, -0.003, -0.012, 0.0):
            stress, p, a, broken = return_map(np.full_like(E, strain), p, a, broken)
            history.append(stress.copy())
        self.assertTrue(np.all(np.isfinite(history)))
        self.assertGreater(history[2][0], 0)
        self.assertLess(history[5][0], 0)
        self.assertTrue(np.all(a >= np.abs(p) - 1e-9))
        # Force must be exactly zero once a connector is released.
        b = np.ones(len(E), bool)
        stress, *_ = return_map(np.ones_like(E), p, a, b)
        self.assertTrue(np.all(stress == 0))


if __name__ == "__main__":
    unittest.main()
