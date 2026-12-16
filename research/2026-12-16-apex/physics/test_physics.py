#!/usr/bin/env python3
from __future__ import annotations

import json
from pathlib import Path
import subprocess
import sys
import unittest

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-contact/physics/shot-087-contact.json"
OUTPUT = HERE / "shot-087-96hz.json"
NPZ = HERE / "deformation-96hz.npz"


class Native96HzTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not OUTPUT.exists() or not NPZ.exists():
            subprocess.run([sys.executable, HERE / "run.py"], check=True)
        cls.source = json.loads(SOURCE.read_text(encoding="utf-8"))
        cls.output = json.loads(OUTPUT.read_text(encoding="utf-8"))

    def test_exact_native_clock(self) -> None:
        timing = self.output["timing"]
        self.assertEqual(timing["fps"], 96)
        self.assertEqual(timing["frame_count"], 632)
        self.assertAlmostEqual(timing["media_duration_s"], 632 / 96, places=9)
        self.assertAlmostEqual(timing["last_sample_time_s"], 631 / 96, places=9)

    def test_every_fourth_frame_matches_source(self) -> None:
        for index, source_frame in enumerate(self.source["frames"]):
            output_frame = self.output["frames"][index * 4]
            self.assertEqual(output_frame["source_frame_24hz"], index)
            for vehicle in ("black_square_suv", "yellow_low_sports_car"):
                np.testing.assert_allclose(
                    list(output_frame["vehicles"][vehicle]["position_m"].values()),
                    list(source_frame["vehicles"][vehicle]["position_m"].values()),
                    atol=2.0e-9,
                    rtol=0.0,
                )
                self.assertAlmostEqual(output_frame["vehicles"][vehicle]["yaw_rad"], source_frame["vehicles"][vehicle]["yaw_rad"], places=9)

    def test_contact_clock_and_lane_order(self) -> None:
        frames = self.output["frames"]
        first = next(frame for frame in frames if frame["contact"]["active"])
        self.assertEqual(first["frame"] // 4, self.source["summary"]["active_sample_frames"][0])
        for frame in frames:
            black = frame["vehicles"]["black_square_suv"]["position_m"]["x"]
            yellow = frame["vehicles"]["yellow_low_sports_car"]["position_m"]["x"]
            self.assertGreater(yellow, black)

    def test_damage_is_permanent_and_parts_are_traceable(self) -> None:
        with np.load(NPZ) as dense:
            for prefix in ("black", "yellow"):
                plastic = dense[prefix + "_plastic"]
                self.assertGreater(float(plastic[-1].max()), 0.0)
                self.assertTrue(np.all(np.diff(plastic, axis=0) >= -1.0e-9))
                mounts = dense[prefix + "_mount_intact"]
                self.assertTrue(np.all(np.diff(mounts.astype(np.int8), axis=0) <= 0))
                self.assertEqual(int(mounts[-1].sum()), 0)
                trim = dense[prefix + "_trim"]
                self.assertGreater(float(np.linalg.norm(trim[-1].mean(axis=0) - trim[0].mean(axis=0))), 0.02)

    def test_dense_arrays_are_finite(self) -> None:
        with np.load(NPZ) as dense:
            for name in dense.files:
                self.assertTrue(np.all(np.isfinite(dense[name])), name)

    def test_world_debris_hits_ground_without_flying_away(self) -> None:
        with np.load(NPZ) as dense:
            for prefix in ("black", "yellow"):
                trim = dense[prefix + "_trim"]
                self.assertGreaterEqual(float(trim[:, :, 2].min()), -1.0e-6)
                self.assertLess(float(trim[:, :, 2].max()), 2.0)
                centres = trim.mean(axis=1)
                mounts = dense[prefix + "_mount_intact"]
                detached = int(np.flatnonzero(mounts.sum(axis=1) == 0)[0])
                travel = np.linalg.norm(centres[detached:] - centres[detached], axis=1)
                self.assertLess(float(travel.max()), 20.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
