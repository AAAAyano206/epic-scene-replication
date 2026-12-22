#!/usr/bin/env python3
"""Seat the deformed roof on the road without premature plastic response."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
RUNTIME = ROOT / ".runtime/bearing-seat"
DYNAMICS = HERE.parent / "dynamics"
RIVET = ROOT / ".runtime/rivet"
RATCHET = ROOT / ".runtime/ratchet"
TARGET_M = 0.0015
START = 176
FRAMES = 480

sys.path.insert(0, str(DYNAMICS))
import solve as dynamics  # noqa: E402


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    RUNTIME.mkdir(parents=True, exist_ok=True)
    dynamics.RUNTIME = RUNTIME
    shell = dynamics.Shell()
    world = dynamics.base_world()
    source_cache = np.asarray(
        np.load(RATCHET / "lock/buckle-locked.npz", allow_pickle=False)["offset"], np.float32
    )
    source_pack = np.load(RIVET / "structure.npz", allow_pickle=False)
    source_state = np.asarray(source_pack["state"], np.float32)
    initial = np.load(DYNAMICS / "motion.npz", allow_pickle=False)
    position = initial["position_m"].astype(float).copy()
    rotation = initial["rotation"].astype(float).copy()
    delta_position = initial["delta_position_m"].astype(float).copy()
    delta_roll = initial["delta_roll_rad"].astype(float).copy()
    delta_rotation = initial["delta_rotation"].astype(float).copy()

    z, y = np.meshgrid(dynamics.GRID_Z, dynamics.GRID_Y, indexing="ij")
    upper = np.broadcast_to(
        ((z >= 0.25) & (y >= -1.95) & (y <= 1.2))[:, :, None],
        source_cache.shape[1:4],
    )
    output_cache = source_cache.copy()
    output_state = source_state.copy()
    selected = 176.0
    current_upper = source_cache[176, upper].copy()
    current_state = source_state[176].copy()
    rows = []

    def response(
        frame: int, response_upper: np.ndarray, response_state: np.ndarray, pose_z: float = 0.0
    ) -> tuple[float, float, np.ndarray]:
        field = source_cache[frame].copy()
        field[upper] = response_upper
        panel = shell.evaluate(frame, field, response_state, world)
        points = panel @ rotation[frame].T + (position[frame] + [0.0, 0.0, pose_z])
        return (
            float(points[shell.top_paint, 2].min()),
            float(points[shell.solid, 2].min()),
            field,
        )

    for frame in range(FRAMES):
        if frame < START:
            top, solid, field = response(frame, source_cache[frame, upper], source_state[frame])
            state = source_state[frame]
            support = 0.0
            field_step = 0.0
        else:
            previous_upper = current_upper.copy()
            top, solid, field = response(frame, current_upper, current_state)
            if top < TARGET_M:
                target_frame = max(int(np.floor(selected)) + 1, 177)
                limit = min(frame + 28, 340)
                while target_frame < limit and response(
                    frame, source_cache[target_frame, upper], source_state[target_frame]
                )[0] < TARGET_M:
                    target_frame += 1
                target_upper = source_cache[target_frame, upper]
                target_state = source_state[target_frame]
                low, high = 0.0, 1.0
                for _ in range(8):
                    alpha = 0.5 * (low + high)
                    trial_upper = current_upper * (1.0 - alpha) + target_upper * alpha
                    trial_state = current_state * (1.0 - alpha) + target_state * alpha
                    if response(frame, trial_upper, trial_state)[0] >= TARGET_M:
                        high = alpha
                    else:
                        low = alpha
                current_upper = current_upper * (1.0 - high) + target_upper * high
                current_state = current_state * (1.0 - high) + target_state * high
                selected = selected * (1.0 - high) + target_frame * high
                top, solid, field = response(frame, current_upper, current_state)
            support = max(0.0, TARGET_M - solid)
            if support:
                top, solid, field = response(frame, current_upper, current_state, support)
            state = current_state
            field_step = float(np.max(np.abs(current_upper - previous_upper)))
        position[frame, 2] += support
        delta_position[frame, 2] += support
        output_cache[frame, upper] = field[upper]
        output_state[frame] = state
        rows.append((frame, selected if frame >= START else frame, top, solid, support, field_step))

    table = np.asarray(rows)
    np.savetxt(
        HERE / "response-feedback.tsv", table[START:], delimiter="\t",
        fmt=["%d", "%.7f", "%.9f", "%.9f", "%.9f", "%.9f"],
        header=("physics_frame\tplastic_response_frame\tfinal_top_paint_min_z_m\t"
                "final_solid_min_z_m\trigid_support_delta_z_m\tmax_upper_field_step_m"), comments="",
    )
    np.savetxt(
        HERE / "contact-final.tsv", table, delimiter="\t",
        fmt=["%d", "%.7f", "%.9f", "%.9f", "%.9f", "%.9f"],
        header=("physics_frame\tplastic_response_frame\tfinal_top_paint_min_z_m\t"
                "final_solid_min_z_m\trigid_support_delta_z_m\tmax_upper_field_step_m"), comments="",
    )
    np.savez_compressed(RUNTIME / "buckle-feedback.npz", offset=output_cache.astype("f2"))
    np.savez_compressed(
        RUNTIME / "structure-feedback.npz", channels=source_pack["channels"], state=output_state,
        model_sha256=source_pack["model_sha256"], world_sha256=source_pack["world_sha256"],
        schema=np.asarray("bearing-seat-continuous-v1"),
    )
    np.savez_compressed(
        HERE / "motion.npz",
        delta_position_m=delta_position.astype("f4"), delta_roll_rad=delta_roll.astype("f4"),
        delta_rotation=delta_rotation.astype("f4"), position_m=position.astype("f4"),
        rotation=rotation.astype("f4"),
    )
    response_rows = table[START:]
    active = response_rows[response_rows[:, 1] > 176.000001]
    contact = response_rows[response_rows[:, 2] <= 0.005]
    support_steps = np.abs(np.diff(table[:, 4]))
    pose_z_steps = np.abs(np.diff(position[:, 2]))
    left_start = shell.evaluate(81, output_cache[81], output_state[81], world)[shell.left]
    left_end = shell.evaluate(479, output_cache[479], output_state[479], world)[shell.left]
    report = {
        "schema": "bearing-seat-continuous-contact-v1",
        "frames": FRAMES,
        "fps": 120,
        "target_clearance_m": TARGET_M,
        "first_plastic_response_frame": int(active[0, 0]) if len(active) else None,
        "first_final_top_paint_at_or_below_5mm_frame": int(contact[0, 0]) if len(contact) else None,
        "response_to_visible_contact_offset_frames": (
            int(active[0, 0] - contact[0, 0]) if len(active) and len(contact) else None
        ),
        "maximum_response_step_frames": float(np.diff(response_rows[:, 1]).max()),
        "maximum_upper_field_step_m": float(response_rows[:, 5].max()),
        "minimum_final_top_paint_z_m": float(table[START:, 2].min()),
        "minimum_final_solid_z_m": float(table[START:, 3].min()),
        "maximum_additional_support_m": float(table[START:, 4].max()),
        "maximum_additional_support_step_m": float(support_steps.max()),
        "maximum_additional_support_step_frame": int(support_steps.argmax() + 1),
        "maximum_pose_z_step_m": float(pose_z_steps.max()),
        "maximum_pose_z_step_frame": int(pose_z_steps.argmax() + 1),
        "frame_199_top_paint_z_m": float(table[199, 2]),
        "frame_199_solid_z_m": float(table[199, 3]),
        "last_frame_top_paint_z_m": float(table[-1, 2]),
        "last_frame_solid_z_m": float(table[-1, 3]),
        "max_longitudinal_delta_m": float(np.abs(delta_position[:, 1]).max()),
        "max_vertical_delta_m_from_original_route": float(np.abs(delta_position[:, 2]).max()),
        "left_door_vertices": int(shell.left.sum()),
        "left_door_local_drift_m": float(np.linalg.norm(left_end - left_start, axis=1).max()),
        "secondary_glass_event_frame_for_render": int(active[0, 0]) if len(active) else None,
        "motion_sha256": sha256(HERE / "motion.npz"),
        "cache_sha256": sha256(RUNTIME / "buckle-feedback.npz"),
        "structure_sha256": sha256(RUNTIME / "structure-feedback.npz"),
        "limits": [
            "fixed Bearing dynamics pose is the starting trajectory",
            "plastic amplitudes interpolate an inherited reduced-order response library",
            "only a one-sided vertical support correction is added after the root solve",
        ],
    }
    (HERE / "solve.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    shell.context.release()


if __name__ == "__main__":
    main()
