"""Focused local tests for the Harbor City H3 request gate."""

from __future__ import annotations

import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


MODULE_PATH = Path(__file__).with_name("h3_run.py")


class H3RunTests(unittest.TestCase):
    def setUp(self) -> None:
        specification = importlib.util.spec_from_file_location("harbor_h3_run", MODULE_PATH)
        assert specification and specification.loader
        self.module = importlib.util.module_from_spec(specification)
        specification.loader.exec_module(self.module)
        self.temporary = tempfile.TemporaryDirectory()
        root = Path(self.temporary.name)
        self.module.EXPERIMENT = root / "experiment"
        self.module.LOGS = self.module.EXPERIMENT / "logs"
        self.module.OUTPUTS = self.module.EXPERIMENT / "outputs"
        self.module.PROMPTS = self.module.EXPERIMENT / "prompts"
        self.module.PROMPTS.mkdir(parents=True)
        source_prompts = MODULE_PATH.parents[2] / "research/2026-12-14-harbor-motion/prompts"
        for mode in self.module.MODES:
            (self.module.PROMPTS / f"h3-{mode}.txt").write_text(
                (source_prompts / f"h3-{mode}.txt").read_text()
            )

    def tearDown(self) -> None:
        self.temporary.cleanup()

    def make_source(self) -> Path:
        source = Path(self.temporary.name) / "original.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                "color=c=0x263746:s=960x540:r=24:d=6",
                "-frames:v",
                "144",
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                str(source),
            ],
            check=True,
            timeout=120,
        )
        return source

    def make_collected_output(self, mode: str, frames: int) -> Path:
        self.module.OUTPUTS.mkdir(parents=True, exist_ok=True)
        _, receipt, output = self.module.submission_paths(mode)
        seconds = frames / 24
        subprocess.run(
            [
                "ffmpeg",
                "-v",
                "error",
                "-f",
                "lavfi",
                "-i",
                f"color=c=0x263746:s=1344x768:r=24:d={seconds}",
                "-f",
                "lavfi",
                "-i",
                f"sine=frequency=440:sample_rate=32000:duration={seconds}",
                "-frames:v",
                str(frames),
                "-c:v",
                "libx264",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "aac",
                "-shortest",
                str(output),
            ],
            check=True,
            timeout=120,
        )
        self.module.json_write(
            receipt,
            {
                "state": "success",
                "sha256": self.module.file_digest(output),
            },
        )
        return output

    def test_prepare_and_local_preflight(self) -> None:
        source = self.make_source()
        self.module.prepare(source, 26121407, True)
        record = self.module.load_and_verify_input()
        self.assertEqual(record["media"]["frames"], 144)
        self.assertEqual((record["media"]["width"], record["media"]["height"]), (960, 540))
        self.assertEqual(
            (
                record["conditioning"]["media"]["width"],
                record["conditioning"]["media"]["height"],
            ),
            (1344, 768),
        )
        result = self.module.local_preflight(False)
        self.assertTrue(result["local_ready"])
        self.assertEqual(result["new_jobs"], 0)
        self.assertEqual(set(result["modes"]), {"anchors", "reference"})

    def test_submit_gate_requires_two_explicit_signals(self) -> None:
        with mock.patch.dict(self.module.os.environ, {}, clear=True):
            with self.assertRaises(PermissionError):
                self.module.require_submit_gate(False)
            with self.assertRaises(PermissionError):
                self.module.require_submit_gate(True)

    def test_case_paths_are_isolated(self) -> None:
        expected = {
            "edit": (
                "research/2026-12-14-harbor-motion/logs/edit-h3",
                "research/2026-12-14-harbor-motion/outputs/edit-h3",
                "research/2026-12-14-harbor-motion/prompts/edit-h3",
            ),
            "market": (
                "research/2026-12-14-harbor-transfer/logs/market-h3",
                "research/2026-12-14-harbor-transfer/outputs/market-h3",
                "research/2026-12-14-harbor-transfer/prompts/market-h3",
            ),
        }
        for case, suffixes in expected.items():
            environment = os.environ.copy()
            environment["HARBOR_H3_CASE"] = case
            value = json.loads(
                subprocess.check_output(
                    [
                        sys.executable,
                        "-c",
                        (
                            "import importlib.util,json,pathlib;"
                            f"p=pathlib.Path({str(MODULE_PATH)!r});"
                            "s=importlib.util.spec_from_file_location('route_test',p);"
                            "m=importlib.util.module_from_spec(s);s.loader.exec_module(m);"
                            "print(json.dumps([str(m.LOGS),str(m.OUTPUTS),str(m.PROMPTS)]))"
                        ),
                    ],
                    env=environment,
                    text=True,
                )
            )
            for path, suffix in zip(value, suffixes):
                self.assertTrue(path.endswith(suffix), (path, suffix))

    def test_normalize_endpoint_and_native_clocks(self) -> None:
        self.make_collected_output("anchors", 158)
        anchors_record = self.module.normalize("anchors")
        anchors_delivery = self.module.validate_delivery(
            self.module.normalized_output("anchors")
        )
        self.assertEqual(anchors_delivery["video"]["frames"], 144)
        self.assertEqual(anchors_delivery["duration"], 6.0)
        self.assertIn("including both endpoints", anchors_record["method"])
        reference = self.make_collected_output("reference", 144)
        reference_record = self.module.normalize("reference")
        self.assertEqual(
            self.module.file_digest(reference),
            self.module.file_digest(self.module.normalized_output("reference")),
        )
        self.assertIn("without transcoding", reference_record["method"])


if __name__ == "__main__":
    unittest.main()
