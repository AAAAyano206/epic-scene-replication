#!/usr/bin/env python3
"""Validate the Slipway mechanics cache and publish renderer-facing metrics."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def validate(cache: Path, output: Path) -> dict:
    with np.load(cache, allow_pickle=False) as data:
        values = {name: data[name] for name in data.files}
    force = values["cable_endpoint_force_world"].astype(float)
    force_residual = np.linalg.norm(force[:, :, 0] + force[:, :, 1], axis=-1)
    compression = values["tyre_compression_m"].astype(float)
    load = values["tyre_normal_load_n"].astype(float)
    displacement = values["structure_displacement_local"].astype(float)
    damage = values["structure_node_damage"].astype(float) / 255.0
    broken = values["structure_member_break_frame_absolute"]
    yielded = values["structure_member_yield"].astype(float)
    tension = values["cable_tension_n"].astype(float)
    finite = all(np.isfinite(value).all() for value in values.values() if value.dtype.kind in "f")
    checks = {
        "schema_and_13s_native_120hz": str(values["schema"]) == "slipway-mechanics-v1"
        and int(values["hz"]) == 120 and values["body_state"].shape == (1561, 13, 11),
        "all_float_arrays_are_finite": bool(finite),
        "cable_endpoint_forces_are_equal_and_opposite": float(force_residual.max()) <= 0.02,
        "both_cables_reach_measured_tension": bool(np.all(tension.max(axis=0) > 20_000.0)),
        "two_original_impact_times_are_preserved": np.allclose(
            values["impact_time_s"], (56.5333, 58.9042), atol=0.0001
        ),
        "tyre_compression_is_bounded": float(compression.min()) >= 0.0
        and float(compression.max()) <= 0.11501,
        "tyre_load_is_nonnegative": float(load.min()) >= 0.0,
        "both_struck_structures_deform": bool(np.all(np.linalg.norm(displacement, axis=-1).max(axis=(0, 2)) > 0.025)),
        "both_struck_structures_retain_damage": bool(np.all(damage[-1].max(axis=1) > 0.10)),
        "beam_yield_or_break_is_recorded": bool(np.any(yielded > 0.0) or np.any(broken >= 0)),
    }
    metrics = {
        "frames": int(values["body_state"].shape[0]),
        "cable_peak_tension_n": [round(float(v), 2) for v in tension.max(axis=0)],
        "cable_maximum_strain": [round(float(v), 6) for v in values["cable_strain"].max(axis=0)],
        "cable_force_pair_maximum_residual_n": round(float(force_residual.max()), 8),
        "impact_time_s": [round(float(v), 4) for v in values["impact_time_s"]],
        "impact_impulse_ns": [round(float(v), 2) for v in values["impact_impulse_ns"]],
        "tyre_maximum_compression_m": round(float(compression.max()), 6),
        "tyre_peak_normal_load_n": round(float(load.max()), 2),
        "structure_maximum_displacement_m": [
            round(float(v), 6) for v in np.linalg.norm(displacement, axis=-1).max(axis=(0, 2))
        ],
        "structure_final_damaged_nodes": [int(v) for v in (damage[-1] > 0.10).sum(axis=1)],
        "structure_broken_member_count": [int(v) for v in (broken >= 0).sum(axis=1)],
        "structure_yielded_member_count": [int(v) for v in (yielded > 0.0).sum(axis=1)],
    }
    result = {
        "passed": all(checks.values()),
        "checks": checks,
        "metrics": metrics,
        "artifact": {"path": str(cache), "sha256": _sha256(cache), "bytes": cache.stat().st_size},
        "limitations": [
            "Vehicle structure is a reduced 63-node beam lattice, not a homologated vehicle finite-element model.",
            "Tyre output is a compliant render/contact diagnostic driven by the accepted rigid-body pose; it does not replace the upstream trajectory.",
            "Cable endpoint forces come from the accepted bidirectional spring-damper solve. Cable curvature is a render reconstruction between those endpoints.",
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n")
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("cache", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    report = validate(args.cache, args.output)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["passed"] else 1)
