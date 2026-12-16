import json
from pathlib import Path
import unittest

import numpy as np

import compose


class PressTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads((Path(__file__).parent / "calibration.json").read_text())

    def test_decal_is_repeatable(self):
        a = compose.canonical_decal(self.config["seed"])
        b = compose.canonical_decal(self.config["seed"])
        for left, right in zip(a, b):
            np.testing.assert_array_equal(left, right)

    def test_decal_has_broken_paint_pattern(self):
        transfer, dark, light = compose.canonical_decal(self.config["seed"])
        self.assertGreater(np.count_nonzero(transfer), 250)
        self.assertLess(np.count_nonzero(transfer), 4000)
        self.assertGreater(np.count_nonzero(dark), 180)
        self.assertGreater(np.count_nonzero(light), 70)

    def test_quad_interpolation(self):
        quads = self.config["surface_quads"]
        middle = compose.interpolate_quad(120, quads)
        self.assertEqual(middle.shape, (4, 2))
        self.assertTrue(np.isfinite(middle).all())
        self.assertTrue((middle[:, 0] > 400).all())

    def test_pre_reveal_frame_is_unchanged(self):
        frame = np.arange(48, dtype=np.uint8).reshape(4, 4, 3)
        layers = compose.canonical_decal(self.config["seed"])
        result = compose.tracked_layers(
            frame, self.config["reveal_frame"] - 1, self.config, layers
        )
        self.assertIs(result, frame)


if __name__ == "__main__":
    unittest.main()
