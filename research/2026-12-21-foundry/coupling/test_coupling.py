#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import subprocess
import tempfile
import unittest
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[3]
BUILD = Path(__file__).with_name("build.py")
PYTHON = ROOT / ".runtime/gl/bin/python"
SOURCE_STATE = ROOT / "research/2026-12-18-grit/solve/physics/state.npz"
SOURCE_STRAIN = ROOT / "research/2026-12-18-forge/solve/strain.npz"


class CouplingTest(unittest.TestCase):
    def test_reproducible_and_preserves_action(self):
        with tempfile.TemporaryDirectory() as folder:
            outputs = [Path(folder) / key for key in ("a", "b")]
            for output in outputs:
                subprocess.run([
                    PYTHON, BUILD, "--state", SOURCE_STATE, "--strain", SOURCE_STRAIN,
                    "--output", output,
                ], check=True, stdout=subprocess.DEVNULL)
            for name in ("state.npz", "strain.npz"):
                digest = [hashlib.sha256((path / name).read_bytes()).digest() for path in outputs]
                self.assertEqual(digest[0], digest[1])
            old = np.load(SOURCE_STATE)["state"]
            new = np.load(outputs[0] / "state.npz")["state"]
            self.assertTrue(np.array_equal(old[:, :11], new[:, :11]))
            self.assertTrue(np.array_equal(old[:, 11:13, :2], new[:, 11:13, :2]))
            self.assertTrue(np.array_equal(old[:6784, 11], new[:6784, 11]))
            self.assertTrue(np.array_equal(old[:7064, 12], new[:7064, 12]))
            self.assertLess(new[-1, 11, 2], old[-1, 11, 2] - 0.03)
            self.assertLess(new[-1, 12, 2], old[-1, 12, 2] - 0.03)
            self.assertGreater(np.abs(new[:, 11, 5]).max(), np.pi / 2)
            self.assertGreater(np.abs(new[:, 12, 5]).max(), np.pi / 2)
            shell = np.load(outputs[0] / "strain.npz")
            self.assertEqual(shell["displacement"].shape, (1561, 2, 225, 3))
            roof = shell["rest"][:, 2] > 1.2
            before = np.load(SOURCE_STRAIN)["displacement"].astype(float)
            after = shell["displacement"].astype(float)
            self.assertLess(np.mean(after[-1, :, roof, 2] - before[-1, :, roof, 2]), -0.04)


if __name__ == "__main__":
    unittest.main()
