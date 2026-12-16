from __future__ import annotations

import importlib.util
from pathlib import Path
import sys
import unittest

import numpy as np


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import MICRO_SHARDS_PER_CELL, PANELS, SIDE_THICKNESS_M, extruded_cell, voronoi_cells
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
            release = glass._data["side_piece_release_frame"]
            first_release = int(release[release >= 0].min())
            before = glass.mesh(first_release - 1)
            onset = glass.mesh(first_release)
            developed = glass.mesh(first_release + 17)
        self.assertEqual(mesh.dtype, np.float32)
        self.assertEqual(mesh.shape[1], 10)
        self.assertEqual(len(mesh) % 3, 0)
        self.assertTrue(np.all(np.isfinite(mesh)))
        self.assertEqual(set(np.unique(mesh[:, 9]).tolist()), {31.0, 32.0, 33.0, 35.0})
        self.assertNotIn(2.0, mesh[:, 9])
        self.assertLess(len(mesh), 250_000)
        self.assertFalse(np.any(np.isin(before[:, 9], (33.0, 35.0))))
        onset_fine = np.count_nonzero(np.isin(onset[:, 9], (33.0, 35.0)))
        developed_fine = np.count_nonzero(np.isin(developed[:, 9], (33.0, 35.0)))
        self.assertGreater(onset_fine, 0)
        self.assertGreater(developed_fine, onset_fine)

    def test_tempered_fragment_density_and_staggered_breakup(self) -> None:
        with np.load(HERE / "glass-120hz.npz", allow_pickle=False) as dense:
            parent = dense["micro_parent"]
            panel = dense["side_piece_panel"]
            release = dense["side_piece_release_frame"]
            delay = dense["micro_breakup_delay"]
            self.assertEqual(len(parent), 320 * MICRO_SHARDS_PER_CELL)
            for panel_index in range(2, 6):
                pane = PANELS[panel_index]
                corners = np.asarray(pane.corners)
                area = 0.5 * np.linalg.norm(np.cross(corners[1] - corners[0], corners[2] - corners[0]))
                area += 0.5 * np.linalg.norm(np.cross(corners[3] - corners[1], corners[2] - corners[1]))
                carriers = np.flatnonzero(panel == panel_index)
                density_per_5cm_square = len(carriers) * MICRO_SHARDS_PER_CELL * 0.0025 / area
                self.assertGreaterEqual(density_per_5cm_square, 40.0)
                self.assertLessEqual(density_per_5cm_square, 400.0)
                members = np.isin(parent, carriers) & (release[parent] >= 0)
                effective = release[parent[members]] + delay[members]
                self.assertGreater(len(np.unique(effective)), 10)


if __name__ == "__main__":
    unittest.main()
