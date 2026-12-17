#!/usr/bin/env python3
"""Focused regression tests for Switchyard sound event mapping."""

from __future__ import annotations

import importlib.util
from pathlib import Path
import unittest

import numpy as np


HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("switchyard_sound", HERE / "build.py")
assert SPEC is not None and SPEC.loader is not None
SOUND = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SOUND)


class SoundMappingTest(unittest.TestCase):
    def test_local_pan_rotates_with_tow_pair(self) -> None:
        state = np.zeros((2, 13, 11), dtype=np.float64)
        state[:, 0, :2] = (-3.0, 10.0)
        state[:, 1, :2] = (3.0, 10.0)
        self.assertGreater(SOUND.local_pan(state, 0, (9.0, 10.0, 0.0)), 0.7)
        self.assertLess(SOUND.local_pan(state, 0, (-9.0, 10.0, 0.0)), -0.7)

        # After a right-angle turn, the tow pair's lateral axis also rotates.
        state[1, 0, :2] = (10.0, 13.0)
        state[1, 1, :2] = (10.0, 7.0)
        self.assertGreater(SOUND.local_pan(state, 1, (10.0, 1.0, 0.0)), 0.5)
        self.assertLess(SOUND.local_pan(state, 1, (10.0, 19.0, 0.0)), -0.5)

    def test_simultaneous_different_cars_are_not_deduplicated(self) -> None:
        state = np.zeros((7_681, 13, 11), dtype=np.float64)
        raw = [
            {"t": 49.000, "a": "vault", "b": "police7", "impulse": 40_000,
             "point": [500.0, 640.0, 0.5]},
            {"t": 49.060, "a": "vault", "b": "police8", "impulse": 36_000,
             "point": [504.0, 640.0, 0.5]},
            {"t": 49.080, "a": "vault", "b": "police7", "impulse": 1_000,
             "point": [501.0, 640.0, 0.5]},
        ]
        events = SOUND.collision_receipt(raw, state)
        self.assertEqual(len(events), 2)
        self.assertEqual({event["b"] for event in events}, {10, 11})
        self.assertEqual(events[0]["impulse"], 40_000)


if __name__ == "__main__":
    unittest.main()
