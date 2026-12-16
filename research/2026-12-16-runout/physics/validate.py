#!/usr/bin/env python3
"""Fail-fast checks for the V13 120 Hz motion interchange package."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
FRAMES = 2150
FPS = 120


def main() -> None:
    data = np.load(HERE / "motion.npz", allow_pickle=False)
    expected = {
        "pos": (FRAMES, 3, 3),
        "rot": (FRAMES, 3, 3, 3),
        "lin_vel": (FRAMES, 3, 3),
        "ang_vel": (FRAMES, 3, 3),
        "wheel_centres": (FRAMES, 3, 4, 3),
        "wheel_compression": (FRAMES, 3, 4),
        "wheel_phase": (FRAMES, 3, 4),
        "steering": (FRAMES, 3, 4),
        "contact_impulse": (FRAMES, 3, 3),
        "contact_force": (FRAMES, 3, 3),
        "contact_point": (FRAMES, 3, 3),
        "contact_normal": (FRAMES, 3, 3),
        "contact_kind": (FRAMES, 3),
        "barrier_impulse": (FRAMES, 3, 3),
        "body_ground_impulse": (FRAMES, 3, 3),
        "scrape_force": (FRAMES, 3, 3),
        "vehicle_contact_force": (FRAMES, 3, 3),
    }
    for key, shape in expected.items():
        assert data[key].shape == shape, (key, data[key].shape, shape)
        assert np.all(np.isfinite(data[key])), f"non-finite values in {key}"
    assert data["vehicle_names"].tolist() == ["black", "yellow", "blue"]
    assert int(data["fps"]) == FPS and int(data["frame_count"]) == FRAMES
    assert np.isclose(data["time"][-1], (FRAMES - 1) / FPS, atol=2e-6)

    rotations = data["rot"].astype(np.float64)
    ident = np.einsum("...ji,...jk->...ik", rotations, rotations)
    assert np.max(np.abs(ident - np.eye(3))) < 2e-5
    assert np.min(np.linalg.det(rotations)) > 0.99998

    black_r = rotations[:, 0]
    roll = np.unwrap(np.arctan2(black_r[:, 2, 0], black_r[:, 2, 2]))
    maximum_roll = float(np.max(np.abs(np.degrees(roll))))
    final_speed = float(np.linalg.norm(data["lin_vel"][-1, 0]))
    assert 165.0 < maximum_roll < 230.0, maximum_roll
    assert black_r[-1, 2, 2] < -0.98, black_r[-1, 2, 2]
    assert final_speed < 0.1, final_speed
    assert data["pos"][-1, 0, 0] < 0.0
    assert np.max(data["pos"][:, 2, 0]) <= 2.01
    assert data["pos"][1100, 1, 0] >= 9.0
    assert 16.0 < data["pos"][-1, 1, 0] < 18.0
    assert np.linalg.norm(data["barrier_impulse"], axis=2).max() > 100.0
    assert np.linalg.norm(data["body_ground_impulse"], axis=2).max() > 100.0
    assert np.linalg.norm(data["vehicle_contact_force"][:790], axis=2).max() > 10_000.0

    events = json.loads((HERE / "events.json").read_text())["events"]
    first = {}
    for event in events:
        first.setdefault(event["type"], event)
    for name in ("yellow_side", "barrier_left_front", "split", "ground_side", "roof_impact", "slide", "rest"):
        assert name in first, name
    assert 9.1 < first["barrier_left_front"]["time_s"] < 9.5
    assert first["barrier_left_front"]["sample"] < first["roof_impact"]["sample"] < first["rest"]["sample"]
    assert first["rest"]["time_s"] < 15.0
    assert json.loads((HERE / "road.json").read_text())["barrier"]["height_m"] == 0.90
    print(json.dumps({"status": "pass", "maximum_roll_deg": maximum_roll, "final_speed_mps": final_speed,
                      "barrier_s": first["barrier_left_front"]["time_s"],
                      "roof_s": first["roof_impact"]["time_s"], "rest_s": first["rest"]["time_s"]}))


if __name__ == "__main__":
    main()
