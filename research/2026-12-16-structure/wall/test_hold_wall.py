import unittest

import cv2
import numpy as np

import hold_wall


class HoldWallTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cv2.setNumThreads(1)
        cls.frames = hold_wall.read_frames(hold_wall.SOURCE)
        cls.plate = hold_wall.build_wall_plate(cls.frames)
        cls.edges = hold_wall.safe_edges(cls.frames)

    def test_before_active_range_is_identical(self):
        output, metrics = hold_wall.hold_frame(
            self.frames[95], self.plate, 95, self.edges[95]
        )
        self.assertTrue(np.array_equal(output, self.frames[95]))
        self.assertEqual(metrics["alpha_max"], 0.0)

    def test_car_and_under_car_are_untouched(self):
        for index in (105, 120, 150, 225):
            output, _ = hold_wall.hold_frame(
                self.frames[index], self.plate, index, self.edges[index]
            )
            self.assertTrue(
                np.array_equal(
                    output[:, : self.edges[index]],
                    self.frames[index][:, : self.edges[index]],
                )
            )

    def test_wall_is_held_after_transition(self):
        output, _ = hold_wall.hold_frame(
            self.frames[150], self.plate, 150, self.edges[150]
        )
        hsv = cv2.cvtColor(output[560:740, 1260:1330], cv2.COLOR_BGR2HSV)
        yellow = (hsv[..., 0] > 15) & (hsv[..., 0] < 45) & (hsv[..., 1] > 70)
        self.assertGreater(float(yellow.mean()), 0.82)

    def test_wall_tail_converges_in_perspective(self):
        output, _ = hold_wall.hold_frame(
            self.frames[180], self.plate, 180, self.edges[180]
        )
        difference = np.max(np.abs(output.astype(np.int16) - self.frames[180]), axis=2)
        # The lower wall begins much farther right than its top join. A vertical
        # yellow-curtain edge would fail this check.
        top_columns = np.where(difference[460:480] > 2)[1]
        bottom_columns = np.where(difference[740:760] > 2)[1]
        self.assertGreater(int(bottom_columns.min() - top_columns.min()), 150)
        self.assertGreater(int(np.count_nonzero(difference[450:500, 1000:] > 2)), 1000)


if __name__ == "__main__":
    unittest.main()
