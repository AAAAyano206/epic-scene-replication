import unittest

import numpy as np

from camera.insert import CUTS, camera as insert_camera
from camera.path import camera, impact_window


def synthetic_state() -> np.ndarray:
    points = np.array([
        [0.0, -10.0], [0.0, 270.0], [8.0, 292.0], [30.0, 300.0],
        [315.0, 300.0], [337.0, 308.0], [340.0, 330.0],
        [340.0, 615.0], [348.0, 637.0], [370.0, 640.0], [700.0, 640.0],
    ])
    lengths = np.linalg.norm(np.diff(points, axis=0), axis=1)
    cumulative = np.r_[0.0, np.cumsum(lengths)]
    state = np.zeros((7681, 13, 11), dtype=float)
    for frame, distance in enumerate(np.linspace(0.0, cumulative[-1], len(state))):
        segment = min(int(np.searchsorted(cumulative, distance, side="right") - 1), len(lengths) - 1)
        u = (distance - cumulative[segment]) / lengths[segment]
        position = points[segment] * (1.0 - u) + points[segment + 1] * u
        direction = (points[segment + 1] - points[segment]) / lengths[segment]
        yaw = np.arctan2(-direction[0], direction[1])
        for body in range(13):
            side = -2.7 if body == 0 else (2.7 if body == 1 else 0.0)
            # Keep the synthetic centre path continuous across polyline segment
            # boundaries.  Relative spacing is lateral because this test
            # targets camera continuity rather than vehicle dynamics.
            trail = 0.0
            right = np.array([direction[1], -direction[0]])
            state[frame, body, :2] = position + right * side - direction * trail
            state[frame, body, 3] = yaw
    return state


class CameraTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.state = synthetic_state()
        cls.events = [
            {"t": 9.0, "end": 9.1, "a": "vault", "b": "police0", "impulse": 9000},
            {"t": 9.4, "end": 9.5, "a": "vault", "b": "police1", "impulse": 9000},
            {"t": 50.2, "end": 50.4, "a": "vault", "b": "police8", "impulse": 36000},
            {"t": 51.1, "end": 51.4, "a": "vault", "b": "police9", "impulse": 42000},
        ]

    def test_master_is_finite_and_continuous(self):
        eyes = []
        for frame in range(1536):
            values = camera(self.state, frame / 24.0, self.events)
            self.assertTrue(np.isfinite(np.hstack(values)).all())
            eyes.append(values[0])
        speed = np.linalg.norm(np.diff(eyes, axis=0), axis=1) * 24.0
        self.assertLess(float(speed.max()), 55.0)

    def test_impact_window_prefers_final_police_pair(self):
        self.assertEqual(impact_window(self.state, self.events), (48.85, 53.8))
        for t in np.arange(48.85, 53.8, 1.0 / 120.0):
            self.assertTrue(np.isfinite(np.hstack(camera(self.state, t, self.events, "impact"))).all())

    def test_every_b_unit_frame_is_defined(self):
        for _, first, last in CUTS:
            for frame in range(first, last):
                self.assertTrue(np.isfinite(np.hstack(insert_camera(self.state, frame / 24.0))).all())


if __name__ == "__main__":
    unittest.main()
