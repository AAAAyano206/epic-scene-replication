#!/usr/bin/env python3
"""Verify public controls, cache provenance and the four-second pose interface."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess as sp
import sys

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNTIME = ROOT / ".runtime/bearing-motion"
sys.path.insert(0, str(HERE))
from setup import apply  # noqa: E402


def video(path: Path, expected_frames: int, expected_fps: int) -> dict:
    capture = cv.VideoCapture(str(path))
    frames = []
    while True:
        ok, image = capture.read()
        if not ok:
            break
        frames.append(image)
    fps = capture.get(cv.CAP_PROP_FPS)
    capture.release()
    assert len(frames) == expected_frames and abs(fps - expected_fps) < 1e-6
    return {
        "frames": len(frames),
        "fps": fps,
        "width": frames[0].shape[1],
        "height": frames[0].shape[0],
        "unique_frames": len({x.tobytes() for x in frames}),
    }


def main() -> None:
    motion = np.load(HERE / "motion.npz", allow_pickle=False)
    response = np.loadtxt(HERE / "response-feedback.tsv", skiprows=1)
    source = np.load(ROOT / ".runtime/ratchet/lock/buckle-locked.npz", allow_pickle=False)["offset"]
    feedback = np.load(RUNTIME / "buckle-feedback.npz", allow_pickle=False)["offset"].astype("f4")
    z, y = np.meshgrid(-0.75 + 0.1 * np.arange(18), -2.55 + 0.1 * np.arange(52), indexing="ij")
    upper = np.broadcast_to(
        ((z >= 0.25) & (y >= -1.95) & (y <= 1.2))[:, :, None], source.shape[1:4]
    )
    for frame, axle, selected, clearance in response:
        frame, lower = int(frame), int(np.floor(selected))
        fraction = selected - lower
        expected = (
            source[lower, upper].astype("f4") * (1.0 - fraction)
            + source[min(lower + 1, len(source) - 1), upper].astype("f4") * fraction
        )
        assert np.max(np.abs(feedback[frame, upper] - expected)) < 8e-4
        assert np.array_equal(feedback[frame, ~upper], source[frame, ~upper].astype("f4"))
    rotation = motion["rotation"].astype(float)
    orthogonal = rotation @ rotation.transpose(0, 2, 1)
    assert np.max(np.abs(orthogonal - np.eye(3))) < 2e-6
    assert np.all(np.linalg.det(rotation) > 0.99999)
    world = {key: value.copy() for key, value in np.load(ROOT / ".runtime/rivet/path.npz").items()}
    before_pos, before_rot = world["pos"].copy(), world["rot"].copy()
    apply(world)
    hit = 6433 * 5
    assert np.array_equal(world["pos"][:hit], before_pos[:hit])
    assert np.array_equal(world["pos"][hit + 480 :], before_pos[hit + 480 :])
    assert np.array_equal(world["rot"][:hit], before_rot[:hit])
    assert np.array_equal(world["rot"][hit + 480 :], before_rot[hit + 480 :])
    ids = np.load(HERE / "ids.npz", allow_pickle=False)["ids"]
    parts = np.load(HERE / "parts.npz", allow_pickle=False)["parts"]
    assert ids.shape == parts.shape == (120, 624, 1344)
    assert set(np.unique(ids)) == set(range(12))
    assert set(np.unique(parts)) == set(range(6))
    solve = json.loads((HERE / "solve.json").read_text())
    assert solve["secondary_glass_event_frame_for_render"] == 198
    assert abs(solve["response_to_undeformed_contact_offset_frames"]) <= 3
    report = {
        "schema": "bearing-two-way-verification-v1",
        "base": video(HERE / "base-120.mp4", 480, 120),
        "depth": video(HERE / "depth.mp4", 120, 30),
        "response_rows": int(len(response)),
        "fractional_response_matches_original_library": True,
        "non_upper_cache_matches_same_physics_frame": True,
        "rotation_orthogonality_max_error": float(np.max(np.abs(orthogonal - np.eye(3)))),
        "maximum_pose_step_m": float(
            np.max(np.linalg.norm(np.diff(motion["position_m"], axis=0), axis=1))
        ),
        "maximum_feedback_roll_step_deg": float(
            np.degrees(np.max(np.abs(np.diff(motion["delta_roll_rad"]))))
        ),
        "setup_changes_only_police_pose_in_shared_window": True,
        "event_frame": 198,
    }
    (HERE / "verify.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
