#!/usr/bin/env python3
"""Fail closed on geometry, cadence, release and stunt continuity."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", type=Path)
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    with np.load(args.cache, allow_pickle=False) as data:
        pack = {key: data[key] for key in data.files}
    hz = int(pack["hz"]); count = len(pack["pos"])
    assert hz == 120 and int(pack["solve_hz"]) >= 480
    assert pack["pos"].shape == (count, 4, 3)
    assert pack["rot"].shape == (count, 4, 3, 3)
    assert pack["hooks"].shape == (count, 2, 2, 3)
    assert pack["rope_points"].shape == (count, 2, 37, 3)
    assert pack["crush"].shape == (count, 2)
    assert np.isfinite(pack["pos"]).all() and np.isfinite(pack["rot"]).all()
    identity = np.einsum("...ji,...jk->...ik", pack["rot"], pack["rot"])
    rotation_error = float(np.max(np.abs(identity - np.eye(3))))
    assert rotation_error < 2e-5
    maximum_step = float(np.linalg.norm(np.diff(pack["pos"], axis=0), axis=2).max())
    assert maximum_step < .55
    assert float(np.abs(pack["pos"][:, :2, 0]).max()) < 10.0
    assert float(np.abs(pack["pos"][:, 2:, 0]).max()) < 13.0
    assert float(pack["pos"][:, :, 2].min()) > -.08
    release = round(float(pack["release_time"]) * hz)
    assert np.all(pack["tension"][release + 1:] < 1e-5)
    assert np.all(np.diff(pack["crush"], axis=0) >= -1e-7)
    rope_length = np.linalg.norm(np.diff(pack["rope_points"], axis=2), axis=3).sum(axis=2)
    stretch = rope_length / pack["rope_rest"][None, :] - 1
    assert float(stretch.max()) < .035
    report = {
        "schema": "recoil-unified-world-validation-v3",
        "cache_sha256": sha256(args.cache),
        "frames": count,
        "duration_s": (count - 1) / hz,
        "rotation_orthogonality_max_error": rotation_error,
        "maximum_object_step_m": maximum_step,
        "maximum_truck_lane_offset_m": float(np.abs(pack["pos"][:, :2, 0]).max()),
        "maximum_world_lane_offset_m": float(np.abs(pack["pos"][:, 2:, 0]).max()),
        "minimum_geometry_centre_z_m": float(pack["pos"][:, :, 2].min()),
        "maximum_rope_stretch_ratio": float(stretch.max()),
        "maximum_roof_crush_left_right_m": pack["crush"].max(axis=0).round(6).tolist(),
        "release_frame": release,
        "post_release_max_tension_n": float(pack["tension"][release + 1:].max()),
    }
    target = args.report or args.cache.with_name("validation.json")
    target.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
