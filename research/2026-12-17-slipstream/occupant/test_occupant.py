from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scene"))
from occupant import blend, matrix_bytes, shader_source, weights  # noqa: E402
from controls import register  # noqa: E402


class OccupantSkinTest(unittest.TestCase):
    def test_weights_are_normalized_and_overlap(self) -> None:
        cabin = np.load(ROOT / "cabin" / "cabin.npz", allow_pickle=False)
        rows = register(cabin["driver"].copy())
        skin = weights(rows)
        self.assertEqual(skin.shape, (len(rows), 5))
        self.assertLess(float(np.max(np.abs(skin.sum(axis=1) - 1.0))), 2.0e-6)
        self.assertGreater(int(np.count_nonzero((skin > 1.0e-4).sum(axis=1) > 1)), 300_000)

    def test_render_contract(self) -> None:
        cabin = np.load(ROOT / "cabin" / "cabin.npz", allow_pickle=False)
        rows, skin, transforms = blend(ROOT, register(cabin["driver"].copy()))
        self.assertEqual(rows.shape, (323_664, 10))
        self.assertEqual(skin.shape, (323_664, 5))
        self.assertEqual(transforms.shape, (2150, 5, 4, 4))
        self.assertEqual(len(matrix_bytes(transforms[1298])), 320)
        source = shader_source((ROOT / "scene" / "port.vert").read_text())
        self.assertIn("uniform mat4 human[5],oldHuman[5];", source)
        self.assertIn("if(mode==6)", source)
        self.assertNotIn("if(mode==5)", source)


if __name__ == "__main__":
    unittest.main()
