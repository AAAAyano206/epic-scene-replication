#!/usr/bin/env python3
"""Measure the rollover geometry and write a reproducible JSON report."""

from __future__ import annotations

from pathlib import Path
import json
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import impact_scene as impact  # noqa: E402


def _project(xyz: np.ndarray, camera: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    homogeneous = np.c_[xyz, np.ones(len(xyz), np.float32)]
    view = homogeneous @ camera[:12].reshape(3, 4).T
    uv = np.c_[
        camera[12] * view[:, 0] / view[:, 2] + camera[14],
        camera[13] * view[:, 1] / view[:, 2] + camera[15],
    ]
    return view, uv


def measure() -> dict:
    minimum_rendered_depth = float("inf")
    maximum_visible_radius = 0.0
    maximum_visible_motion = 0.0
    worst_motion_frame = 0
    maximum_ground_penetration = 0.0
    row_counts = None

    for frame in range(impact.FRAMES):
        _, camera, width, height, splats, old, previous_camera, _ = impact.scene(frame)
        groups = impact._groups(frame)
        counts = {name: len(value) for name, value in groups.items()}
        if row_counts is None:
            row_counts = counts
        elif counts != row_counts:
            raise RuntimeError(f"row identity changed at frame {frame}")

        for name in ("body", "stripe", "wheels", "glass", "debris"):
            penetration = float(groups[name][:, 1].max() - impact.GROUND_Y)
            maximum_ground_penetration = max(maximum_ground_penetration, penetration)

        view, uv = _project(splats[:, :3], camera)
        old_view, old_uv = _project(old, previous_camera)
        visible = (
            (view[:, 2] >= camera[16])
            & (old_view[:, 2] >= previous_camera[16])
            & (uv[:, 0] >= -64)
            & (uv[:, 0] <= width + 64)
            & (uv[:, 1] >= -64)
            & (uv[:, 1] <= height + 64)
            & (old_uv[:, 0] >= -64)
            & (old_uv[:, 0] <= width + 64)
            & (old_uv[:, 1] >= -64)
            & (old_uv[:, 1] <= height + 64)
        )
        if visible.any():
            minimum_rendered_depth = min(minimum_rendered_depth, float(view[visible, 2].min()))
            radius = camera[12] * splats[:, 4:7].max(axis=1) / view[:, 2]
            maximum_visible_radius = max(maximum_visible_radius, float(radius[visible].max()))
            motion = np.linalg.norm(uv[visible] - old_uv[visible], axis=1)
            frame_motion = float(motion.max())
            if frame_motion > maximum_visible_motion:
                maximum_visible_motion = frame_motion
                worst_motion_frame = frame

    contact = impact._state(impact.CONTACT_FRAME)
    # Travel is toward -X.  The leading outer wheel therefore uses local
    # coordinates (-1.58, +1.04).  This is a world-coordinate contact metric,
    # not a material or tyre-force solution.
    front_wheel_x = contact["x"] - 1.58
    front_wheel_z = contact["z"] + 1.04
    curb_delta = abs(front_wheel_z - float(impact._curb_edge(front_wheel_x)))

    return {
        "classification": "deterministic kinematic 3DGS previs, not finite-element analysis",
        "frames": impact.FRAMES,
        "fps": impact.FPS,
        "duration_seconds": impact.FRAMES / impact.FPS,
        "resolution": [impact.WIDTH, impact.HEIGHT],
        "row_counts": row_counts,
        "total_rows": sum(row_counts.values()),
        "events": {
            "front_wheel_curb_contact": impact.CONTACT_FRAME,
            "body_debris_release": 47,
            "glass_release": impact.GLASS_BREAK_FRAME,
            "roof_contact": impact.ROOF_CONTACT_FRAME,
            "settled_inverted_slide": impact.SETTLE_FRAME,
        },
        "contact": {
            "curb_height_m": 0.22,
            "front_outer_wheel_radius_m": 0.39,
            "wheel_to_curb_edge_lateral_delta_m": curb_delta,
            "roll_degrees_at_contact": np.degrees(contact["roll"]),
            "roll_degrees_at_roof_contact": np.degrees(impact._state(impact.ROOF_CONTACT_FRAME)["roll"]),
        },
        "damage_at_last_frame": {
            key: impact._state(impact.FRAMES - 1)[key]
            for key in ("front_crush", "side_crush", "roof_crush")
        },
        "ground": {
            "ground_y_m": impact.GROUND_Y,
            "maximum_penetration_m": max(0.0, maximum_ground_penetration),
        },
        "raster_safety": {
            "near_plane_m": float(impact._camera(0)[16]),
            "minimum_depth_for_points_visible_in_both_frames_m": minimum_rendered_depth,
            "maximum_visible_projected_gaussian_radius_px": maximum_visible_radius,
            "maximum_visible_current_to_previous_motion_px": maximum_visible_motion,
            "worst_motion_frame": worst_motion_frame,
            "scan_covariance_axis_limit_m": 0.30,
        },
    }


def main() -> None:
    output = HERE / "outputs"
    output.mkdir(parents=True, exist_ok=True)
    result = measure()
    path = output / "measurements.json"
    path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(path)
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
