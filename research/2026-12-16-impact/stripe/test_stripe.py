import json
import unittest
from pathlib import Path

import cv2
import numpy as np

import compose


class StripeTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = compose.load_config()

    def test_frame_range_is_exactly_46(self):
        self.assertEqual(self.config["last_frame"] - self.config["first_frame"] + 1, 46)

    def test_interpolation_hits_keyframes_and_midpoint(self):
        keys = self.config["surfaces"]["hood"]
        at_key = compose.interpolated_quad(keys, 120)
        np.testing.assert_allclose(at_key, np.asarray(keys["120"], np.float32))
        midpoint = compose.interpolated_quad(keys, 124)
        expected = (np.asarray(keys["120"], np.float32) + np.asarray(keys["128"], np.float32)) / 2
        np.testing.assert_allclose(midpoint, expected)

    def test_frames_before_reveal_are_unchanged(self):
        sample = np.full((768, 1344, 3), 71, np.uint8)
        result = compose.apply_stripes(sample, self.config["reveal_frame"] - 1, self.config)
        self.assertTrue(np.array_equal(sample, result))

    def test_canonical_mask_has_two_bands(self):
        matte = compose.canonical_stripes(400, 120, self.config["stripe_fractions"])
        middle = (matte[60] > 0.5).astype(np.uint8)
        count, _ = cv2.connectedComponents(middle.reshape(1, -1))
        self.assertEqual(count - 1, 2)


if __name__ == "__main__":
    unittest.main()
