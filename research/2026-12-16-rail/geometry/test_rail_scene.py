#!/usr/bin/env python3
"""Contract and event-timing checks for the railway 3DGS scene."""

from pathlib import Path
import sys
import unittest

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import rail_scene as rail  # noqa: E402


class RailSceneTests(unittest.TestCase):
    def test_temporal_contract_all_frames(self):
        count = None
        for frame in range(rail.FRAMES):
            label, camera, width, height, splats, old, previous_camera, reset = rail.scene(frame)
            self.assertEqual(label, "railway/high-oblique")
            self.assertEqual((width, height), (1344, 756))
            self.assertEqual(camera.shape, (18,))
            self.assertEqual(previous_camera.shape, (18,))
            self.assertEqual(splats.shape[1], 14)
            self.assertEqual(old.shape, (len(splats), 3))
            self.assertTrue(np.isfinite(splats).all())
            self.assertTrue(np.isfinite(old).all())
            self.assertEqual(reset, frame == 0)
            count = len(splats) if count is None else count
            self.assertEqual(len(splats), count)

    def test_dynamic_rows_match_previous_frame(self):
        current = rail._groups(70)
        previous = rail._groups(69)
        _, _, _, _, _, old, *_ = rail.scene(70)
        offset = len(current["static"])
        for name in ("blue-standin", "train", "black-standin"):
            stop = offset + len(current[name])
            np.testing.assert_allclose(old[offset:stop], previous[name][:, :3], atol=1e-6)
            offset = stop

    def test_near_miss_and_stop_timing(self):
        # Blue stand-in length is 4.81 m.  By frame 61 its rear clears the
        # left rail and the 3.45 m-wide locomotive envelope.
        blue_60 = rail._positions(60)[0][0]
        blue_61 = rail._positions(61)[0][0]
        self.assertGreater(blue_60 + 4.81 / 2, -1.72)
        self.assertLess(blue_61 + 4.81 / 2, -1.72)
        # The locomotive's front reaches the same road plane eight frames later.
        train_68 = rail._positions(68)[1] - 4.15
        train_69 = rail._positions(69)[1] - 4.15
        self.assertGreater(train_68, 9.15)
        self.assertLessEqual(train_69, 9.15)
        self.assertEqual(69 - 61, 8)
        # SUV does not cross the near rail and settles at the same stop pose.
        self.assertGreater(rail._positions(75)[2][0] - 5.11 / 2, 1.18)
        self.assertEqual(rail._positions(75)[2][0], rail._positions(143)[2][0])

    def test_invalid_frame_rejected(self):
        for value in (-1, rail.FRAMES, True, 1.5):
            with self.assertRaises((TypeError, ValueError)):
                rail.scene(value)


if __name__ == "__main__":
    unittest.main()
