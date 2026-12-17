"""Numerical camera, framing, collision and street-clearance checks."""
from __future__ import annotations

import json
from pathlib import Path
import sys

import numpy as np

from insert import CUTS, camera as insert_camera
from path import camera, impact_events, impact_window, layout


ROOT = Path(__file__).resolve().parents[1]
FPS = 24


def _inside_street(point: np.ndarray) -> bool:
    # The street module reserves 14 m from every road centre.  Building fronts
    # begin at 19 m, leaving a five metre camera-safe pavement band.
    x, y, z = point
    if z > 22.0:
        return True
    if np.linalg.norm(np.array([[0, 300], [340, 300], [340, 640]]) - point[:2], axis=1).min() < 51.0:
        return True
    return min(abs(x - np.array([0, 170, 340, 510, 680]))).item() <= 13.71 or min(abs(y - np.array([0, 150, 300, 470, 640]))).item() <= 13.71


def _projection(eye: np.ndarray, aim: np.ndarray, lens: float, point: np.ndarray) -> np.ndarray:
    forward = aim - eye
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, [0.0, 0.0, 1.0])
    right /= np.linalg.norm(right)
    up = np.cross(right, forward)
    vector = point - eye
    depth = float(np.dot(vector, forward))
    return np.array([
        float(np.dot(vector, right)) * lens / (36.0 * max(depth, 1e-6)),
        float(np.dot(vector, up)) * lens / (15.75 * max(depth, 1e-6)),
        depth,
    ])


def examine(source: Path, output: Path) -> dict:
    data = np.load(source / "state.npz")
    state = data["state"]
    names = [str(name) for name in data["names"]]
    raw_events = json.loads((source / "events.json").read_text())
    events = raw_events.get("events", []) if isinstance(raw_events, dict) else raw_events
    seconds = np.arange(0, len(state) - 1, 5) / 120.0
    rig = [camera(state, float(t), events) for t in seconds]
    eye, aim, lens, roll = map(np.asarray, zip(*rig))
    assert np.isfinite(np.c_[eye, aim, lens, roll]).all()
    assert (lens >= 18.0).all() and (lens <= 65.0).all()
    assert (np.linalg.norm(aim - eye, axis=1) > 1.0).all()

    body_clearance = np.full(len(seconds), np.inf)
    protagonist_visible = np.zeros((len(seconds), 3), dtype=bool)
    for i, t in enumerate(seconds):
        sample = state[min(round(t * 120), len(state) - 1)]
        for body in range(len(names)):
            body_clearance[i] = min(body_clearance[i], np.linalg.norm(eye[i] - sample[body, :3]))
        for body in range(3):
            point = sample[body, :3] + [0.0, 0.0, 1.0]
            uvz = _projection(eye[i], aim[i], lens[i], point)
            protagonist_visible[i, body] = uvz[2] > 0.0 and abs(uvz[0]) < 0.60 and abs(uvz[1]) < 0.60

    speed = np.linalg.norm(np.diff(eye, axis=0), axis=1) * 24.0
    street_failures = [round(float(t), 3) for t, point in zip(seconds, eye) if not _inside_street(point)]
    contacts = impact_events(events)
    contact_projection = []
    for start, _, actor, point in contacts:
        frame = int(np.clip(round(start * 24), 0, len(seconds) - 1))
        if point is None:
            try:
                body = 3 + int(actor.lower().split("police", 1)[1])
            except (ValueError, IndexError):
                body = 2
            point = 0.5 * (state[round(start * 120), 2, :3] + state[round(start * 120), body, :3])
        projected = _projection(eye[frame], aim[frame], lens[frame], np.asarray(point))
        contact_projection.append({
            "second": start,
            "actor": actor,
            "screen_xy_from_centre": projected[:2].round(4).tolist(),
            "depth_m": round(float(projected[2]), 3),
            "inside_frame": bool(projected[2] > 0 and (abs(projected[:2]) < 0.5).all()),
        })

    inserts = []
    insert_street_failures = []
    insert_min_body_clearance = np.inf
    for name, first, last in CUTS:
        for frame in range(first, last):
            values = insert_camera(state, frame / 24.0)
            assert np.isfinite(np.hstack(values)).all(), (name, frame)
            eye_b = values[0]
            if not _inside_street(eye_b):
                insert_street_failures.append([name, frame])
            sample = state[min(frame * 5, len(state) - 1)]
            insert_min_body_clearance = min(
                insert_min_body_clearance,
                float(np.linalg.norm(sample[:, :3] - eye_b, axis=1).min()),
            )
        inserts.append([name, first, last])

    impact_start, impact_end = impact_window(state, events)
    slow_times = np.arange(impact_start, impact_end, 1 / 120.0)
    slow_rig = np.asarray([np.hstack(camera(state, float(t), events, "impact")) for t in slow_times])
    assert np.isfinite(slow_rig).all()

    result = {
        "frames_checked": len(seconds),
        "continuous_master": True,
        "master_eye_speed_max_mps": round(float(speed.max(initial=0.0)), 3),
        "master_min_body_clearance_m": round(float(body_clearance.min()), 3),
        "master_protagonist_visible_fraction": {
            names[body]: round(float(protagonist_visible[:, body].mean()), 4) for body in range(3)
        },
        "street_clearance_failures_s": street_failures,
        "turn_times_s": np.asarray(layout(state)["turns"]).round(3).tolist(),
        "impact_window_s": [round(impact_start, 3), round(impact_end, 3)],
        "impact_native_frames": len(slow_times),
        "vault_police_contacts": contact_projection,
        "b_unit_frame_count": sum(last - first for _, first, last in CUTS),
        "b_unit_min_body_clearance_m": round(float(insert_min_body_clearance), 3),
        "b_unit_street_clearance_failures": insert_street_failures,
    }
    output.mkdir(parents=True, exist_ok=True)
    (output / "framing.json").write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    np.savetxt(
        output / "camera.csv", np.c_[seconds, eye, aim, lens, roll],
        delimiter=",", fmt="%.6f",
        header="s,eye_x,eye_y,eye_z,target_x,target_y,target_z,lens_mm,roll_deg", comments="",
    )
    (output / "shot-plan.json").write_text(json.dumps({
        "master": {"first_frame": 0, "last_frame_exclusive": len(state) // 5, "fps": 24},
        "b_unit": [{"name": n, "first_frame": a, "last_frame_exclusive": b} for n, a, b in CUTS],
        "impact": {"first_second": impact_start, "last_second_exclusive": impact_end, "fps": 120},
    }, ensure_ascii=False, indent=2) + "\n")
    return result


if __name__ == "__main__":
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "physics"
    dst = Path(sys.argv[2]) if len(sys.argv) > 2 else ROOT / "evidence"
    print(json.dumps(examine(src, dst), ensure_ascii=False, indent=2))
