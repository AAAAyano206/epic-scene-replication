from pathlib import Path
import tempfile
import unittest

import diagnose
import compare


ROOT = Path(__file__).resolve().parents[3]
LIGHT = ROOT / "research/2026-12-22-negative/outputs/final.mp4"
G3 = ROOT / "research/2026-12-22-rsi/g3/outputs/g30s.mp4"
FAULTS = ROOT / ".runtime/rsi-g0-injected"


class DiagnoseTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not LIGHT.is_file() or not G3.is_file():
            raise unittest.SkipTest("project video fixtures are absent")

    def run_one(self, video):
        with tempfile.TemporaryDirectory() as temp:
            return diagnose.diagnose(video, Path(temp) / "result.json", LIGHT)

    def test_g3_reports_coverage_loss_as_failure(self):
        result = self.run_one(G3)
        self.assertEqual(result["schema"], "foundry-diagnosis-v1")
        self.assertEqual(result["disposition"], "fail")
        rear = next(x for x in result["ranked_problems"] if x["code"] == "rear_identity_continuity")
        self.assertLess(rear["metrics"]["coverage"], 0.5)
        self.assertGreaterEqual(rear["severity"], 45)
        self.assertTrue(rear["metrics"]["worst_frames"])

    def test_light_has_zero_appearance_distance(self):
        result = self.run_one(LIGHT)
        self.assertEqual(result["appearance_distance_to_light"]["normalized_feature_distance_median"], 0.0)
        appearance = next(x for x in result["ranked_problems"] if x["code"] == "light_appearance_distance")
        self.assertEqual(appearance["severity"], 0.0)

    def test_known_integrity_faults(self):
        if not FAULTS.is_dir():
            self.skipTest("temporary injected fixtures are absent")
        duplicate = self.run_one(FAULTS / "fault-duplicate.mp4")
        blur = self.run_one(FAULTS / "fault-blur.mp4")
        self.assertIn(64, duplicate["integrity"]["near_duplicate_frames"])
        self.assertTrue(blur["integrity"]["severe_blur_frames"])

    def test_comparison_never_automatically_passes(self):
        before = self.run_one(LIGHT)
        after = self.run_one(G3)
        result = compare.compare(before, after)
        self.assertFalse(result["automatic_pass"])
        self.assertFalse(result["candidate_for_visual_review"])
        self.assertIn("light_appearance_distance", result["regressed"])


if __name__ == "__main__":
    unittest.main()
