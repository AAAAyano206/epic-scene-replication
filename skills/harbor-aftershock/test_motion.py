"""Run with .runtime/gl/bin/python skills/harbor-aftershock/test_motion.py."""

import unittest
import numpy as np
from core import LOG, read
from reaction import RATE, integrate, summarize
from selection import timeline


class Checks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.motion = integrate(True)
        cls.control = integrate(False)

    def test_replay(self):
        for key, record in [
            ("traffic-motion", self.motion),
            ("traffic-counterfactual", self.control),
        ]:
            saved = read(LOG / (key + ".json"))
            self.assertEqual(saved["events"], record["events"])
            for car, rows in record["state"].items():
                np.testing.assert_allclose(
                    saved["state"][car], rows, atol=1e-6, rtol=1e-6
                )

    def test_braking(self):
        summary = summarize(self.motion, self.control)
        self.assertEqual(summary, read(LOG / "traffic-summary.json"))
        self.assertEqual(len(self.motion["events"]), 46)
        self.assertEqual(len(self.control["events"]), 0)
        self.assertEqual(summary["safety_projection_samples"], 0)
        self.assertEqual(summary["collision_count"], 0)
        self.assertGreater(summary["minimum_approach_gap_m"], 0.5)
        self.assertGreater(summary["meaningful_braking"], 0)
        self.assertGreater(summary["evasive_lane_shifts"], 0)
        for name, rows in self.motion["state"].items():
            q = np.asarray(rows)
            self.assertTrue(np.isfinite(q).all())
            self.assertGreaterEqual(q[:, 2].min(), 0)
            self.assertLess(np.max(-np.diff(q[:, 2])) * RATE, 9)
            self.assertLess(np.abs(q[:, 3]).max(), 0.42)
            d = -1 if name.startswith("Queue.") else 1
            np.testing.assert_allclose(
                d * np.diff(q[:, 1]) * RATE, 0.5 * (q[1:, 2] + q[:-1, 2]), atol=0.00015
            )
            if d < 0:
                self.assertTrue(np.all(q[:, 3] == 0))

    def test_edit(self):
        plan = timeline()
        self.assertEqual(set(plan), set(range(384)))
        for i, name in [
            (0, "aftershock"),
            (137, "plate-fix"),
            (154, "aftershock"),
            (188, "sill-fix"),
            (242, "corner"),
            (350, "corner"),
            (351, "aftershock"),
        ]:
            self.assertEqual(plan[i]["take"], name)

    def test_geometry_receipts(self):
        c = read(LOG / "contacts.json")
        self.assertEqual(c["sampled_pairs"], 48)
        self.assertFalse(c["overlap_flags"])
        self.assertGreater(min(c["margin_px"].values()), 0)
        self.assertEqual(len(c["framing"]), 56)
        self.assertFalse(read(LOG / "traffic.json")["flagged"])
        self.assertFalse(read(LOG / "traffic-bake.json")["audit"]["overlap_count"])


if __name__ == "__main__":
    unittest.main()
