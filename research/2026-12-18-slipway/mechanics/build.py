#!/usr/bin/env python3
"""Build the render-facing mechanics cache for the continuous final impact.

The input is the accepted 120 Hz rigid-body solve.  This pass does not alter
its two impact times.  It packages the already coupled rope forces, solves a
compliant tyre contact patch for each visible wheel, and extracts the reduced
body-in-white beam solve for the two struck police cars.  Every array is keyed
to the same absolute 120 Hz frame so Blender can sample it without retiming.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
from typing import Any

import numpy as np


SCHEMA = "slipway-mechanics-v1"
HZ = 120
START_S = 51.0
END_S = 64.0
TYRE_RADIUS_M = 0.36
MAX_TYRE_COMPRESSION_M = 0.115
TYRE_STIFFNESS_N_M = 210_000.0
TYRE_DAMPING_NS_M = 4_800.0
CABLE_NODES = 25
CABLE_REST_M = 5.30

HITCHES = (
    (0, (-0.67, -2.88, 0.55), 2, (1.22, 1.53, 0.55)),
    (1, (0.67, -2.88, 0.55), 2, (-1.22, 1.53, 0.55)),
)
WHEELS = ((-0.80, -1.46, 0.34), (0.80, -1.46, 0.34),
          (-0.80, 1.46, 0.34), (0.80, 1.46, 0.34))
VISIBLE_VEHICLES = (0, 1, 11, 12)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _rotation(state: np.ndarray) -> np.ndarray:
    """Return Rz(yaw) @ Rx(pitch) @ Ry(roll), matching the fleet exporter."""
    yaw, pitch, roll = state[..., 3], state[..., 4], state[..., 5]
    cy, sy = np.cos(yaw), np.sin(yaw)
    cp, sp = np.cos(pitch), np.sin(pitch)
    cr, sr = np.cos(roll), np.sin(roll)
    result = np.empty(state.shape[:2] + (3, 3), dtype=np.float64)
    result[..., 0, 0] = cy * cr - sy * sp * sr
    result[..., 0, 1] = -sy * cp
    result[..., 0, 2] = cy * sr + sy * sp * cr
    result[..., 1, 0] = sy * cr + cy * sp * sr
    result[..., 1, 1] = cy * cp
    result[..., 1, 2] = sy * sr - cy * sp * cr
    result[..., 2, 0] = -cp * sr
    result[..., 2, 1] = sp
    result[..., 2, 2] = cr * cp
    return result


def _point(state: np.ndarray, rotation: np.ndarray, body: int, local: tuple[float, ...]) -> np.ndarray:
    return state[:, body, :3] + np.einsum("tij,j->ti", rotation[:, body], np.asarray(local))


def _cables(state: np.ndarray, rotation: np.ndarray, tension: np.ndarray,
            rope_distance: np.ndarray) -> dict[str, np.ndarray]:
    nodes = np.empty((len(state), 2, CABLE_NODES, 3), dtype=np.float32)
    endpoint_force = np.empty((len(state), 2, 2, 3), dtype=np.float32)
    strain = np.maximum(rope_distance / CABLE_REST_M - 1.0, 0.0)
    alpha = np.linspace(0.0, 1.0, CABLE_NODES, dtype=np.float64)
    envelope = 4.0 * alpha * (1.0 - alpha)
    for cable, (tow_body, tow_local, vault_body, vault_local) in enumerate(HITCHES):
        tow = _point(state, rotation, tow_body, tow_local)
        vault = _point(state, rotation, vault_body, vault_local)
        vector = tow - vault
        length = np.linalg.norm(vector, axis=1)
        axis = vector / np.maximum(length[:, None], 1.0e-9)
        # Slack is represented as a smooth gravity sag.  Taut frames remain
        # very nearly straight, while the end points stay exact by construction.
        slack = np.sqrt(np.maximum(CABLE_REST_M * CABLE_REST_M - length * length, 0.0))
        sag = np.clip(0.45 * slack, 0.0, 0.72)
        curve = vault[:, None, :] * (1.0 - alpha[None, :, None])
        curve += tow[:, None, :] * alpha[None, :, None]
        curve[:, :, 2] -= sag[:, None] * envelope[None, :]
        nodes[:, cable] = curve.astype(np.float32)
        force = axis * tension[:, cable, None]
        endpoint_force[:, cable, 0] = force.astype(np.float32)
        endpoint_force[:, cable, 1] = (-force).astype(np.float32)
    return {
        "cable_nodes_world": nodes,
        "cable_tension_n": tension.astype(np.float32),
        "cable_strain": strain.astype(np.float32),
        "cable_endpoint_force_world": endpoint_force,
    }


def _tyres(state: np.ndarray, rotation: np.ndarray) -> dict[str, np.ndarray]:
    frames = len(state)
    centre = np.empty((frames, len(VISIBLE_VEHICLES), 4, 3), dtype=np.float32)
    compression = np.empty((frames, len(VISIBLE_VEHICLES), 4), dtype=np.float32)
    load = np.empty_like(compression)
    patch = np.empty_like(compression)
    spin = np.empty_like(compression)
    steer = np.empty_like(compression)
    for slot, body in enumerate(VISIBLE_VEHICLES):
        for wheel, local in enumerate(WHEELS):
            wheel_centre = _point(state, rotation, body, local)
            centre[:, slot, wheel] = wheel_centre
            geometric = np.clip(TYRE_RADIUS_M - wheel_centre[:, 2], 0.0, MAX_TYRE_COMPRESSION_M)
            rate = np.gradient(geometric, 1.0 / HZ, edge_order=1)
            normal = np.maximum(0.0, TYRE_STIFFNESS_N_M * geometric + TYRE_DAMPING_NS_M * rate)
            compression[:, slot, wheel] = geometric
            load[:, slot, wheel] = normal
            patch[:, slot, wheel] = np.sqrt(np.maximum(
                2.0 * TYRE_RADIUS_M * geometric - geometric * geometric, 0.0
            ))
            spin[:, slot, wheel] = state[:, body, 6] / TYRE_RADIUS_M
            steer[:, slot, wheel] = state[:, body, 7] if wheel >= 2 else 0.0
    return {
        "tyre_centre_world": centre,
        "tyre_compression_m": compression,
        "tyre_normal_load_n": load,
        "tyre_contact_half_length_m": patch,
        "tyre_spin_rad": spin,
        "tyre_steer_rad": steer,
    }


def _load_structure(cache_path: Path, start: int, stop: int) -> dict[str, np.ndarray]:
    with np.load(cache_path, allow_pickle=False) as data:
        names = [str(value) for value in data["vehicle_names"]]
        slots = np.asarray([names.index("police8"), names.index("police9")])
        return {
            "structure_vehicle_names": np.asarray(("police8", "police9"), dtype="U8"),
            "structure_rest_local": data["cage_rest"].astype(np.float32),
            "structure_edges": data["cage_edges"].astype(np.int32),
            "structure_member_kind": data["member_kind"].astype(np.uint8),
            "structure_displacement_local": data["node_displacement"][start:stop, slots].astype(np.float32),
            "structure_node_damage": data["node_damage"][start:stop, slots].astype(np.uint8),
            "structure_member_yield": data["member_yield"][slots].astype(np.float32),
            "structure_member_break_frame_absolute": data["member_break_frame"][slots].astype(np.int32),
            "glass_pane_names": data["pane_names"],
            "glass_fracture_frame_absolute": data["fracture_frame"][slots].astype(np.int32),
            "glass_fracture_impulse_ns": data["fracture_impulse"][slots].astype(np.float32),
            "glass_fracture_point_local": data["fracture_point_local"][slots].astype(np.float32),
        }


def build(state_path: Path, events_path: Path, structure_path: Path, output_path: Path) -> dict[str, Any]:
    events = json.loads(events_path.read_text())
    if isinstance(events, dict):
        events = events.get("events", [])
    impacts = [
        event for event in events
        if event.get("a") == "vault" and event.get("b") in {"police8", "police9"}
        and START_S <= float(event.get("t", -1.0)) <= END_S
    ]
    if {event["b"] for event in impacts} != {"police8", "police9"}:
        raise ValueError("input does not contain both final vault-to-police impacts")
    with np.load(state_path, allow_pickle=False) as source:
        full_state = source["state"].astype(np.float64)
        full_tension = source["tension"].astype(np.float64)
        full_distance = source["rope_distance"].astype(np.float64)
        names = source["names"]
        hz = int(source["hz"])
    if hz != HZ or full_state.shape != (7681, 13, 11):
        raise ValueError(f"expected (7681, 13, 11) at 120 Hz, received {full_state.shape} at {hz} Hz")
    start, stop = round(START_S * HZ), round(END_S * HZ) + 1
    state = full_state[start:stop]
    tension = full_tension[start:stop]
    distance = full_distance[start:stop]
    rotation = _rotation(state)
    payload: dict[str, np.ndarray] = {
        "schema": np.asarray(SCHEMA),
        "hz": np.int32(HZ),
        "absolute_start_frame_120hz": np.int32(start),
        "absolute_stop_frame_120hz_inclusive": np.int32(stop - 1),
        "vehicle_names": names,
        "visible_vehicle_indices": np.asarray(VISIBLE_VEHICLES, dtype=np.int32),
        "visible_vehicle_names": names[np.asarray(VISIBLE_VEHICLES)],
        "body_state": state.astype(np.float32),
        "body_rotation_world": rotation.astype(np.float32),
        "source_state_sha256": np.asarray(_sha256(state_path)),
        "source_events_sha256": np.asarray(_sha256(events_path)),
        "source_structure_sha256": np.asarray(_sha256(structure_path)),
        "impact_time_s": np.asarray([float(event["t"]) for event in impacts], dtype=np.float32),
        "impact_impulse_ns": np.asarray([float(event["impulse"]) for event in impacts], dtype=np.float32),
        "impact_vehicle_names": np.asarray([event["b"] for event in impacts], dtype="U8"),
    }
    payload.update(_cables(state, rotation, tension, distance))
    payload.update(_tyres(state, rotation))
    payload.update(_load_structure(structure_path, start, stop))
    output_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(output_path, **payload)
    return {
        "schema": SCHEMA,
        "frames": len(state),
        "hz": HZ,
        "window_s": [START_S, END_S],
        "output": str(output_path),
        "bytes": output_path.stat().st_size,
        "impact_time_s": [float(event["t"]) for event in impacts],
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--state", type=Path, required=True)
    parser.add_argument("--events", type=Path, required=True)
    parser.add_argument("--structure", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    print(json.dumps(build(args.state, args.events, args.structure, args.output), ensure_ascii=False, indent=2))
