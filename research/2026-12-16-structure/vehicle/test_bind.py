#!/usr/bin/env python3
import tempfile
import unittest
from pathlib import Path

import numpy as np

import bind


HERE = Path(__file__).resolve().parent


class StructureBindingTest(unittest.TestCase):
    def test_binding_uses_solved_displacements(self):
        surface = np.load(HERE / "outputs/canonical-mesh.npz")
        lo = surface["vertices"].min(axis=0)
        hi = surface["vertices"].max(axis=0)
        x = np.linspace(lo[0], hi[0], 4)
        y = np.linspace(lo[1], hi[1], 7)
        z = np.linspace(lo[2], hi[2], 4)
        rest = np.stack(np.meshgrid(x, y, z), -1).reshape(-1, 3).astype(np.float32)
        solved = np.repeat(rest[None, ...], 3, axis=0)
        solved[1, :, 0] += 0.04
        solved[2, :, 2] -= 0.08
        with tempfile.TemporaryDirectory(dir=HERE) as folder:
            folder = Path(folder)
            source = folder / "solve.npz"
            out = folder / "surface.npz"
            weights = folder / "weights.npz"
            np.savez_compressed(source, structure_nodes_rest=rest, structure_nodes_xyz=solved)
            record = bind.bind(HERE / "outputs/canonical-mesh.npz", source, out, weights)
            result = np.load(out)["vertices"]
            self.assertEqual(result.shape, (3, len(surface["vertices"]), 3))
            np.testing.assert_allclose(result[1, :, 0] - result[0, :, 0], 0.04, atol=1e-5)
            np.testing.assert_allclose(result[2, :, 2] - result[0, :, 2], -0.08, atol=1e-5)
            self.assertEqual(record["frames"], 3)
            self.assertEqual(record["supports_per_vertex"], 8)

    def test_rigid_body_matrix_preserves_surface_shape(self):
        surface = np.load(HERE / "outputs/canonical-mesh.npz")
        rest = np.array(
            [[x, y, z] for x in (-0.9, 0.9) for y in (-2.2, 2.2) for z in (-0.5, 0.9)],
            np.float32,
        )
        matrix = np.repeat(np.eye(4, dtype=np.float32)[None], 2, axis=0)
        matrix[1] = np.array(((0, -1, 0, 1.5), (1, 0, 0, -2.0), (0, 0, 1, 0.4), (0, 0, 0, 1)), np.float32)
        rest_h = np.c_[rest, np.ones(len(rest), np.float32)]
        solved = np.einsum("fij,vj->fvi", matrix[:, :3], rest_h)
        with tempfile.TemporaryDirectory(dir=HERE) as folder:
            folder = Path(folder)
            source = folder / "solve.npz"
            out = folder / "surface.npz"
            weights = folder / "weights.npz"
            np.savez_compressed(source, structure_nodes_rest=rest, structure_nodes_xyz=solved, structure_body_matrix=matrix)
            record = bind.bind(HERE / "outputs/canonical-mesh.npz", source, out, weights)
            result = np.load(out)["vertices"]
            vertices_h = np.c_[surface["vertices"], np.ones(len(surface["vertices"]), np.float32)]
            expected = np.einsum("fij,vj->fvi", matrix[:, :3], vertices_h)
            np.testing.assert_allclose(result, expected, atol=2e-5)
            self.assertEqual(record["binding_mode"], "rigid-body-matrix-plus-solved-structural-residual")
            self.assertLess(record["maximum_structural_residual_m"], 1e-5)


if __name__ == "__main__":
    unittest.main()
