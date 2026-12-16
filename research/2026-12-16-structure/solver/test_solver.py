#!/usr/bin/env python3

import unittest

import numpy as np

from model import build_vehicle
from solve import SolverConfig, critical_time_step, solve


class SolverTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = build_vehicle()
        cls.result = solve(cls.model, SolverConfig(duration=0.35, time_step=0.00025, output_fps=240))

    def test_model_has_unique_nonzero_members(self):
        pairs = [tuple(row) for row in self.model.members]
        self.assertEqual(len(pairs), len(set(pairs)))
        self.assertTrue(np.all(self.result.rest_lengths > 0.1))

    def test_step_is_below_linearized_limit(self):
        self.assertLess(0.00025 / critical_time_step(self.model), 0.30)

    def test_contact_and_plasticity_are_solved(self):
        self.assertGreater(float(self.result.contact_force.max()), 1000.0)
        self.assertGreater(float(np.max(np.abs(self.result.plastic_strain[-1]))), 1.0e-5)
        roof = np.asarray(["-roof-" in label for label in self.model.labels])
        self.assertGreater(float(self.result.contact_force[:, roof].max()), 100.0)

    def test_damage_persists_after_unloading(self):
        accumulated = np.max(np.abs(self.result.plastic_strain), axis=1)
        self.assertTrue(np.all(np.diff(accumulated) >= -1.0e-7))

    def test_no_prescribed_damage_state(self):
        initial = solve(self.model, SolverConfig(duration=0.01, vertical_velocity=0.0, roll_rate=0.0, forward_velocity=0.0))
        self.assertEqual(float(np.max(np.abs(initial.plastic_strain))), 0.0)


if __name__ == "__main__":
    unittest.main()

