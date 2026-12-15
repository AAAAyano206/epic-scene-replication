"""Build an isolated renderer for macOS numerical regression and temporal contract checks."""

import importlib.util
from pathlib import Path
import tempfile
import os
import unittest
import numpy as np
from input import temporal, jitter, CUTS, write_manifest

source = Path(__file__).resolve().parents[1] / "vehicle-splats/test-splat.py"
spec = importlib.util.spec_from_file_location("raster_test", source)
raster = importlib.util.module_from_spec(spec)
spec.loader.exec_module(raster)


class TemporalTest(unittest.TestCase):
    def check_point(self, now, old, j=(0.0, 0.0), reset=False, previous_cx=0.0):
        camera = raster.camera(33, 33)
        prior = camera.copy()
        prior[14] += previous_cx
        xyz = np.array(old, "f").reshape(-1, 3)
        splats = np.stack([raster.splat(xyz=x) for x in now])
        return temporal(splats, xyz, camera, prior, 33, 33, j, reset)

    def test_static_removes_jitter(self):
        a = [(0.0, 0.0, 3.0)]
        for j in ((0.33, -0.4), (-0.48, 0.06)):
            rgb, d, m, _ = self.check_point(a, a, j)
            np.testing.assert_allclose(m, 0, atol=3e-6)
            np.testing.assert_allclose(rgb[16, 16], [0.25, 0.5, 0.75], atol=1e-6)
            self.assertAlmostEqual(d[16, 16], 100 / 99.9 * (1.0 - 0.1 / 3), 6)
            self.assertAlmostEqual(d[0, 0], 1.0, 6)

    def test_foreground_and_camera_history(self):
        _, _, m, _ = self.check_point(
            [(0, 0, 6), (0, 0, 3)],
            [(0, 0, 6), (-0.09, 0.12, 3)],
            jitter(8),
            previous_cx=1.5,
        )
        np.testing.assert_allclose(m[16, 16], [-1.5, 4], atol=1e-4)

    def test_cut_reset(self):
        _, _, m, _ = self.check_point([(0, 0, 3)], [(1, 2, 3)], reset=True)
        np.testing.assert_equal(m, 0)

    def test_manifest_uses_projection_sign_and_resets(self):
        with tempfile.TemporaryDirectory() as folder:
            write_manifest(Path(folder), list(range(360)))
            entries = [
                x.split()
                for x in (Path(folder) / "frames.txt").read_text().splitlines()
            ]
            self.assertEqual([int(r[0]) for r in entries if int(r[3])], CUTS[:-1])
            for i, row in enumerate(entries):
                np.testing.assert_allclose(
                    np.array(row[1:3], float), -np.array(jitter(i)), atol=1e-8
                )
                self.assertLessEqual(max(np.abs(jitter(i))), 0.5)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        raster.BUILD = Path(folder)
        raster.LIBRARY = Path(folder) / "check.dylib"
        os.environ["SPLAT_LIB"] = str(raster.LIBRARY)
        suite = unittest.TestSuite()
        for cls in (raster.SplatTests, TemporalTest):
            suite.addTests(unittest.defaultTestLoader.loadTestsFromTestCase(cls))
        raise SystemExit(
            not unittest.TextTestRunner(verbosity=2).run(suite).wasSuccessful()
        )
