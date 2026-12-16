#!/usr/bin/env python3
import json
import unittest
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent


class VehicleAssetTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = np.load(HERE / "outputs/canonical-mesh.npz")
        cls.manifest = json.loads((HERE / "outputs/manifest.json").read_text())

    def test_coordinate_and_size(self):
        xyz = self.data["vertices"]
        extent = np.ptp(xyz, axis=0)
        np.testing.assert_allclose(extent, (1.96, 4.90, 1.72), rtol=0, atol=0.015)
        self.assertAlmostEqual(float(xyz[:, 2].min()), -0.62, places=3)
        self.assertEqual(str(self.data["coordinate_convention"]), "+X right,+Y front,+Z up; metres")

    def test_real_mesh_is_detailed_and_partitioned(self):
        self.assertGreater(len(self.data["vertices"]), 65_000)
        self.assertGreater(len(self.data["triangles"]), 100_000)
        roles = set(self.data["part_role"].tolist())
        self.assertTrue({"body", "glass", "interior", "mirror", "roof", "wheel"}.issubset(roles))
        self.assertGreaterEqual(len(self.data["part_name"]), 19)
        self.assertEqual(sum(name.lower().startswith("wheel_") for name in self.data["part_name"].tolist()), 4)

    def test_damage_and_material_semantics_cover_faces(self):
        self.assertEqual(len(self.data["vertex_zone"]), len(self.data["vertices"]))
        self.assertEqual(len(self.data["triangle_zone"]), len(self.data["triangles"]))
        self.assertEqual(len(self.data["triangle_material"]), len(self.data["triangles"]))
        self.assertTrue({"front_crush", "roof", "side_left", "side_right", "wheel"}.issubset(set(self.data["vertex_zone"].tolist())))
        self.assertTrue({"paint", "glass", "tire", "trim", "lamp_red", "lamp_clear"}.issubset(set(self.data["triangle_material"].tolist())))

    def test_faces_and_part_indices_are_valid(self):
        faces = self.data["triangles"]
        self.assertGreaterEqual(int(faces.min()), 0)
        self.assertLess(int(faces.max()), len(self.data["vertices"]))
        self.assertEqual(len(self.data["vertex_part"]), len(self.data["vertices"]))
        self.assertEqual(len(self.data["triangle_part"]), len(faces))

    def test_asset_license_and_hashes(self):
        self.assertEqual(self.manifest["source_license"], "CC0-1.0")
        self.assertEqual(self.manifest["source_triangles"], 44_605)
        self.assertEqual(self.manifest["source_sha256"], "f18997c19ba8220f0870456eda66c788b48db29b221113ee75fc57dc56771e41")
        for name, record in self.manifest["outputs"].items():
            path = HERE / "outputs" / name
            self.assertTrue(path.is_file())
            self.assertEqual(path.stat().st_size, record["bytes"])


if __name__ == "__main__":
    unittest.main()
