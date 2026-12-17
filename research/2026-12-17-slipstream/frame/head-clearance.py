#!/usr/bin/env python3
"""Export 120 Hz roof-liner locations and front-occupant headroom."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent


def binding(points: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    unit = np.clip((points - (-0.96, -2.22, 0.28)) / (1.92, 4.44, 1.60), 0.0, 1.0) * (4, 8, 4)
    lower = np.minimum(unit.astype(np.int32), (3, 7, 3))
    fraction = unit - lower
    corner = np.indices((2, 2, 2)).reshape(3, 8).T
    indices = (lower[:, None, :] + corner) @ np.array((1, 5, 45))
    weights = np.prod(np.where(corner, fraction[:, None, :], 1.0 - fraction[:, None, :]), axis=2)
    return indices, weights


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--motion", type=Path, default=HERE.parent / "physics" / "motion.npz")
    arguments = parser.parse_args()
    motion = np.load(arguments.motion, allow_pickle=False)
    # V14's black SUV is left-hand drive.  These are reference points for the
    # occupant solver, not a fitted anthropomorphic test device.
    head_top = np.array(((-0.43, 0.11, 1.57), (0.43, 0.11, 1.57)), dtype=np.float64)
    liner_rest = head_top.copy()
    liner_rest[:, 2] = 1.76
    indices, weights = binding(liner_rest)
    displacement = motion["cage_displacement_local"].astype(np.float64)
    liner = liner_rest[None] + np.einsum("fpij,pi->fpj", displacement[:, indices], weights)
    head = np.broadcast_to(head_top, liner.shape).copy()
    clearance = liner[..., 2] - head[..., 2]
    output = HERE / "head-clearance.npz"
    np.savez_compressed(
        output,
        fps=np.int32(120),
        names=np.asarray(("driver_left", "passenger_right")),
        head_top_local=head.astype("f4"),
        roof_liner_local=liner.astype("f4"),
        vertical_clearance_m=clearance.astype("f4"),
    )
    minimum_index = np.unravel_index(np.argmin(clearance), clearance.shape)
    report = {
        "schema": "keel15-front-headroom-reference-v1",
        "frames": int(len(clearance)),
        "rest_clearance_m": clearance[0].tolist(),
        "minimum_clearance_m": clearance.min(axis=0).tolist(),
        "final_clearance_m": clearance[-1].tolist(),
        "minimum_sample": int(minimum_index[0]),
        "minimum_side": ("driver_left", "passenger_right")[minimum_index[1]],
        "meaning": "vertical reference only; not an ATD injury or survival-space assessment",
    }
    (HERE / "head-clearance.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report))


if __name__ == "__main__":
    main()
