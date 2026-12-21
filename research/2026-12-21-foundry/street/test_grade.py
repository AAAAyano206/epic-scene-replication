from __future__ import annotations

import unittest

import numpy as np

from grade import compose


class GradeTest(unittest.TestCase):
    def test_foreground_depth_wins(self) -> None:
        image = np.full((588, 1344, 3), 90, np.uint8)
        distance = np.full((588, 1344), 70.0, np.float32)
        distance[210:380, 520:820] = 12.0
        projection = np.full((588, 1344, 4), 220, np.uint8)
        depth = np.full((588, 1344), 40.0, np.float32)
        # Put the synthetic camera at the field's accepted world location so
        # this test isolates depth order rather than the carriageway gate.
        matrix = np.eye(4, dtype=np.float32)
        matrix[:3, 3] = [380.0, 680.0, 9.0]
        result, stats = compose(6120, image, distance, matrix, 760.0, projection, depth)
        self.assertEqual(stats["near_leaks"], 0)
        self.assertTrue(np.array_equal(result[220:370, 530:810], image[220:370, 530:810]))
        self.assertGreater(stats["raw"], 0)

    def test_bad_shapes_are_rejected(self) -> None:
        with self.assertRaises(ValueError):
            compose(6120, np.zeros((4, 4, 3), np.uint8), np.zeros((4, 4)),
                    np.eye(4), 760.0, np.zeros((4, 4, 4), np.uint8), np.zeros((4, 4)))


if __name__ == "__main__":
    unittest.main()
