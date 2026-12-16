"""Focused correctness tests for the virtual shutter."""

from __future__ import annotations

import unittest

import cv2
import numpy as np

from shutter import apply


class ShutterTests(unittest.TestCase):
    def setUp(self) -> None:
        cv2.setNumThreads(2)
        self.current = np.zeros((160, 320, 3), np.uint8)
        cv2.rectangle(self.current, (112, 50), (208, 112), (220, 180, 30), -1)
        cv2.line(self.current, (0, 128), (319, 128), (210, 210, 210), 3)
        matrix_left = np.float32(((1, 0, -12), (0, 1, 0)))
        matrix_right = np.float32(((1, 0, 12), (0, 1, 0)))
        self.previous = cv2.warpAffine(self.current, matrix_left, (320, 160))
        self.following = cv2.warpAffine(self.current, matrix_right, (320, 160))

    def test_contract_and_noop(self) -> None:
        output = apply(self.previous, self.current, self.following, "follow", 0)
        self.assertTrue(np.array_equal(output, self.current))
        self.assertEqual(output.dtype, np.uint8)

    def test_all_styles_change_a_moving_frame(self) -> None:
        for style in ("follow", "pass", "wheel", "wide", "impact"):
            with self.subTest(style=style):
                output = apply(self.previous, self.current, self.following, style, 1.0)
                self.assertEqual(output.shape, self.current.shape)
                self.assertGreater(float(cv2.absdiff(output, self.current).mean()), 0.03)

    def test_static_image_stays_nearly_identical(self) -> None:
        output = apply(self.current, self.current, self.current, "pass", 1.5)
        self.assertLess(float(cv2.absdiff(output, self.current).mean()), 0.002)

    def test_bad_input_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            apply(self.previous, self.current, self.following, "unknown", 1)
        with self.assertRaises(ValueError):
            apply(self.previous, self.current, self.following, "wide", 1.6)
        with self.assertRaises(ValueError):
            apply(self.previous[:, :-1], self.current, self.following, "wide", 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
