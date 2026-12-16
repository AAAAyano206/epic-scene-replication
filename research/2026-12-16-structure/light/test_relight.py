import unittest

import cv2
import numpy as np

import relight


class RelightTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.capture = cv2.VideoCapture(str(relight.SOURCE))

    @classmethod
    def tearDownClass(cls):
        cls.capture.release()

    def frame(self, index):
        self.capture.set(cv2.CAP_PROP_POS_FRAMES, index)
        ok, frame = self.capture.read()
        self.assertTrue(ok)
        return frame

    def test_headlight_tracks_are_plausible(self):
        previous = None
        for index in range(relight.ACTIVE_FIRST, relight.ACTIVE_LAST + 1):
            lamps = relight.detect_headlights(self.frame(index))
            self.assertGreater(lamps[1][0] - lamps[0][0], 220)
            if previous is not None:
                self.assertLess(abs(lamps[1][0] - previous[1][0]), 45)
            previous = lamps

    def test_reflection_stays_below_vehicle(self):
        frame = self.frame(80)
        lamps = relight.detect_headlights(frame)
        field = relight.reflection_field(frame, lamps, relight.detect_reference_headlights(frame))
        self.assertEqual(float(field[:600].max()), 0.0)
        self.assertGreater(float(field[650:].sum()), 80.0)

    def test_stripe_matte_excludes_road(self):
        frame = self.frame(80)
        matte = relight.stripe_matte(frame, relight.detect_headlights(frame))
        self.assertEqual(float(matte[600:].max()), 0.0)
        self.assertGreater(int(np.count_nonzero(matte > 0.12)), 100)


if __name__ == "__main__":
    unittest.main()
