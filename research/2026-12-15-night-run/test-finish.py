#!/usr/bin/env python3
"""Focused unit and small integration tests for the night-run finish."""

from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent


def load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


finish = load_module("night_finish", HERE / "finish.py")
check = load_module("night_check", HERE / "check-delivery.py")


class FinishTest(unittest.TestCase):
    def test_plan_has_exact_native_samples(self):
        plan = finish.delivery_plan()
        self.assertEqual((len(plan["film"]["indices"]), plan["film"]["fps"]), (1440, 24))
        self.assertEqual((len(plan["turn"]["indices"]), plan["turn"]["fps"]), (384, 48))
        self.assertEqual((len(plan["quarter"]["indices"]), plan["quarter"]["fps"]), (768, 24))
        self.assertEqual(plan["turn"]["indices"][0], 48 * 96)
        self.assertEqual(plan["quarter"]["indices"][-1], 56 * 96 - 1)
        self.assertEqual(len(set(plan["quarter"]["indices"])), 768)

    def test_finish_is_deterministic_and_preserves_shape(self):
        source = np.full((72, 128, 3), 90, np.uint8)
        source[25:31, 40:88] = 255
        first = finish.post_process(source, 123)
        second = finish.post_process(source, 123)
        other = finish.post_process(source, 124)
        self.assertTrue(np.array_equal(first, second))
        self.assertFalse(np.array_equal(first, other))
        self.assertEqual(first.shape, source.shape)
        self.assertEqual(first.dtype, np.uint8)

    def test_small_encode_and_full_decode(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            frames = root / "frames"
            frames.mkdir()
            for index in range(12):
                image = np.zeros((72, 128, 3), np.uint8)
                image[:, :, 0] = 35 + index * 5
                cv2.circle(image, (12 + index * 8, 36), 8, (230, 180, 80), -1)
                cv2.imwrite(str(frames / f"{index:05d}.ppm"), image)
            audio = root / "audio.wav"
            subprocess.run(
                ["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", "1", str(audio)],
                check=True,
            )
            output = root / "test.mp4"
            receipt = finish.encode_video(frames, list(range(12)), output, 12, audio)
            inspected = check.inspect_video(output, {"fps": 12, "frames": 12, "seconds": 1})
            self.assertEqual(receipt["source_stride"], 1)
            self.assertTrue(inspected["passed"], inspected)
            self.assertTrue(check.check_audio(check.ffprobe(output, "ffprobe"))["passed"])


if __name__ == "__main__":
    unittest.main()
