from __future__ import annotations

import json
import unittest
from pathlib import Path

import numpy as np

from fields import D, build
from revise import revise


class ReviseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.controls, cls.target, _ = build()
        cls.raw = json.loads((D / "judge" / "g3.json").read_text())
        cls.prior = json.loads((D / "g4" / "programs" / "geo.json").read_text())
        cls.flow = D / "g4/programs/g30s-flow.npz"

    def test_real_revision_is_finite_and_local(self):
        controls = {name: value.copy() for name, value in self.controls.items()}
        original_error = controls["error"].copy()
        target = np.zeros_like(controls["body"])
        revised = revise(
            controls,
            target,
            self.target,
            self.raw,
            self.prior,
            self.flow,
        )
        self.assertEqual(revised.shape, target.shape)
        self.assertTrue(np.isfinite(revised).all())
        self.assertEqual(float(np.abs(revised[:7]).max()), 0.0)
        self.assertGreater(float(np.abs(revised[7:28]).max()), 0.1)
        self.assertGreater(float(np.abs(controls["error"] - original_error).max()), 0.1)

    def test_low_visibility_suppresses_feedback(self):
        controls = {name: value.copy() for name, value in self.controls.items()}
        revised = revise(
            controls,
            np.zeros_like(controls["body"]),
            self.target,
            self.raw,
            self.prior,
            self.flow,
        )
        visible = controls["confidence"][..., 0] > 0.40
        hidden = controls["confidence"][..., 0] < 0.12
        self.assertGreater(int(visible.sum()), 0)
        self.assertGreater(int(hidden.sum()), 0)
        visible_energy = np.linalg.norm(revised, axis=-1)[visible].mean()
        hidden_energy = np.linalg.norm(revised, axis=-1)[hidden].mean()
        self.assertGreater(float(visible_energy), float(hidden_energy))


if __name__ == "__main__":
    unittest.main()
