#!/usr/bin/env python3
import hashlib
import json
import unittest
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


class V14AssetTest(unittest.TestCase):
    def load(self, name):
        directory = HERE / "outputs" / name
        return directory, json.loads((directory / "manifest.json").read_text()), np.load(directory / "render-mesh.npz")

    def test_v13_contract_and_geometry_are_valid(self):
        for name in ("black-suv", "yellow-supercar"):
            with self.subTest(name=name):
                directory, manifest, data = self.load(name)
                count = len(data["position"])
                self.assertTrue(manifest["v13_contract_compatible"])
                self.assertEqual(count % 3, 0)
                self.assertGreater(count, 100_000)
                for key in ("normal", "uv0", "surface_id", "source_material_id", "part_id", "damage_zone_id"):
                    self.assertEqual(len(data[key]), count)
                self.assertEqual(str(data["coordinate_convention"]), "+X right,+Y front,+Z up; metres; ground z=0")
                self.assertGreater(float(np.linalg.norm(data["normal"], axis=1).min()), 0.99)
                self.assertAlmostEqual(float(data["position"][:, 2].min()), 0.0, places=3)
                self.assertEqual(manifest["semantic_tables"]["surface"][2], "glass")
                for filename, record in manifest["outputs"].items():
                    path = directory / filename
                    self.assertTrue(path.is_file())
                    self.assertEqual(digest(path), record["sha256"])

    def test_rotating_parts_stay_near_their_hub(self):
        for name in ["black-suv", "yellow-supercar"]:
            _, manifest, data = self.load(name)
            for part in manifest["mesh"]["parts"]:
                if not part["wheel"]:
                    continue
                centre = np.array(manifest["target"]["wheel_centers"][part["wheel"]])
                first = part["vertex_start"]
                delta = data["position"][first:first + part["vertex_count"]] - centre
                self.assertLess(float(np.linalg.norm(delta, axis=1).max()), 0.47, part["name"])

    def test_black_rebuild_has_single_shell_and_film_details(self):
        _, manifest, data = self.load("black-suv")
        names = {part["name"] for part in manifest["mesh"]["parts"]}
        self.assertNotIn("roof_rails", names)
        self.assertNotIn("spoiler", names)
        self.assertFalse(any(name.startswith("g_") for name in names))
        required = {
            "body_roof_single_shell", "body_front_door_l", "body_rear_door_r",
            "glass_windshield", "metal_wiper_left", "underbody_skid_plate",
            "tire_rear_spare_tread", "wheel_fl_tread", "wheel_fr_ten_spokes",
            "metal_exhaust_tip_-1", "light_rear_cluster_l",
            "glass_tail_side_l", "body_d_pillar_r", "body_rear_roof_lip",
            "body_front_fascia_header", "body_windshield_edge_l",
        }
        self.assertTrue(required.issubset(names), required - names)
        bounds = np.asarray(manifest["mesh"]["bounds"])
        self.assertGreaterEqual(bounds[0, 0], -1.031)
        self.assertLessEqual(bounds[1, 0], 1.031)
        self.assertGreaterEqual(bounds[0, 1], -2.201)
        self.assertLessEqual(bounds[1, 1], 2.341)
        self.assertLessEqual(bounds[1, 2], 1.921)
        self.assertTrue({2, 3, 4, 5, 6, 7, 8}.issubset(set(data["surface_id"].tolist())))
        labels = {part["wheel"] for part in manifest["mesh"]["parts"] if part["wheel"]}
        self.assertEqual(labels, {"fl", "fr", "rl", "rr"})
        spare_id = next(part["id"] for part in manifest["mesh"]["parts"] if part["name"] == "tire_rear_spare")
        spare = data["position"][data["part_id"] == spare_id]
        self.assertAlmostEqual(float(np.ptp(spare[:, 0])), 0.70, places=4)
        self.assertAlmostEqual(float(np.ptp(spare[:, 2])), 0.70, places=4)
        for name in ("light_rear_cluster_l", "light_rear_cluster_r"):
            lamp_id = next(part["id"] for part in manifest["mesh"]["parts"] if part["name"] == name)
            lamp = data["position"][data["part_id"] == lamp_id]
            self.assertLessEqual(float(np.ptp(lamp[:, 0])), 0.15)

    def test_glass_contract_is_explicit_and_stable(self):
        directory, manifest, data = self.load("black-suv")
        contract = json.loads((directory / manifest["glass_contract"]).read_text())
        expected = {"windshield", "rear_window", "side_front_left", "side_front_right", "side_rear_left", "side_rear_right"}
        fixed_windshield = {
            "bottom_left": [-0.78, 0.74, 1.18], "bottom_right": [0.78, 0.74, 1.18],
            "top_left": [-0.72, 0.51, 1.78], "top_right": [0.72, 0.51, 1.78],
        }
        fixed_rear_window = {
            "bottom_left": [-0.70, -2.155, 1.24], "bottom_right": [0.70, -2.155, 1.24],
            "top_left": [-0.66, -2.145, 1.73], "top_right": [0.66, -2.145, 1.73],
        }
        self.assertEqual(set(contract["surfaces"]), expected)
        self.assertEqual(contract["corner_order"], ["bottom_left", "bottom_right", "top_left", "top_right"])
        self.assertEqual(contract["surfaces"]["windshield"]["corners"], fixed_windshield)
        self.assertEqual(contract["surfaces"]["rear_window"]["corners"], fixed_rear_window)
        for record in contract["surfaces"].values():
            self.assertEqual(set(record["corners"]), set(contract["corner_order"]))
            self.assertEqual(record["surface_id"], 2)
            self.assertTrue(record["source_material_ids"])
            mask = data["part_id"] == record["part_id"]
            self.assertTrue(np.any(mask))
            self.assertEqual(set(data["surface_id"][mask].tolist()), {2})

    def test_yellow_professional_asset_is_pinned_and_textured(self):
        directory, manifest, data = self.load("yellow-supercar")
        self.assertEqual(manifest["license"], "CC-BY-4.0")
        self.assertEqual(manifest["source_sha256"], "7414ca134f854086f91d829f1b96bdf01d16f6d5b06d8ad0382989b862871f68")
        self.assertEqual(manifest["source_mesh_objects"], 47)
        self.assertGreaterEqual(manifest["textures"]["count"], 60)
        self.assertGreaterEqual(manifest["textures"]["bindings"], 60)
        self.assertGreater(manifest["mesh"]["surfaces"]["light_rear"], 2_000)
        self.assertGreater(manifest["mesh"]["surfaces"]["light_front"], 4_000)
        self.assertGreater(manifest["mesh"]["surfaces"]["rim"], 20_000)
        self.assertEqual(set(manifest["recovered_source_wheel_parts"]), {"fl", "fr", "rl", "rr"})
        part_ids = {part["name"]: part["id"] for part in manifest["mesh"]["parts"]}
        for name in ("light_rear_yellow_left", "light_rear_yellow_right", "light_rear_yellow_center"):
            lamp = data["position"][data["part_id"] == part_ids[name]]
            extent = np.ptp(lamp, axis=0)
            self.assertLessEqual(float(extent[1]), 0.009)
            self.assertLessEqual(float(extent[2]), 0.056)
        texture_record = json.loads((directory / "texture-manifest.json").read_text())
        for image in texture_record["images"].values():
            self.assertEqual(digest(directory / image["path"]), image["sha256"])
        self.assertGreater(float(np.count_nonzero(np.linalg.norm(data["uv0"], axis=1) > 1e-8) / len(data["uv0"])), 0.8)


if __name__ == "__main__":
    unittest.main()
