#!/usr/bin/env python3
"""Focused unit tests for the shot-89 debris repair."""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent


def load_builder():
    specification = importlib.util.spec_from_file_location("roll_remove_debris", HERE / "remove-debris.py")
    if specification is None or specification.loader is None:
        raise RuntimeError("cannot load repair module")
    module = importlib.util.module_from_spec(specification)
    sys.modules[specification.name] = module
    specification.loader.exec_module(module)
    return module


class DebrisRepairTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cv2.setNumThreads(1)
        cls.builder = load_builder()
        capture = cv2.VideoCapture(str(cls.builder.SOURCE), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
        cls.frames = []
        while True:
            ok, frame = capture.read()
            if not ok:
                break
            cls.frames.append(frame)
        capture.release()

    def test_source_contract(self) -> None:
        self.assertEqual(len(self.frames), 226)
        self.builder.verify_input()

    def test_interpolation_hits_measured_keyframes(self) -> None:
        for expected in self.builder.KEYFRAMES:
            self.assertEqual(self.builder.interpolate(expected.frame), expected)

    def test_mask_stays_away_from_vehicle_and_wall(self) -> None:
        for index in range(self.builder.FIRST_CHANGED_FRAME, self.builder.FRAME_COUNT):
            mask = self.builder.fragment_mask(self.frames[index], index)
            rows, columns = np.nonzero(mask)
            self.assertGreater(len(columns), 0)
            self.assertGreaterEqual(int(columns.min()), 430)
            self.assertLessEqual(int(columns.max()), 565)
            self.assertGreaterEqual(int(rows.min()), 550)
            self.assertLessEqual(int(rows.max()), 670)

    def test_repair_changes_only_masked_pixels_in_memory(self) -> None:
        output, records = self.builder.repair(self.frames)
        self.assertEqual(len(records), 226)
        for index, (source, repaired) in enumerate(zip(self.frames, output)):
            changed = np.any(source != repaired, axis=2)
            if index < self.builder.FIRST_CHANGED_FRAME:
                self.assertFalse(np.any(changed))
                continue
            mask = self.builder.fragment_mask(source, index)
            support = cv2.dilate(mask, np.ones((21, 21), np.uint8)) > 0
            self.assertFalse(np.any(changed & ~support))


if __name__ == "__main__":
    unittest.main(verbosity=2)
