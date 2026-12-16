from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import unittest

import numpy as np


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import PANELS, SIDE_THICKNESS_M, extruded_cell, voronoi_cells
from validate import validate


def polygon_area(polygon: np.ndarray) -> float:
    return 0.5 * abs(float(np.dot(polygon[:, 0], np.roll(polygon[:, 1], -1)) - np.dot(polygon[:, 1], np.roll(polygon[:, 0], -1))))


class StructureTest(unittest.TestCase):
    def test_voronoi_cells_cover_the_aperture_and_have_thickness(self) -> None:
        _, cells = voronoi_cells(2217, columns=10, rows=8)
        self.assertEqual(len(cells), 80)
        self.assertAlmostEqual(sum(polygon_area(cell) for cell in cells), 1.0, places=7)
        for cell in cells:
            vertices, faces = extruded_cell(PANELS[2], cell)
            count = len(cell)
            self.assertEqual(len(vertices), 2 * count)
            self.assertTrue(np.all(faces >= 0))
            self.assertTrue(np.all(faces < len(vertices)))
            thickness = np.linalg.norm(vertices[:count] - vertices[count:], axis=1)
            self.assertTrue(np.allclose(thickness, SIDE_THICKNESS_M, atol=2.0e-5))

    def test_baseline_dense_and_renderer_contract(self) -> None:
        report = validate(HERE / "glass-120hz.npz", HERE / "manifest.json")
        self.assertTrue(report["passed"])
        spec = importlib.util.spec_from_file_location("breakwater_glass", HERE / "glass.py")
        assert spec is not None and spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        with module.Glass(HERE.parent) as glass:
            mesh = glass.mesh(1293)
        self.assertEqual(mesh.dtype, np.float32)
        self.assertEqual(mesh.shape[1], 10)
        self.assertEqual(len(mesh) % 3, 0)
        self.assertTrue(np.all(np.isfinite(mesh)))
        self.assertEqual(set(np.unique(mesh[:, 9]).tolist()), {31.0, 32.0, 33.0})
        self.assertNotIn(2.0, mesh[:, 9])


if __name__ == "__main__":
    unittest.main()
