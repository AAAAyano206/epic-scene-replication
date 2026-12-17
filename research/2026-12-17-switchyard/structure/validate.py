#!/usr/bin/env python3
"""Validate the structural cache and emit compact render-facing evidence."""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cache", type=Path, default=HERE / "structure-cache.npz")
    parser.add_argument("--output", type=Path, default=HERE / "validation.json")
    return parser.parse_args()


def validate(path: Path) -> dict[str, object]:
    with np.load(path, allow_pickle=False) as data:
        schema = str(data["schema"])
        hz = int(data["source_hz"])
        frames = int(data["source_frames"])
        state_sha256 = str(data["source_state_sha256"])
        events_sha256 = str(data["source_events_sha256"])
        names = list(map(str, data["names"]))
        vehicle_names = list(map(str, data["vehicle_names"]))
        rest = np.asarray(data["cage_rest"])
        edges = np.asarray(data["cage_edges"])
        displacement = np.asarray(data["node_displacement"])
        damage = np.asarray(data["node_damage"])
        yielded = np.asarray(data["member_yield"])
        broken = np.asarray(data["member_break_frame"])
        fracture = np.asarray(data["fracture_frame"])
        fracture_impulse = np.asarray(data["fracture_impulse"])
        panes = list(map(str, data["pane_names"]))
    failures: list[str] = []
    if schema != "switchyard-structure-v2":
        failures.append(f"schema={schema}")
    if hz != 120:
        failures.append(f"source_hz={hz}")
    if len(names) != 13 or names[:3] != ["gold", "blue", "vault"]:
        failures.append("13车顺序或前三主体不兼容")
    if vehicle_names != [f"police{i}" for i in range(10)]:
        failures.append(f"警车顺序不兼容: {vehicle_names}")
    expected_shape = (frames, 10, len(rest), 3)
    if displacement.shape != expected_shape:
        failures.append(f"node_displacement={displacement.shape}, expected={expected_shape}")
    if damage.shape != expected_shape[:-1]:
        failures.append(f"node_damage={damage.shape}")
    if not np.isfinite(displacement).all():
        failures.append("形变缓存含 NaN/Inf")
    maximum = np.linalg.norm(displacement.astype(np.float32), axis=3).max(axis=(0, 2))
    if np.any(maximum > 0.521):
        failures.append("节点位移超过 0.52 m 安全边界")
    if np.any((fracture < -1) | (fracture >= frames)):
        failures.append("玻璃破裂帧越界")
    if edges.ndim != 2 or edges.shape[1] != 2 or np.any(edges < 0) or np.any(edges >= len(rest)):
        failures.append("格构边索引越界")
    vehicles = []
    for slot, name in enumerate(vehicle_names):
        pane_events = {
            panes[pane]: {"frame": int(frame), "time_s": round(int(frame) / hz, 4)}
            for pane, frame in enumerate(fracture[slot])
            if frame >= 0
        }
        vehicles.append(
            {
                "name": name,
                "maximum_displacement_m": round(float(maximum[slot]), 5),
                "final_displacement_m": round(
                    float(np.linalg.norm(displacement[-1, slot].astype(np.float32), axis=1).max()), 5
                ),
                "damaged_nodes": int(np.count_nonzero(damage[-1, slot])),
                "yielded_members": int(np.count_nonzero(yielded[slot] > 0.01)),
                "broken_members": int(np.count_nonzero(broken[slot] >= 0)),
                "fracture_events": pane_events,
                "released_panel_candidate": (
                    panes[int(np.argmax(fracture_impulse[slot]))]
                    if float(np.max(fracture_impulse[slot])) >= 14000.0 else None
                ),
            }
        )
    capped = [vehicle_names[index] for index in np.flatnonzero(maximum >= 0.519)]
    warnings = [f"{name} 触及乘员舱侵入硬限位，必须近景复核" for name in capped]
    return {
        "status": "pass" if not failures else "fail",
        "schema": schema,
        "source_hz": hz,
        "source_frames": frames,
        "source_state_sha256": state_sha256,
        "source_events_sha256": events_sha256,
        "fleet_names": names,
        "cage_nodes": int(len(rest)),
        "structural_members": int(len(edges)),
        "cache_file_bytes": path.stat().st_size,
        "resident_deformation_bytes": int(displacement.nbytes),
        "cap_contact_vehicles": capped,
        "warnings": warnings,
        "vehicles": vehicles,
        "failures": failures,
    }


if __name__ == "__main__":
    args = parse_args()
    result = validate(args.cache)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(result["status"] != "pass")
