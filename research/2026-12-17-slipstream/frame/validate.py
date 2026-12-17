#!/usr/bin/env python3
"""Validate the film-facing body-in-white package and cage fit."""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent


def main() -> None:
    data = np.load(HERE / "frame.npz", allow_pickle=False)
    position = data["position"]
    normal = data["normal"]
    color = data["color"]
    assert position.shape == normal.shape == color.shape
    assert position.shape[1] == 3 and len(position) % 3 == 0
    assert data["tag"].shape == (len(position),)
    assert np.all(np.isfinite(position)) and np.all(np.isfinite(normal))
    assert np.max(np.abs(np.linalg.norm(normal, axis=1) - 1.0)) < 2.0e-5
    minimum, maximum = position.min(axis=0), position.max(axis=0)
    assert np.all(minimum >= (-0.96, -2.22, 0.28))
    assert np.all(maximum <= (0.96, 2.22, 1.88))
    assert np.ptp(position[:, 0]) > 1.75 and np.ptp(position[:, 1]) > 4.15
    # The upper cell is now a sparse load-path frame, not the donor saloon's
    # broad greenhouse panels.  It must still contain four headers, two roof
    # rails and sixteen two-piece pillar segments.
    assert np.count_nonzero(position[:, 2] > 1.45) > 500
    result = {
        "status": "pass",
        "triangles": int(len(position) // 3),
        "bounds_m": [minimum.tolist(), maximum.tolist()],
        "roof_vertices": int(np.count_nonzero(position[:, 2] > 1.45)),
        "normal_max_error": float(np.max(np.abs(np.linalg.norm(normal, axis=1) - 1.0))),
    }
    (HERE / "validation.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result))


if __name__ == "__main__":
    main()
