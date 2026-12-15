"""Tests for the portable shell solver. Run with .runtime/gl/bin/python."""

import unittest

import numpy as np

from shell import _event_end, _key_frames, simulate


def track(crush=0.31, frames=121):
    time = np.linspace(-0.5, 2.0, frames)
    rows = np.zeros((frames, 17), dtype="f8")
    rows[:, 3] = 1
    phase = np.clip((time - 0.20) / 0.13, 0, 1)
    rows[:, 10] = crush * phase
    return time, rows


def event(impulse=42_000, x=-0.63):
    return {
        "at": 0.20,
        "peak_t": 0.26,
        "impulse": impulse,
        "pair": ["other", "silver"],
        "peak_parts": ["other.aft", "silver.bow"],
        "peak_p": [x, 2.2, 0.62],
    }


class ShellTests(unittest.TestCase):
    def test_no_impact_stays_undamaged(self):
        times, rows = track(0)
        response = simulate("silver", rows, times, [], actor="silver")
        self.assertLess(np.abs(response.ends["front"].displacement).max(), 0.008)
        self.assertEqual(int(response.ends["front"].failed.sum()), 0)

    def test_impact_yields_and_settles(self):
        times, rows = track()
        response = simulate("silver", rows, times, [event()], actor="silver")
        front = response.ends["front"]
        self.assertGreater(front.compression.max(), 0.30)
        self.assertGreater(front.plastic_rest.sum(), 0.015)
        self.assertGreater(np.abs(front.displacement[-1]).max(), 0.12)
        speed = np.abs(front.displacement[-1] - front.displacement[-2]) / (
            times[-1] - times[-2]
        )
        self.assertLess(float(speed.max()), 0.035)

    def test_removed_event_reduces_asymmetry(self):
        times, rows = track()
        biased = simulate("silver", rows, times, [event()], actor="silver")
        plain = simulate("silver", rows, times, [], actor="silver")
        a = biased.ends["front"].displacement[-1, :, 0, 1]
        b = plain.ends["front"].displacement[-1, :, 0, 1]
        self.assertGreater(np.ptp(a), np.ptp(b) + 0.005)

    def test_replay_is_deterministic(self):
        times, rows = track()
        one = simulate("black", rows, times, [event()], actor="black")
        two = simulate("black", rows, times, [event()], actor="black")
        np.testing.assert_array_equal(
            one.ends["front"].displacement, two.ends["front"].displacement
        )

    def test_unrelated_events_do_not_damage_actor(self):
        times, rows = track(0)
        foreign = event()
        foreign["peak_parts"] = ["other.aft", "bus.bow"]
        response = simulate("silver", rows, times, [foreign], actor="silver")
        self.assertLess(response.ends["front"].compression.max(), 1e-9)
        self.assertEqual(int(response.ends["front"].failed.sum()), 0)

    def test_event_part_variants_select_structural_end(self):
        self.assertEqual(_event_end({"parts": ["silver.bow.outer"]}, "silver"), "front")
        self.assertEqual(_event_end({"parts": ["silver.aft.outer"]}, "silver"), "rear")
        self.assertEqual(_event_end({"parts": ["silver.deck"]}, "silver"), "rear")

    def test_strong_impulse_is_visible_but_low_impulse_is_suppressed(self):
        times, rows = track(0)
        strong = event(34_580, 0)
        strong["peak_parts"] = ["other.aft", "a0.bow.outer"]
        low = dict(strong, impulse=1_500)
        hit = simulate("silver", rows, times, [strong], actor="a0")
        tap = simulate("silver", rows, times, [low], actor="a0")
        self.assertGreater(hit.ends["front"].compression.max(), 0.11)
        self.assertGreater(np.abs(hit.ends["front"].displacement[..., 1]).max(), 0.03)
        self.assertLess(tap.ends["front"].compression.max(), 1e-9)
        self.assertEqual(int(tap.ends["front"].failed.sum()), 0)

    def test_key_frames_bracket_independent_end_impacts(self):
        times = np.linspace(0, 1, 101)
        rows = np.zeros((101, 17), dtype="f8")
        rows[:, 3] = 1
        rows[30:, 11] = 0.16
        rows[60:, 10] = 0.23
        events = [
            {"at": 0.30, "impulse": 20_000, "parts": ["other.bow", "silver.deck"]},
            {"at": 0.60, "impulse": 20_000, "parts": ["silver.bow.outer", "other.aft"]},
        ]
        response = simulate("silver", rows, times, events, actor="silver")
        chosen, by_end = _key_frames(response, events, "silver")
        self.assertTrue({29, 30}.issubset(by_end["rear"]))
        self.assertTrue({59, 60}.issubset(by_end["front"]))
        self.assertTrue({29, 30, 59, 60}.issubset(chosen))

    def test_input_contract(self):
        times, rows = track()
        with self.assertRaises(ValueError):
            simulate("bus", rows, times, [])
        with self.assertRaises(ValueError):
            simulate("silver", rows[:-1], times, [])
        with self.assertRaises(ValueError):
            simulate("silver", rows, times[::-1], [])
        with self.assertRaises(ValueError):
            simulate("silver", rows, times, [], solver_hz=0)


if __name__ == "__main__":
    unittest.main()
