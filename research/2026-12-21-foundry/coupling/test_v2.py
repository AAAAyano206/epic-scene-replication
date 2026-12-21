#!/usr/bin/env python3
from __future__ import annotations

import json
import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
PYTHON = ROOT / ".runtime/gl/bin/python"
BUILD = Path(__file__).with_name("build_v2.py")
STATE = ROOT / "research/2026-12-18-grit/solve/physics/state.npz"
STRAIN = ROOT / "research/2026-12-18-forge/solve/strain.npz"


class ClosedLoopTest(unittest.TestCase):
    def test_contact_feedback_and_continuity(self):
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder) / "a"
            duplicate = Path(folder) / "b"
            for target in (out, duplicate):
                subprocess.run([PYTHON, BUILD, "--state", STATE, "--strain", STRAIN,
                                "--output", target], check=True, stdout=subprocess.DEVNULL)
            for name in ("state.npz", "strain.npz", "history.npz"):
                hashes = [hashlib.sha256((target / name).read_bytes()).digest()
                          for target in (out, duplicate)]
                self.assertEqual(hashes[0], hashes[1])
            old = np.load(STATE)["state"].astype(float)
            new = np.load(out / "state.npz")["state"].astype(float)
            history = np.load(out / "history.npz")
            self.assertTrue(np.array_equal(old[:, :11], new[:, :11]))
            self.assertTrue(np.array_equal(old[:, 11:13, :2], new[:, 11:13, :2]))
            self.assertTrue(np.array_equal(old[:6784, 11], new[:6784, 11]))
            self.assertTrue(np.array_equal(old[:7064, 12], new[:7064, 12]))
            for name, body in (("police8", 11), ("police9", 12)):
                plastic = history[f"{name}_plastic_m"]
                reaction = history[f"{name}_reaction_n"]
                correction = history[f"{name}_body_correction"]
                self.assertTrue(np.all(np.diff(plastic, axis=0) >= -1e-7))
                self.assertGreater(plastic[-1].max(), 0.04)
                self.assertGreater(np.count_nonzero(reaction.max(axis=1) > 1000), 8)
                self.assertLess(correction[-1, 0], -0.03)
                self.assertLess(np.abs(np.diff(correction[:, 0])).max() * 120, 3.0)
                self.assertLess(np.abs(np.diff(correction[-12:], axis=0)).max(), 1e-5)
                self.assertGreater(np.abs(new[:, body, 5]).max(), np.pi / 2)
                # A no-feedback ablation leaves the root at the old roof height.
                no_feedback_error = float(plastic[-1].mean())
                feedback_error = abs(float(correction[-1, 0] + plastic[-1].mean()))
                self.assertLess(feedback_error, no_feedback_error * 0.35)
            report = json.loads((out / "report.json").read_text())
            self.assertEqual(report["substep_hz"], 480)


if __name__ == "__main__":
    unittest.main()
