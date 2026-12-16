import copy
import json
from pathlib import Path
import unittest

import numpy as np

import compose


class FragmentTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config = json.loads((Path(__file__).parent / "calibration.json").read_text())

    def test_inventory_is_deterministic(self):
        a = compose.particle_inventory(self.config)
        b = compose.particle_inventory(self.config)
        self.assertEqual(len(a), 24)
        np.testing.assert_array_equal(
            np.vstack([x.position for x in a]), np.vstack([x.position for x in b])
        )
        np.testing.assert_array_equal(
            np.vstack([x.velocity for x in a]), np.vstack([x.velocity for x in b])
        )

    def test_no_fragment_precedes_contact(self):
        particles = compose.particle_inventory(self.config)
        self.assertGreaterEqual(min(p.born for p in particles), self.config["contact_frame"])

    def test_precontact_frame_is_returned_unchanged(self):
        frame = np.arange(48, dtype=np.uint8).reshape(4, 4, 3)
        result = compose.draw_frame(
            frame,
            self.config["contact_frame"] - 1,
            compose.particle_inventory(self.config),
            compose.Camera(self.config["camera"]),
            self.config,
        )
        self.assertIs(result, frame)
        np.testing.assert_array_equal(result, frame)

    def test_ground_collision_never_leaves_particle_below_road(self):
        particles = compose.particle_inventory(self.config)
        for _ in range(240):
            for particle in particles:
                compose.advance(particle, 1 / 120)
                self.assertGreaterEqual(particle.position[2], 0.0)

    def test_camera_round_trip(self):
        camera = compose.Camera(self.config["camera"])
        emitter = self.config["emitter"]
        point = camera.unproject(emitter["screen_x_px"], emitter["screen_y_px"], emitter["depth_m"])
        projected = camera.project(point)
        self.assertIsNotNone(projected)
        np.testing.assert_allclose(projected, (emitter["screen_x_px"], emitter["screen_y_px"]), atol=1e-9)

    def test_polygon_interpolation_is_bounded(self):
        keys = self.config["vehicle_occlusion_polygons"]
        middle = compose.interpolate_polygon(139, keys)
        self.assertEqual(middle.shape[1], 2)
        self.assertTrue(np.isfinite(middle).all())
        self.assertGreaterEqual(float(middle.min()), 0.0)


if __name__ == "__main__":
    unittest.main()
