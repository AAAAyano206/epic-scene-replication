#!/usr/bin/env python3
"""Run shot-87 planar contact dynamics and export an audit-friendly JSON."""

from __future__ import annotations

import hashlib
import json
import math
from pathlib import Path
from typing import Any

import numpy as np

from solve import Instant, Result, build_case, rotation, solve, steering_command


ROOT = Path(__file__).resolve().parent
OUTPUT = ROOT / "shot-087-contact.json"
SUMMARY = ROOT / "summary.json"
FPS = 24.0
FRAMES = 158
MAIN_FRAME_OFFSET = 4602


def _number(value: float) -> float:
    return round(float(value), 9)


def _vec(value: np.ndarray) -> dict[str, float]:
    return {"x": _number(value[0]), "y": _number(value[1])}


def _vehicle_payload(vehicle: Any, instant: Instant, state: Any, tyre: np.ndarray) -> dict[str, Any]:
    local_velocity = rotation(state.yaw_rad).T @ state.velocity_mps
    return {
        "position_m": _vec(state.position_m),
        "velocity_mps": _vec(state.velocity_mps),
        "lateral_speed_mps": _number(local_velocity[0]),
        "longitudinal_speed_mps": _number(local_velocity[1]),
        "yaw_rad": _number(state.yaw_rad),
        "yaw_rate_radps": _number(state.yaw_rate_radps),
        "steering_rad": _number(steering_command(vehicle, state, instant.time_s)),
        "wheel_lateral_force_n": {
            "front_left": _number(tyre[0]),
            "front_right": _number(tyre[1]),
            "rear_left": _number(tyre[2]),
            "rear_right": _number(tyre[3]),
        },
    }


def _frame_payload(index: int, instant: Instant, black: Any, yellow: Any, prior_impulse: float) -> dict[str, Any]:
    contact_geometry = None
    if instant.contact_active:
        contact_geometry = {
            "world_point_m": _vec(instant.contact_world_m),
            "normal_black_to_yellow": _vec(instant.contact_normal_world),
            "black_body_local_point_m": _vec(instant.black_contact_local_m),
            "yellow_body_local_point_m": _vec(instant.yellow_contact_local_m),
        }
    black_share = (1.0 / 2.20e6) / (1.0 / 2.20e6 + 1.0 / 1.50e6)
    return {
        "frame": index,
        "main_timeline_frame": MAIN_FRAME_OFFSET + index,
        "time_s": _number(instant.time_s),
        "vehicles": {
            black.name: _vehicle_payload(black, instant, instant.black, instant.black_tyre_n),
            yellow.name: _vehicle_payload(yellow, instant, instant.yellow, instant.yellow_tyre_n),
        },
        "contact": {
            "active": instant.contact_active,
            "geometry": contact_geometry,
            "centre_distance_m": _number(instant.anchor_distance_m),
            "penetration_m": _number(instant.penetration_m),
            "elastic_crush_m": _number(instant.elastic_crush_m),
            "permanent_crush_m": {
                "total": _number(instant.plastic_crush_m),
                "black_suv": _number(instant.plastic_crush_m * black_share),
                "yellow_sports_car": _number(instant.plastic_crush_m * (1.0 - black_share)),
            },
            "normal_force_n": _number(instant.normal_force_n),
            "normal_impulse_this_frame_ns": _number(max(instant.normal_impulse_ns - prior_impulse, 0.0)),
            "normal_impulse_accum_ns": _number(instant.normal_impulse_ns),
            "plastic_work_proxy_j": _number(instant.dissipated_j),
        },
    }


def export(result: Result) -> dict[str, Any]:
    black, yellow, black_initial, yellow_initial, contact_model = build_case()
    frames = []
    prior_impulse = 0.0
    for index, instant in enumerate(result.samples):
        frames.append(_frame_payload(index, instant, black, yellow, prior_impulse))
        prior_impulse = instant.normal_impulse_ns
    active_frames = [frame["frame"] for frame in frames if frame["contact"]["active"]]
    peak = max(result.samples, key=lambda value: value.normal_force_n)
    begin_events = [event for event in result.events if event["type"] == "contact_begin"]
    end_events = [event for event in result.events if event["type"] == "contact_end"]
    intervals = []
    pending = None
    for event in result.events:
        if event["type"] == "contact_begin":
            pending = float(event["time_s"])
        elif event["type"] == "contact_end" and pending is not None:
            intervals.append({"begin_s": _number(pending), "end_s": _number(float(event["time_s"]))})
            pending = None
    summary = {
        "first_contact_time_s": _number(float(begin_events[0]["time_s"])) if begin_events else None,
        "first_contact_local_frame_nearest": round(float(begin_events[0]["time_s"]) * FPS) if begin_events else None,
        "first_contact_main_frame_nearest": MAIN_FRAME_OFFSET + round(float(begin_events[0]["time_s"]) * FPS) if begin_events else None,
        "separation_time_s": _number(float(end_events[-1]["time_s"])) if end_events else None,
        "active_sample_frames": active_frames,
        "contact_intervals_substep": intervals,
        "peak_force_n": _number(peak.normal_force_n),
        "peak_force_time_s_sampled": _number(peak.time_s),
        "max_penetration_m": _number(max(value.penetration_m for value in result.samples)),
        "permanent_crush_total_m": _number(result.samples[-1].plastic_crush_m),
        "normal_impulse_ns": _number(result.samples[-1].normal_impulse_ns),
        "yellow_final_forward_lead_m": _number(result.samples[-1].yellow.position_m[1] - result.samples[-1].black.position_m[1]),
        "final_lateral_centre_separation_m": _number(result.samples[-1].yellow.position_m[0] - result.samples[-1].black.position_m[0]),
        "yellow_lateral_range_m": [_number(min(value.yellow.position_m[0] for value in result.samples)), _number(max(value.yellow.position_m[0] for value in result.samples))],
        "minimum_yellow_minus_black_x_m": _number(min(value.yellow.position_m[0] - value.black.position_m[0] for value in result.samples)),
        "max_body_overlap_m": _number(max(value.penetration_m for value in result.samples)),
        "yellow_final_longitudinal_speed_mps": _number((rotation(result.samples[-1].yellow.yaw_rad).T @ result.samples[-1].yellow.velocity_mps)[1]),
        "black_final_longitudinal_speed_mps": _number((rotation(result.samples[-1].black.yaw_rad).T @ result.samples[-1].black.velocity_mps)[1]),
    }
    payload = {
        "schema": "shot-087-planar-contact-v1",
        "units": {"distance": "m", "time": "s", "angle": "rad", "force": "N", "impulse": "N*s"},
        "coordinates": {
            "world": "+X image-right, +Y initial vehicle-forward",
            "body": "+x vehicle-right, +y vehicle-forward",
            "yaw": "positive counter-clockwise in the world XY plane; from +Y it turns the nose toward -X",
        },
        "timing": {
            "fps": FPS,
            "frame_count": FRAMES,
            "media_duration_s": _number(FRAMES / FPS),
            "last_sample_time_s": _number((FRAMES - 1) / FPS),
            "main_timeline_frame_offset": MAIN_FRAME_OFFSET,
        },
        "model": {
            "integration": "symplectic Euler",
            "integration_step_s": result.integration_step_s,
            "tyres": "per-axle linear slip-angle force with friction saturation, split equally to four wheels",
            "contact": "two oriented convex body outlines tested by SAT, with the clipped face point feeding a series bilinear elastoplastic crush member and closing-speed damper",
            "contact_parameters": {
                "series_stiffness_npm": contact_model.series_stiffness_npm,
                "yield_force_n": contact_model.yield_force_n,
                "hardening_npm": contact_model.hardening_npm,
                "damping_nsmpm": contact_model.damping_nsmpm,
            },
            "vehicle_parameters": {
                black.name: {"mass_kg": black.mass_kg, "yaw_inertia_kgm2": black.yaw_inertia_kgm2, "contact_anchor_local_m": black.contact_anchor_local_m},
                yellow.name: {"mass_kg": yellow.mass_kg, "yaw_inertia_kgm2": yellow.yaw_inertia_kgm2, "contact_anchor_local_m": yellow.contact_anchor_local_m},
            },
            "initial_state": {
                black.name: {"position_m": _vec(black_initial.position_m), "velocity_mps": _vec(black_initial.velocity_mps)},
                yellow.name: {"position_m": _vec(yellow_initial.position_m), "velocity_mps": _vec(yellow_initial.velocity_mps)},
            },
        },
        "events_substep_resolution": result.events,
        "summary": summary,
        "frames": frames,
    }
    OUTPUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    digest = hashlib.sha256(OUTPUT.read_bytes()).hexdigest()
    summary["output_sha256"] = digest
    SUMMARY.write_text(json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return payload


def validate(payload: dict[str, Any]) -> None:
    frames = payload["frames"]
    summary = payload["summary"]
    assert len(frames) == FRAMES
    assert 20 <= summary["first_contact_local_frame_nearest"] <= 29
    assert summary["separation_time_s"] is not None
    assert summary["peak_force_n"] > 4_000.0
    assert summary["permanent_crush_total_m"] > 0.001
    assert 3.0 <= summary["final_lateral_centre_separation_m"] <= 5.0
    assert 0.0 <= summary["yellow_lateral_range_m"][0] <= summary["yellow_lateral_range_m"][1] < 2.0
    assert summary["minimum_yellow_minus_black_x_m"] > 1.5
    assert summary["max_body_overlap_m"] < 0.03
    assert all(math.isfinite(value["vehicles"]["black_square_suv"]["yaw_rad"]) for value in frames)


if __name__ == "__main__":
    result = solve()
    payload = export(result)
    validate(payload)
    print(json.dumps(payload["summary"], ensure_ascii=False, indent=2))

