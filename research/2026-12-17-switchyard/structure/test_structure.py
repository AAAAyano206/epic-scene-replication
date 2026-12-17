from __future__ import annotations

import unittest

import numpy as np

from cache import PANE_NAMES, _rotation, _solve_vehicle


class StructureTest(unittest.TestCase):
    def test_rotation_is_rz_rx_ry(self) -> None:
        row = np.zeros((1, 11))
        row[0, 3:6] = (0.41, -0.27, 1.13)
        matrix = _rotation(row)[0]
        self.assertLess(np.max(np.abs(matrix.T @ matrix - np.eye(3))), 1.0e-12)
        self.assertAlmostEqual(np.linalg.det(matrix), 1.0, places=12)
        yaw,pitch,roll=row[0,3:6]
        rz=np.array(((np.cos(yaw),-np.sin(yaw),0),(np.sin(yaw),np.cos(yaw),0),(0,0,1)))
        rx=np.array(((1,0,0),(0,np.cos(pitch),-np.sin(pitch)),(0,np.sin(pitch),np.cos(pitch))))
        ry=np.array(((np.cos(roll),0,np.sin(roll)),(0,1,0),(-np.sin(roll),0,np.cos(roll))))
        self.assertTrue(np.allclose(matrix,rz@rx@ry))
        self.assertTrue(np.allclose(_rotation(np.zeros((1, 11)))[0], np.eye(3)))

    def test_roof_contact_crushes_and_fractures_glass(self) -> None:
        frames = 300
        rows = np.zeros((frames, 11))
        rows[:, 2] = 0.023
        u = np.clip((np.arange(frames) - 30) / 70, 0.0, 1.0)
        u = u * u * (3.0 - 2.0 * u)
        rows[:, 4] = np.pi * u
        rows[:, 2] += (1.50 - 0.023) * u
        fracture = np.full((1, len(PANE_NAMES)), -1, dtype=np.int32)
        impulse = np.zeros_like(fracture, dtype=np.float32)
        point = np.zeros(fracture.shape + (3,), dtype=np.float32)
        displacement, _, yielded, broken = _solve_vehicle(
            rows, 0, {}, 120, fracture, impulse, point
        )
        roof = displacement[-1, 42:63].astype(np.float32)
        self.assertLess(float(roof[:, 2].min()), -0.20)
        self.assertGreater(np.count_nonzero(yielded > 0.01), 10)
        self.assertGreaterEqual(np.count_nonzero(broken >= 0), 1)
        self.assertGreaterEqual(np.count_nonzero(fracture[0] >= 0), 4)


if __name__ == "__main__":
    unittest.main()
