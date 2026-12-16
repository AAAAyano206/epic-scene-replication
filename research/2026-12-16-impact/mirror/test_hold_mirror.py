#!/usr/bin/env python3
"""Focused integrity checks for the divide mirror repair."""
from __future__ import annotations

import json
import unittest

import cv2
import numpy as np

import hold_mirror


class MirrorRepairTest(unittest.TestCase):
    def test_keyframe_interpolation_is_exact_and_continuous(self) -> None:
        for frame, expected in hold_mirror.POLYGONS.items():
            np.testing.assert_allclose(hold_mirror.polygon(frame), expected)
        for frame in range(92, 157):
            movement = np.abs(hold_mirror.polygon(frame + 1) - hold_mirror.polygon(frame))
            self.assertLess(float(movement.max()), 8.0)

    def test_output_and_change_bounds(self) -> None:
        report = json.loads(hold_mirror.REPORT.read_text())
        self.assertEqual(len(report["frames"]), 158)
        self.assertTrue(all(item["changed_pixels"] == 0 for item in report["frames"][:92]))
        for item in report["frames"][92:]:
            self.assertGreater(item["changed_pixels"], 0)
            x0, y0, x1, y1 = item["bbox"]
            self.assertGreaterEqual(x0, 974)
            self.assertGreaterEqual(y0, 236)
            self.assertLessEqual(x1, 1144)
            self.assertLessEqual(y1, 515)

        capture = cv2.VideoCapture(str(hold_mirror.OUTPUT))
        count = 0
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            self.assertEqual(frame.shape, (768, 1344, 3))
            count += 1
        capture.release()
        self.assertEqual(count, 158)


if __name__ == "__main__":
    unittest.main()
