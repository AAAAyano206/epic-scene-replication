#!/usr/bin/env python3
"""Validate the V16 visual occupant track and its render-mesh partition."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "scene"))
from controls import register  # noqa: E402
from occupant import NAMES, blend, weights  # noqa: E402
from seating import sample  # noqa: E402


def apply(points: np.ndarray, matrix: np.ndarray) -> np.ndarray:
    return points @ matrix[:3, :3].T + matrix[:3, 3]


def main() -> None:
    cabin = np.load(ROOT / "cabin" / "cabin.npz", allow_pickle=False)
    rows, skin, transforms = blend(ROOT, register(cabin["driver"].copy()))
    assert transforms.shape == (2150, 5, 4, 4)
    assert skin.shape == (len(rows), 5)
    assert np.all(np.isfinite(transforms)) and np.all(np.isfinite(rows))
    assert np.max(np.abs(np.linalg.det(transforms[:, :, :3, :3]) - 1.0)) < 2.0e-5
    assert np.max(np.abs(skin.sum(axis=1) - 1.0)) < 2.0e-6 and skin.min() >= 0.0
    selected = np.linspace(0, len(rows) - 1, min(6000, len(rows)), dtype=int)
    points = rows[selected, :3]
    blend_weights = skin[selected]
    clouds = []
    for frame in range(2150):
        moved = np.zeros_like(points, dtype=np.float64)
        for region in range(5):
            moved += apply(points, transforms[frame, region]) * blend_weights[:, region, None]
        clouds.append(moved)
    cloud = np.concatenate(clouds)
    assert cloud[:, 0].min() > -0.91 and cloud[:, 0].max() < -0.02
    assert cloud[:, 1].min() > -0.48 and cloud[:, 1].max() < 0.91
    assert cloud[:, 2].min() > 0.30 and cloud[:, 2].max() < 1.66
    # Check the real moving crown against the same deformed liner proxy used
    # in the final coachwork render, including lateral head excursion.
    crown_rows = rows[rows[:, 2] > 1.40]
    crown_rows = crown_rows[np.linspace(0, len(crown_rows) - 1, min(1024, len(crown_rows)), dtype=int)]
    crown_skin = weights(crown_rows)
    motion = np.load(ROOT / "physics" / "motion.npz", allow_pickle=False)
    cage = motion["cage_displacement_local"].astype(np.float64)
    clearance = []
    left_gap = []
    for frame in range(2150):
        moved = np.zeros((len(crown_rows), 3), dtype=np.float64)
        for region in range(5):
            moved += apply(crown_rows[:, :3], transforms[frame, region]) * crown_skin[:, region, None]
        liner = moved.copy()
        liner[:, 2] = 1.76
        index, weight = sample(liner)
        roof_z = 1.76 + np.einsum("pij,pi->pj", cage[frame, index], weight)[:, 2]
        clearance.append(float(np.min(roof_z - moved[:, 2])))
        left_inner = -0.915 + float(cage[frame, :, 0].max())
        left_gap.append(float(moved[:, 0].min() - left_inner))
    assert min(clearance) > 0.0 and min(left_gap) > 0.0
    dominant = np.argmax(skin, axis=1)
    counts = {name: int(np.count_nonzero(dominant == index) // 3) for index, name in enumerate(NAMES)}
    summary = json.loads((HERE / "summary.json").read_text())
    report = {
        "status": "pass",
        "frames": 2150,
        "fps": 120,
        "regions": counts,
        "expanded_vertices": int(len(rows)),
        "maximum_weight_sum_error": float(np.max(np.abs(skin.sum(axis=1) - 1.0))),
        "vertices_with_multiple_nonzero_weights": int(np.count_nonzero((skin > 1.0e-4).sum(axis=1) > 1)),
        "crown_samples": int(len(crown_rows)),
        "minimum_deformed_liner_clearance_m": min(clearance),
        "minimum_left_window_clearance_m": min(left_gap),
        "maximum_sampled_bounds_m": [cloud.min(axis=0).tolist(), cloud.max(axis=0).tolist()],
        "peak_head_relative_rotation_deg": summary["peak_head_relative_rotation_deg"],
        "peak_torso_rotation_deg": summary["peak_torso_rotation_deg"],
        "shoulder_asymmetry_deg": abs(
            summary["peak_right_shoulder_relative_rotation_deg"]
            - summary["peak_left_shoulder_relative_rotation_deg"]
        ),
        "limits": (
            "Mesh-envelope, normalized skin weights and rigid-transform checks only. No anatomical contact, "
            "injury metric, belt load, airbag or tissue validation."
        ),
    }
    (HERE / "validation.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
