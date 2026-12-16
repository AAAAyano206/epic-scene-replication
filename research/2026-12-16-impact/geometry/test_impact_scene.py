#!/usr/bin/env python3
"""Temporal, contact and persistent-damage tests for impact_scene."""

from pathlib import Path
import sys
import unittest

import numpy as np


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import impact_scene as impact  # noqa: E402


class ImpactSceneTests(unittest.TestCase):
    def test_temporal_contract_for_all_frames(self):
        count = None
        for frame in range(impact.FRAMES):
            label, camera, width, height, splats, old, previous_camera, reset = impact.scene(frame)
            self.assertEqual(label, "impact/three-quarter-follow")
            self.assertEqual((width, height), (impact.WIDTH, impact.HEIGHT))
            self.assertEqual(camera.shape, (18,))
            self.assertEqual(previous_camera.shape, (18,))
            self.assertEqual(splats.shape[1], 14)
            self.assertEqual(old.shape, (len(splats), 3))
            self.assertEqual(reset, frame == 0)
            self.assertTrue(np.isfinite(splats).all())
            self.assertTrue(np.isfinite(old).all())
            count = len(splats) if count is None else count
            self.assertEqual(len(splats), count)
            if frame:
                np.testing.assert_allclose(previous_camera, impact._camera(frame - 1), atol=1e-6)

    def test_previous_rows_are_the_actual_previous_frame(self):
        frame = impact.GLASS_BREAK_FRAME
        current = impact._groups(frame)
        previous = impact._groups(frame - 1)
        old = impact.scene(frame)[5]
        offset = len(current["static"])
        for name in ("body", "stripe", "wheels", "glass", "debris"):
            stop = offset + len(current[name])
            np.testing.assert_allclose(old[offset:stop], previous[name][:, :3], atol=1e-6)
            offset = stop

    def test_contact_roll_and_roof_order(self):
        before = impact._state(impact.CONTACT_FRAME - 1)
        contact = impact._state(impact.CONTACT_FRAME)
        side = impact._state(58)
        roof = impact._state(impact.ROOF_CONTACT_FRAME)
        self.assertAlmostEqual(before["roll"], 0.0, places=6)
        self.assertAlmostEqual(contact["roll"], 0.0, places=6)
        self.assertGreater(side["roll"], np.deg2rad(55))
        self.assertLess(side["roll"], np.deg2rad(130))
        self.assertAlmostEqual(roof["roll"], np.pi, places=6)
        self.assertLess(contact["x"], before["x"])
        self.assertLess(impact._state(143)["x"], roof["x"])

    def test_ground_never_intersects_body_or_fragments(self):
        for frame in range(impact.FRAMES):
            groups = impact._groups(frame)
            for name in ("body", "stripe", "wheels", "glass", "debris"):
                self.assertLessEqual(float(groups[name][:, 1].max()), impact.GROUND_Y + 1e-5, (frame, name))
        for frame in (impact.CONTACT_FRAME, impact.ROOF_CONTACT_FRAME, 100, 143):
            self.assertAlmostEqual(float(impact._groups(frame)["body"][:, 1].max()), impact.GROUND_Y, places=5)

    def test_damage_is_persistent_and_monotonic(self):
        values = [impact._state(frame) for frame in range(impact.FRAMES)]
        for key in ("front_crush", "side_crush", "roof_crush"):
            series = np.array([item[key] for item in values])
            self.assertTrue(np.all(np.diff(series) >= -1e-7), key)
            self.assertAlmostEqual(series[-1], 1.0, places=6)
        intact = impact._body_local()[:, :3]
        damaged = impact._damage(impact._body_local(), values[-1])[:, :3]
        self.assertGreater(float(np.linalg.norm(damaged - intact, axis=1).max()), 0.15)

    def test_stripe_and_glass_identity_survive_the_event(self):
        for frame in (0, 47, impact.GLASS_BREAK_FRAME, impact.ROOF_CONTACT_FRAME, 143):
            groups = impact._groups(frame)
            self.assertEqual(len(groups["stripe"]), len(impact._stripe_local()))
            self.assertEqual(len(groups["glass"]), len(impact._glass_attachment()[0]))
        attached = impact._groups(impact.GLASS_BREAK_FRAME - 1)["glass"][:, :3]
        broken = impact._groups(impact.GLASS_BREAK_FRAME + 10)["glass"][:, :3]
        self.assertGreater(float(np.median(np.linalg.norm(broken - attached, axis=1))), 0.5)
        self.assertGreater(float(impact._groups(impact.GLASS_BREAK_FRAME)["glass"][:, 3].min()), 0.5)

    def test_motion_is_continuous_without_hidden_cut(self):
        states = [impact._state(frame) for frame in range(impact.FRAMES)]
        dx = np.diff([state["x"] for state in states])
        dz = np.diff([state["z"] for state in states])
        dr = np.diff([state["roll"] for state in states])
        self.assertTrue(np.all(dx < 0))
        self.assertLess(float(np.abs(np.diff(dx)).max()), 0.01)
        self.assertLess(float(np.abs(dz).max()), 0.04)
        self.assertLess(float(np.abs(dr).max()), 0.11)

    def test_raster_near_plane_and_covariance_are_bounded(self):
        self.assertAlmostEqual(float(impact._camera(0)[16]), 1.5, places=6)
        for frame in range(impact.FRAMES):
            groups = impact._groups(frame)
            self.assertLessEqual(float(groups["body"][:, 4:7].max()), 0.30 + 1e-6)
            self.assertLessEqual(float(groups["static"][:, 4:7].max()), 0.32 + 1e-6)

    def test_invalid_frames_are_rejected(self):
        for value in (-1, impact.FRAMES, True, 1.5):
            with self.assertRaises((TypeError, ValueError)):
                impact.scene(value)


if __name__ == "__main__":
    unittest.main()
