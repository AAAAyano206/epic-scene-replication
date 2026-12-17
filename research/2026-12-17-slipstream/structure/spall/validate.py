#!/usr/bin/env python3
"""Validate V16 secondary breakup independently of the renderer."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import time

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "structure"))
from glass import Glass, TAG_FINE_GLASS, TAG_FREE_GLASS  # noqa: E402


def validate(root: Path) -> dict[str, object]:
    started = time.monotonic()
    glass = Glass(root)
    release = glass._data["side_piece_release_frame"][glass._micro_parent]
    released = release >= 0
    selected_released = glass._secondary.selected & released
    assert selected_released.any()
    assert glass._secondary.stats.maximum_added_vertices < 70_000

    frames = (0, 125, 300, 1113, 1124, 1131, 1170, 1240, 1293, 1402, 1497, 1775, 2149)
    counts: dict[str, int] = {}
    maxima: dict[str, float] = {}
    for frame in frames:
        mesh = glass.mesh(frame)
        assert mesh.dtype == np.float32 and mesh.shape[1] == 10
        assert len(mesh) % 3 == 0 and np.all(np.isfinite(mesh))
        assert len(mesh) < 310_000
        free = np.isin(mesh[:, 9], (TAG_FREE_GLASS, TAG_FINE_GLASS))
        if np.any(free):
            # The existing road/ramp solver uses z=0 outside the yellow nose.
            # The renderer must not place an emitted vertex under that support.
            assert float(mesh[free, 2].min()) >= 0.0009
        counts[str(frame)] = len(mesh)
        maxima[str(frame)] = float(mesh[:, 2].max())

    # All selected released fragments eventually pass the delayed second-contact
    # gate.  Fragment count rises, then remains stable after the last landing.
    late = glass.mesh(2149)
    assert counts["2149"] == counts["1775"]
    assert counts["2149"] > 172_230
    stats = glass._secondary.stats
    result = {
        "passed": True,
        "frames": glass.frames,
        "fps": glass.fps,
        "primary_micro_fragments": int(len(glass._micro_parent)),
        "released_primary_micro_fragments": int(released.sum()),
        "secondary_candidates": int(stats.candidates),
        "secondary_selected_total": int(stats.selected),
        "secondary_selected_released": int(selected_released.sum()),
        "minimum_selected_impact_speed_m_s": stats.minimum_impact_speed_m_s,
        "mean_selected_impact_speed_m_s": stats.mean_selected_impact_speed_m_s,
        "maximum_added_vertices": stats.maximum_added_vertices,
        "sampled_vertex_counts": counts,
        "sampled_maximum_height_m": maxima,
        "peak_sampled_vertices": max(counts.values()),
        "renderer_vertex_budget": 310_000,
        "seconds": round(time.monotonic() - started, 3),
        "limits": "Deterministic render breakup. No fragment-fragment or occupant contact solve.",
    }
    glass.close()
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--report", type=Path, default=HERE / "validation.json")
    arguments = parser.parse_args()
    report = validate(arguments.root)
    arguments.report.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
