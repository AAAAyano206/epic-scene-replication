from pathlib import Path
import tempfile
import unittest

import cv2 as cv
import numpy as np

import build


class ConditionTest(unittest.TestCase):
    def test_isolated_variants(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output_root = Path(temporary)
            with np.load(build.PARENT / "inputs/gates.npz", allow_pickle=False) as archive:
                parent = {name: archive[name].copy() for name in archive.files}
            expected = {"rear": "identity", "load": "contact", "damage": "damage"}
            for variant, changed in expected.items():
                build.build_variant(variant, output_root)
                output = output_root / variant
                with np.load(output / "gates.npz", allow_pickle=False) as archive:
                    candidate = {name: archive[name].copy() for name in archive.files}
                self.assertEqual(set(candidate), {"identity", "contact", "damage"})
                for name in candidate:
                    self.assertEqual(candidate[name].shape, (107, 256, 448))
                    self.assertEqual(candidate[name].dtype, np.uint8)
                    self.assertTrue(np.all(candidate[name][96:] == candidate[name][95][None]))
                    if name == changed:
                        self.assertGreater(np.count_nonzero(candidate[name] != parent[name]), 10_000)
                    else:
                        self.assertTrue(np.array_equal(candidate[name], parent[name]))
                capture = cv.VideoCapture(str(output / "clip.mp4"))
                self.assertEqual(int(capture.get(cv.CAP_PROP_FRAME_WIDTH)), 1344)
                self.assertEqual(int(capture.get(cv.CAP_PROP_FRAME_HEIGHT)), 624)
                self.assertEqual(int(capture.get(cv.CAP_PROP_FRAME_COUNT)), 96)
                capture.release()

    def test_combined_is_union(self) -> None:
        with tempfile.TemporaryDirectory() as temporary:
            output_root = Path(temporary)
            for variant in ("rear", "load", "damage", "combined"):
                build.build_variant(variant, output_root)
            controls: dict[str, dict[str, np.ndarray]] = {}
            for variant in ("rear", "load", "damage", "combined"):
                with np.load(output_root / variant / "gates.npz", allow_pickle=False) as archive:
                    controls[variant] = {name: archive[name].copy() for name in archive.files}
            self.assertTrue(np.array_equal(controls["combined"]["identity"], controls["rear"]["identity"]))
            self.assertTrue(np.array_equal(controls["combined"]["contact"], controls["load"]["contact"]))
            self.assertTrue(np.array_equal(controls["combined"]["damage"], controls["damage"]["damage"]))

    def test_load_feedback_is_bounded_and_differs_from_ablation(self) -> None:
        hold = np.genfromtxt(build.PARENT / "physics/hold.csv", delimiter=",", names=True)
        state = np.genfromtxt(build.PARENT / "physics/state.csv", delimiter=",", names=True)
        feedback = build.solve_load_feedback(hold, state, True)
        ablation = build.solve_load_feedback(hold, state, False)
        self.assertGreater(np.max(np.abs(feedback["load"] - ablation["load"])), 0.10)
        self.assertGreaterEqual(float(feedback["effective_gap"].min()), 0.0015 - 1e-7)
        self.assertLessEqual(float(feedback["settlement"].max()), 0.012 + 1e-7)
        self.assertLessEqual(float(feedback["crush_relief"].max()), 0.008 + 1e-7)
        self.assertLessEqual(float(feedback["roll"].max()), 0.060 + 1e-7)
        self.assertLess(float(feedback["residual"].max()), 1e-5)


if __name__ == "__main__":
    unittest.main()
