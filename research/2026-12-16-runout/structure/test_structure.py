from __future__ import annotations

import json
from pathlib import Path
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build import build_structure, interval_labels
from validate import validate


class StructureTest(unittest.TestCase):
    def test_event_schema_uses_samples_and_filters_other_vehicles(self) -> None:
        with tempfile.TemporaryDirectory() as folder_name:
            path = Path(folder_name) / "events.json"
            path.write_text(
                json.dumps(
                    {
                        "events": [
                            {"type": "ground_roof", "sample": 14, "vehicle": "black"},
                            {"type": "split", "sample": 17, "vehicle": "yellow"},
                        ]
                    }
                )
            )
            labels = interval_labels(path, 24)
            self.assertEqual(labels[14], ["ground_roof"])
            self.assertEqual(labels[17], [])

    def test_synthetic_impacts_are_persistent_and_traceable(self) -> None:
        frames = 300
        fps = 120
        pos = np.zeros((frames, 3, 3), dtype=np.float32)
        pos[:, :, 1] = np.arange(frames)[:, None] * 22.0 / fps
        rot = np.repeat(np.eye(3, dtype=np.float32)[None, None], frames * 3, axis=0).reshape(frames, 3, 3, 3)
        linear = np.zeros_like(pos)
        linear[:, :, 1] = 22.0
        angular = np.zeros_like(pos)
        force = np.zeros_like(pos)
        point = np.zeros_like(pos)
        kind = np.full((frames, 3), "none", dtype="U32")

        contacts = (
            (55, (72_000.0, 0.0, 0.0), (0.96, 1.78, 0.73), "yellow_side"),
            (118, (-96_000.0, -8_000.0, 5_000.0), (-0.91, 1.93, 0.44), "barrier_left_front"),
            (174, (-18_000.0, 5_000.0, -142_000.0), (-0.62, 0.15, 0.88), "ground_side"),
            (207, (4_000.0, -2_000.0, -205_000.0), (0.0, -0.05, 1.84), "ground_roof"),
        )
        for frame, vector, local, name in contacts:
            force[frame, 0] = vector
            point[frame, 0] = pos[frame, 0] + local
            kind[frame, 0] = name

        with tempfile.TemporaryDirectory() as folder_name:
            folder = Path(folder_name)
            motion = folder / "motion.npz"
            events = folder / "events.json"
            dense = folder / "damage.npz"
            manifest = folder / "manifest.json"
            np.savez_compressed(
                motion,
                fps=np.array(fps), frames=np.array(frames), vehicle_names=np.asarray(("black", "yellow", "blue")),
                pos=pos, rot=rot, lin_vel=linear, ang_vel=angular,
                contact_force=force, contact_point=point, contact_kind=kind,
            )
            events.write_text(json.dumps({"events": []}) + "\n")
            summary = build_structure(motion, events, dense, manifest, require_task_shape=False)
            report = validate(dense, manifest, require_task_shape=False)
            self.assertTrue(report["passed"])
            self.assertGreater(summary["summary"]["maximum_permanent_set_m"], 0.0)
            self.assertGreaterEqual(summary["summary"]["released_glass_shards"], 1)
            self.assertGreaterEqual(summary["summary"]["released_components"], 1)
            with np.load(dense) as result:
                self.assertTrue(np.all(np.diff(result["cage_damage"], axis=0) >= -1.0e-7))
                self.assertTrue(np.all(np.diff(result["glass_crack"], axis=0) >= -1.0e-7))
                self.assertEqual(result["cage_displacement_local"].shape[0], frames)


if __name__ == "__main__":
    unittest.main()
