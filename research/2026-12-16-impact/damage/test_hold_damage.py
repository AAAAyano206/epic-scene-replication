import json
import unittest
from pathlib import Path

import cv2
import numpy as np

import hold_damage as subject
import hold_grind
import hold_grind_corrected


HERE = Path(__file__).resolve().parent


class DamageHoldTest(unittest.TestCase):
    def test_manual_anchor_interpolation_is_exact_and_continuous(self):
        for frame, expected in subject.PANEL_KEYFRAMES.items():
            np.testing.assert_allclose(subject.interpolate_quad(frame), expected, atol=0.01)
        movement = [
            np.linalg.norm(subject.interpolate_quad(frame) - subject.interpolate_quad(frame - 1), axis=1).max()
            for frame in range(1, 158)
        ]
        self.assertLess(max(movement), 6.0)

    def test_source_mask_is_damage_only(self):
        cap = cv2.VideoCapture(str(HERE.parent / "outputs/quay.mp4"), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
        ok, frame = cap.read()
        cap.release()
        self.assertTrue(ok)
        _, alpha = subject.opening_damage(frame)
        self.assertGreater(np.count_nonzero(alpha > 0.05), 9000)
        self.assertLess(np.count_nonzero(alpha > 0.05), 24000)
        # Door seam and waist trim are intentionally not duplicated.
        self.assertLess(float(alpha[445, 815]), 0.08)
        self.assertLess(float(alpha[474, 820]), 0.08)

    def test_render_report_and_output(self):
        report = json.loads((HERE / "tracking.json").read_text())
        self.assertEqual(len(report["frames"]), 158)
        self.assertEqual(report["source"]["fps"], 24)
        self.assertTrue((HERE / "quay-held.mp4").is_file())
        after = [row for row in report["frames"] if row["frame"] >= 54]
        self.assertTrue(all(row["active_pixels"] > 5000 for row in after))
        self.assertGreater(min(row["tracked_points"] for row in report["frames"]), 7)

    def test_grind_projection_is_foreshortened_and_occlusion_timed(self):
        movement = [
            np.linalg.norm(hold_grind.quad(frame) - hold_grind.quad(frame - 1), axis=1).max()
            for frame in range(99, 158)
        ]
        self.assertLess(max(movement), 4.0)
        report = json.loads((HERE / "grind-tracking.json").read_text())
        self.assertEqual(len(report["frames"]), 158)
        self.assertTrue(all(row["visible_damage_pixels"] == 0 for row in report["frames"][:98]))
        self.assertGreater(report["frames"][120]["visible_damage_pixels"], 700)
        self.assertLess(report["frames"][120]["visible_damage_pixels"], 1800)

    def test_corrected_grind_never_reaches_headlamp_or_bonnet(self):
        report = json.loads((HERE / "grind-corrected-tracking.json").read_text())
        visible = [row for row in report["frames"] if row["bbox"]]
        self.assertTrue(visible)
        self.assertTrue(all(row["bbox"][2] <= 802 for row in visible))
        self.assertTrue(all(row["bbox"][3] <= 395 for row in visible))
        self.assertTrue(all(row["visible_damage_pixels"] < 600 for row in visible))
        self.assertTrue((HERE / "grind-held.mp4").is_file())
        self.assertTrue((HERE / "grind-corrected.mp4").is_file())


if __name__ == "__main__":
    unittest.main()
