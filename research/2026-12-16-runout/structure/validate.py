#!/usr/bin/env python3
"""Validate damage identity, monotonicity, timing and ground constraints."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent


def validate(dense_path: Path, manifest_path: Path, require_task_shape: bool = True) -> dict[str, object]:
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    with np.load(dense_path, allow_pickle=False) as dense:
        fps = int(dense["fps"])
        frames = int(dense["frames"])
        node_count = int(manifest["model"]["cage_nodes"])
        shard_count = int(manifest["model"]["glass_shards"])
        component_count = int(manifest["model"]["components"])
        if require_task_shape:
            assert (frames, fps) == (2150, 120)
        assert dense["cage_rest_local"].shape == (node_count, 3)
        assert dense["cage_displacement_local"].shape == (frames, node_count, 3)
        assert dense["cage_plastic_local"].shape == (frames, node_count, 3)
        assert dense["cage_damage"].shape == (frames, node_count)
        assert dense["glass_shard_vertices_world"].shape == (frames, shard_count, 3, 3)
        assert dense["component_vertices_world"].shape == (frames, component_count, 8, 3)
        assert dense["glass_shard_release_frame"].shape == (shard_count,)
        for key in dense.files:
            assert np.all(np.isfinite(dense[key])), key
        damage = dense["cage_damage"]
        cracks = dense["glass_crack"]
        assert np.all(np.diff(damage, axis=0) >= -1.0e-7)
        assert np.all(np.diff(cracks, axis=0) >= -1.0e-7)
        component = dense["component_state"]
        shard = dense["glass_shard_released"]
        assert np.all(np.diff(component, axis=0) >= 0)
        assert np.all(np.diff(shard, axis=0) >= 0)
        shard_heights = dense["glass_shard_vertices_world"][..., 2][shard.astype(bool)]
        component_heights = dense["component_vertices_world"][..., 2][component == 2]
        if shard_heights.size:
            assert float(shard_heights.min()) >= -1.0e-4
        if component_heights.size:
            assert float(component_heights.min()) >= -1.0e-4
        assert float(np.linalg.norm(dense["cage_displacement_local"], axis=2).max()) <= 0.481
        assert float(np.linalg.norm(dense["cage_plastic_local"], axis=2).max()) <= 0.401
        assert np.array_equal(
            dense["glass_shard_release_frame"],
            np.asarray([row["release_frame"] for row in manifest["glass_shards"]]),
        )
        assert np.array_equal(dense["component_release_frame"], np.asarray([row["release_frame"] for row in manifest["components"]]))
        for index, release_frame in enumerate(dense["glass_shard_release_frame"]):
            if release_frame < 0:
                assert not np.any(shard[:, index])
            else:
                assert not np.any(shard[:release_frame, index])
                assert np.all(shard[release_frame:, index])
        for index, release_frame in enumerate(dense["component_release_frame"]):
            if release_frame < 0:
                assert not np.any(component[:, index] == 2)
            else:
                assert not np.any(component[:release_frame, index] == 2)
                assert np.all(component[release_frame:, index] == 2)
        report: dict[str, object] = {
            "passed": True,
            "frames": frames,
            "fps": fps,
            "finite_arrays": len(dense.files),
            "monotonic_damage": True,
            "monotonic_cracks": True,
            "traceable_glass_shards": shard_count,
            "traceable_components": component_count,
            "released_glass_shards": int(np.count_nonzero(shard[-1])),
            "released_components": int(np.count_nonzero(component[-1] == 2)),
            "minimum_released_vertex_height_m": min(
                float(shard_heights.min()) if shard_heights.size else float("inf"),
                float(component_heights.min()) if component_heights.size else float("inf"),
            ),
        }
    return report


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dense", type=Path, default=HERE / "damage-120hz.npz")
    parser.add_argument("--manifest", type=Path, default=HERE / "manifest.json")
    parser.add_argument("--report", type=Path, default=HERE / "validation.json")
    parser.add_argument("--allow-other-shape", action="store_true")
    return parser.parse_args()


if __name__ == "__main__":
    arguments = parse_args()
    result = validate(arguments.dense, arguments.manifest, not arguments.allow_other_shape)
    arguments.report.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))
