#!/usr/bin/env python3
"""Reduce the 120 Hz contact history to persistent outer-panel damage controls.

The motion and load paths remain owned by physics/motion.npz.  This model adds
only thin sheet deformation to the rendered skin.  Values are metres.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
FRAMES = 2150
FPS = 120


def sha256(path: Path) -> str:
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def smoothstep(value: np.ndarray, low: float, high: float) -> np.ndarray:
    value = np.clip((value - low) / (high - low), 0.0, 1.0)
    return value * value * (3.0 - 2.0 * value)


def build() -> dict[str, object]:
    motion_path = ROOT / "physics" / "motion.npz"
    with np.load(motion_path, allow_pickle=False) as source:
        motion = {key: source[key] for key in source.files}

    assert len(motion["pos"]) == FRAMES
    local_point = np.einsum(
        "fij,fj->fi",
        motion["rot"][:, 0].transpose(0, 2, 1),
        motion["contact_point"][:, 0] - motion["pos"][:, 0],
    )
    local_force = np.einsum(
        "fij,fj->fi",
        motion["rot"][:, 0].transpose(0, 2, 1),
        motion["contact_force"][:, 0],
    )
    force = np.linalg.norm(local_force, axis=1)
    active = motion["contact_kind"][:, 0] > 0

    # Film-model assumptions.  The public Mercedes material range constrains
    # yield stress.  Exact W463 outer-skin gauges and stamping hardening were
    # not available, so these values must never be presented as OEM data.
    outer_gauge_m = 0.0009
    aperture_gauge_m = 0.0015
    yield_stress_pa = 3.0e8
    fold_band_m = 0.10
    outer_yield_n = outer_gauge_m * fold_band_m * yield_stress_pa
    aperture_yield_n = aperture_gauge_m * fold_band_m * yield_stress_pa

    def plastic(zone: np.ndarray, threshold: float, compliance: float) -> np.ndarray:
        excess = np.maximum(force - threshold, 0.0) * zone * active
        # An impulse-like update at 120 Hz followed by an irreversible maximum.
        trial = excess * compliance / FPS
        return np.maximum.accumulate(trial)

    right_front = (
        smoothstep(local_point[:, 0], 0.72, 0.98)
        * smoothstep(local_point[:, 1], 1.05, 1.42)
        * (1.0 - smoothstep(local_point[:, 1], 2.20, 2.38))
        * (1.0 - smoothstep(local_point[:, 2], 0.45, 0.85))
    )
    right_door = (
        smoothstep(local_point[:, 0], 0.74, 0.98)
        * smoothstep(local_point[:, 1], -1.55, -1.20)
        * (1.0 - smoothstep(local_point[:, 1], 1.55, 1.95))
        * smoothstep(local_point[:, 2], 0.02, 0.12)
        * (1.0 - smoothstep(local_point[:, 2], 1.62, 1.86))
    )
    roof = (
        smoothstep(local_point[:, 2], 1.50, 1.72)
        * smoothstep(np.abs(local_point[:, 0]), 0.62, 0.83)
    )
    left_aperture = (
        smoothstep(-local_point[:, 0], 0.70, 0.90)
        * smoothstep(local_point[:, 2], 1.46, 1.72)
    )

    front_crush = np.minimum(0.074, plastic(right_front, outer_yield_n, 1.45e-4))
    door_crush = np.minimum(0.096, plastic(right_door, outer_yield_n, 1.65e-4))
    roof_load = np.minimum(0.118, plastic(roof, outer_yield_n * 0.72, 2.60e-4))
    left_header = np.minimum(0.071, plastic(left_aperture, aperture_yield_n * 0.58, 1.95e-4))

    cage = motion["cage_plastic_local"].reshape(FRAMES, 5, 9, 5, 3)
    cage_vertical = np.maximum.accumulate(np.maximum(0.0, -cage[..., 2]).max(axis=(1, 2, 3)))
    cage_inward = np.maximum.accumulate(np.abs(cage[..., 0]).max(axis=(1, 2, 3)))
    cage_vertical[cage_vertical < 1.0e-5] = 0.0
    cage_inward[cage_inward < 1.0e-5] = 0.0
    roof_crush = np.maximum(roof_load, np.clip(cage_vertical * 0.47, 0.0, 0.118))
    aperture_skew = np.maximum(left_header, np.clip(cage_inward * 0.72, 0.0, 0.071))

    # The shader consumes two vec4 controls.  All amplitudes are persistent.
    a = np.column_stack((front_crush, door_crush, roof_crush, aperture_skew)).astype("f4")
    b = np.column_stack(
        (
            np.clip((front_crush + door_crush) / 0.12, 0.0, 1.0),
            np.clip(cage_vertical / 0.224, 0.0, 1.0),
            np.clip(cage_inward / 0.084, 0.0, 1.0),
            np.clip(motion["cage_damage"].max(axis=1), 0.0, 1.0),
        )
    ).astype("f4")
    assert np.all(np.diff(a, axis=0) >= -1.0e-7)
    assert np.isfinite(a).all() and np.isfinite(b).all()
    assert a[:, 2].max() >= 0.095 and a[:, 3].max() >= 0.055
    assert a[:100].max() == 0.0

    output = HERE / "metal-state.npz"
    np.savez_compressed(output, metal_a=a, metal_b=b, fps=FPS, frames=FRAMES)
    events = {}
    for name, column in zip(("front_corner", "door_skin", "roof_skin", "aperture"), a.T):
        changed = np.flatnonzero(np.diff(column, prepend=0.0) > 1.0e-6)
        events[name] = {
            "first_sample": int(changed[0]) if len(changed) else None,
            "last_sample": int(changed[-1]) if len(changed) else None,
            "maximum_m": float(column.max()),
        }
    report = {
        "schema": "slipstream16-thin-sheet-v1",
        "motion_sha256": sha256(motion_path),
        "output_sha256": sha256(output),
        "frames": FRAMES,
        "fps": FPS,
        "events": events,
        "assumptions": {
            "outer_skin_gauge_m": outer_gauge_m,
            "aperture_reinforcement_gauge_m": aperture_gauge_m,
            "yield_stress_pa": yield_stress_pa,
            "effective_fold_band_m": fold_band_m,
            "outer_membrane_yield_n": outer_yield_n,
            "aperture_membrane_yield_n": aperture_yield_n,
        },
        "scope": "rendered outer sheet only; no feedback into the locked V15 rigid-body trajectory",
    }
    (HERE / "validation.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


if __name__ == "__main__":
    print(json.dumps(build(), indent=2))
