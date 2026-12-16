#!/usr/bin/env python3
from __future__ import annotations

from pathlib import Path
import sys
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from solve import body_polygon, build_case, rotation, sat_overlap, solve


class ContactPhysicsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.result = solve()

    def test_exact_frame_clock(self) -> None:
        self.assertEqual(len(self.result.samples), 158)
        self.assertAlmostEqual(self.result.samples[-1].time_s, 157 / 24, places=12)

    def test_contact_is_solved_and_separates(self) -> None:
        begin = [event for event in self.result.events if event["type"] == "contact_begin"]
        end = [event for event in self.result.events if event["type"] == "contact_end"]
        self.assertGreaterEqual(len(begin), 1)
        self.assertEqual(len(begin), len(end))
        self.assertGreaterEqual(begin[0]["time_s"] * 24, 20)
        self.assertLessEqual(begin[0]["time_s"] * 24, 29)
        self.assertGreater(end[-1]["time_s"], begin[0]["time_s"])
        self.assertGreater(max(value.normal_force_n for value in self.result.samples), 4_000)
        self.assertGreater(self.result.samples[-1].plastic_crush_m, 0.001)

    def test_contact_point_round_trip(self) -> None:
        for sample in self.result.samples:
            if not sample.contact_active:
                continue
            black_world = sample.black.position_m + rotation(sample.black.yaw_rad) @ sample.black_contact_local_m
            yellow_world = sample.yellow.position_m + rotation(sample.yellow.yaw_rad) @ sample.yellow_contact_local_m
            np.testing.assert_allclose(black_world, sample.contact_world_m, atol=1.0e-10)
            np.testing.assert_allclose(yellow_world, sample.contact_world_m, atol=1.0e-10)

    def test_anchor_matches_requested_quadrants(self) -> None:
        black, yellow, *_ = build_case()
        self.assertGreater(black.contact_anchor_local_m[0], 0.0)
        self.assertGreater(black.contact_anchor_local_m[1], 0.0)
        self.assertLess(yellow.contact_anchor_local_m[0], 0.0)
        self.assertLess(yellow.contact_anchor_local_m[1], 0.0)
        first = next(sample for sample in self.result.samples if sample.contact_active)
        self.assertGreater(first.black_contact_local_m[0], 0.90)
        self.assertGreater(first.black_contact_local_m[1], 1.80)
        self.assertLess(first.yellow_contact_local_m[0], -0.85)
        self.assertLess(first.yellow_contact_local_m[1], -1.10)

    def test_yellow_escapes_forward_without_crossing_lanes(self) -> None:
        last = self.result.samples[-1]
        final_lead = last.yellow.position_m[1] - last.black.position_m[1]
        lateral_separations = [sample.yellow.position_m[0] - sample.black.position_m[0] for sample in self.result.samples]
        yellow_x = [sample.yellow.position_m[0] for sample in self.result.samples]
        self.assertGreater(final_lead, 3.0)
        self.assertTrue(all(value > 1.5 for value in lateral_separations))
        self.assertGreaterEqual(min(yellow_x), 0.0)
        self.assertLess(max(yellow_x), 2.0)
        self.assertGreaterEqual(lateral_separations[-1], 3.0)
        self.assertLessEqual(lateral_separations[-1], 5.0)
        self.assertGreater(last.yellow.velocity_mps[1], last.black.velocity_mps[1])

    def test_convex_bodies_never_pass_through(self) -> None:
        black, yellow, *_ = build_case()
        overlaps = []
        for sample in self.result.samples:
            overlap = sat_overlap(body_polygon(black, sample.black), body_polygon(yellow, sample.yellow))
            if overlap is not None:
                overlaps.append(overlap[0])
        self.assertTrue(overlaps)
        self.assertLess(max(overlaps), 0.03)
        last_contact = max(index for index, sample in enumerate(self.result.samples) if sample.contact_active)
        for sample in self.result.samples[last_contact + 1:]:
            self.assertIsNone(sat_overlap(body_polygon(black, sample.black), body_polygon(yellow, sample.yellow)))

    def test_half_step_event_and_impulse_convergence(self) -> None:
        fine = solve(dt=1.0 / 4800.0)
        coarse_begin = next(event["time_s"] for event in self.result.events if event["type"] == "contact_begin")
        fine_begin = next(event["time_s"] for event in fine.events if event["type"] == "contact_begin")
        self.assertLess(abs(coarse_begin - fine_begin), 0.003)
        coarse_impulse = self.result.samples[-1].normal_impulse_ns
        fine_impulse = fine.samples[-1].normal_impulse_ns
        self.assertLess(abs(coarse_impulse - fine_impulse) / fine_impulse, 0.03)


if __name__ == "__main__":
    unittest.main(verbosity=2)
