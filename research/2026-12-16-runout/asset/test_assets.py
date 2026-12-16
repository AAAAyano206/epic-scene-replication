#!/usr/bin/env python3
import json
import unittest
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent


class AssetContractTest(unittest.TestCase):
    def test_all_assets_obey_render_contract(self):
        for name in ("black-suv", "yellow-supercar", "ice-blue-sports"):
            with self.subTest(name=name):
                directory = HERE / "outputs" / name
                manifest = json.loads((directory / "manifest.json").read_text())
                data = np.load(directory / "render-mesh.npz")
                count = len(data["position"])
                self.assertGreater(count, 100_000)
                self.assertEqual(count % 3, 0)
                for key in ("normal", "uv0", "surface_id", "source_material_id", "part_id", "damage_zone_id"):
                    self.assertEqual(len(data[key]), count)
                self.assertEqual(data["position"].dtype, np.float32)
                self.assertEqual(data["normal"].dtype, np.float32)
                self.assertGreater(float(np.linalg.norm(data["normal"], axis=1).min()), 0.99)
                self.assertEqual(data["uv0"].dtype, np.float32)
                self.assertEqual(str(data["coordinate_convention"]), "+X right,+Y front,+Z up; metres; ground z=0")
                self.assertAlmostEqual(float(data["position"][:, 2].min()), 0.0, places=3)
                self.assertLessEqual(int(data["surface_id"].max()), 11)
                self.assertLessEqual(int(data["damage_zone_id"].max()), 16)
                self.assertEqual(set(manifest["target"]["wheel_centers"]), {"fl", "fr", "rl", "rr"})
                self.assertTrue((directory / "pbr-palette.png").read_bytes().startswith(b"\x89PNG"))

    def test_black_suv_has_square_shell_and_stripes(self):
        manifest = json.loads((HERE / "outputs/black-suv/manifest.json").read_text())
        names = {part["name"] for part in manifest["mesh"]["parts"]}
        self.assertTrue({"g_roof_shell", "g_flat_hood", "g_rear_spare_tire"}.issubset(names))
        self.assertTrue(any(name.startswith("g_round_headlight") for name in names))
        self.assertEqual(sum(name.startswith("g_hood_stripe") for name in names), 2)
        self.assertEqual(sum(name.startswith("g_roof_stripe") for name in names), 2)
        self.assertTrue(manifest["shader_overlays"]["twin_white_stripes"]["enabled"])
        required = {"right_front_corner", "left_front_corner", "front_bumper", "left_sill", "roof_left", "windscreen"}
        self.assertTrue(required.issubset(manifest["mesh"]["damage_zones"]))

    def test_required_wheel_parts_are_separable(self):
        for name in ("black-suv", "yellow-supercar", "ice-blue-sports"):
            manifest = json.loads((HERE / "outputs" / name / "manifest.json").read_text())
            labels = {part["wheel"] for part in manifest["mesh"]["parts"] if part["wheel"]}
            self.assertEqual(labels, {"fl", "fr", "rl", "rr"}, name)

    def test_rebuilt_lights_are_visible_to_the_palette_shader(self):
        black = json.loads((HERE / "outputs/black-suv/manifest.json").read_text())
        yellow = json.loads((HERE / "outputs/yellow-supercar/manifest.json").read_text())
        self.assertGreater(black["mesh"]["surfaces"]["light_rear"], 10_000)
        self.assertGreater(yellow["mesh"]["surfaces"]["light_rear"], 2_000)

    def test_license_claims_are_explicit(self):
        expected = {"black-suv": "CC0-1.0", "yellow-supercar": "CC0-1.0", "ice-blue-sports": "CC-BY-4.0"}
        for name, license_name in expected.items():
            manifest = json.loads((HERE / "outputs" / name / "manifest.json").read_text())
            self.assertEqual(manifest["license"], license_name)
            if license_name.startswith("CC-BY"):
                self.assertTrue(manifest["attribution"])


if __name__ == "__main__":
    unittest.main()
