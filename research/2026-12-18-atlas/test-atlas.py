"""Offline-only checks for run recovery, request continuity and input isolation."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import atlas


class AtlasCheck(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.request = self.folder / "request.json"
        self.request.write_text("{}")
        state = patch.object(atlas, "RUN", self.folder)
        state.start()
        self.addCleanup(state.stop)

    def test_uncertain_submission(self):
        with patch.object(atlas, "cli", side_effect=[{}, TimeoutError(), {}]) as calls:
            with self.assertRaises(TimeoutError):
                atlas.run("chisel", self.request, 3.5)
            with self.assertRaisesRegex(RuntimeError, "reconcile"):
                atlas.run("chisel", self.request, 3.5)
            self.assertEqual(
                len([q for q in calls.call_args_list if q.args[0] == "tasks"]), 1
            )

    def test_wait_only_on_recovery(self):
        with patch.object(
            atlas,
            "cli",
            side_effect=[
                {},
                {"id": "test"},
                TimeoutError(),
                {},
                {"done": True, "response": {"frames": []}},
                {},
            ],
        ) as calls:
            with self.assertRaises(TimeoutError):
                atlas.run("splat", self.request, 7)
            atlas.run("splat", self.request, None)
            self.assertEqual(
                len([q for q in calls.call_args_list if q.args[0] == "tasks"]), 1
            )
            self.assertTrue((self.folder / "splat.result.json").exists())

    def test_limit(self):
        (self.folder / "chisel.receipt.json").write_text(
            json.dumps({"usd_ceiling": 46})
        )
        with patch.object(atlas, "cli", return_value={}) as calls:
            for usd in (5, 0, None, -2, float("nan")):
                with self.assertRaises(ValueError):
                    atlas.run("splat", self.request, usd)
            self.assertTrue(
                all(q.args == ("auth", "status") for q in calls.call_args_list)
            )

    def test_local_data_only(self):
        first, cameras = atlas.prepare()
        self.assertEqual(len(cameras), 96)
        self.assertEqual(len(first["targetFrames"]), 24)
        self.assertTrue(
            all(set(t) == {"depth", "camera"} for t in first["targetFrames"])
        )
        self.assertNotIn("imageAsset", json.dumps(first))
        self.assertNotIn("https://", json.dumps(first))
        self.assertEqual(first["targetFrames"][0]["camera"], cameras[0])
        self.assertEqual(first["targetFrames"][-1]["camera"], cameras[-1])

    def test_no_short_batch(self):
        with self.assertRaises(ValueError):
            atlas.followup("path", [], [])


if __name__ == "__main__":
    unittest.main()
