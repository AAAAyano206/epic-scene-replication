#!/usr/bin/env python3
"""Compile auditable event, plastic-history, and appearance-freeze controls.

The output is a production control signal for a video generator.  It preserves
the distinction between measured/replayed state and authoring rules.  In
particular, none of the normalized channels is a force or material parameter.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import numpy as np


HERE = Path(__file__).resolve().parent
FOUNDRY = HERE.parent
ROOT = FOUNDRY.parents[1]
KEELSON = ROOT / "research/2026-12-22-keelson"
RSI = ROOT / "research/2026-12-22-rsi/g1"
G10 = FOUNDRY / "g10"
PARTS = ("roof_rail", "rear_pillar", "rear_panel", "old_side_damage",
         "roof_road_edge", "wheel_arch")
EVENTS = ("side_impact", "curb_snag", "roof_support")
FRAMES = 96


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def normalise(values: np.ndarray) -> np.ndarray:
    values = np.asarray(values, dtype=np.float64)
    peak = float(np.max(values))
    return (values / peak if peak > 0 else np.zeros_like(values)).astype("f4")


def compile_controls(disabled: frozenset[str] = frozenset()) -> dict[str, np.ndarray]:
    phase = np.genfromtxt(KEELSON / "evidence/phase.csv", delimiter=",", names=True)
    physical = np.genfromtxt(KEELSON / "physics/control.csv", delimiter=",", names=True,
                             dtype=None, encoding="utf8")
    state = np.genfromtxt(KEELSON / "physics/state.csv", delimiter=",", names=True)
    load_feedback = np.genfromtxt(RSI / "inputs/load/control.csv", delimiter=",", names=True)
    motion_phase = np.genfromtxt(G10 / "programs/phase.csv", delimiter=",", names=True)

    if not (len(phase) == len(load_feedback) == len(motion_phase) == FRAMES):
        raise RuntimeError("expected 96-frame phase, load, and G10 clock inputs")
    if not np.array_equal(phase["tick"].astype(int), np.arange(FRAMES) * 5):
        raise RuntimeError("Keelson phase is not the expected 120 Hz / 24 fps sampling")
    if not np.array_equal(load_feedback["tick"].astype(int), phase["tick"].astype(int)):
        raise RuntimeError("G1 load feedback does not share the physical timeline")
    if not np.array_equal(motion_phase["frame"].astype(int), np.arange(FRAMES)):
        raise RuntimeError("G10 clock does not contain frames 0..95")

    ticks = phase["tick"].astype(int)
    side_history = physical["side_damage_history_m"][ticks].astype("f8")
    roof_history = physical["roof_damage_history_m"][ticks].astype("f8")

    # The side-impact impulse is the positive increment of the published,
    # irreversible side-damage history.  It is a deformation-event proxy.
    side_increment = np.maximum(np.diff(side_history, prepend=side_history[0]), 0.0)
    side_event = normalise(side_increment)

    # The curb/bollard event has no separate contact-force channel in the
    # archived solve.  Isolate the positive roll acceleration after the side
    # history has settled.  This preserves the documented event order without
    # inventing a force magnitude or permanent curb damage.
    roll = np.deg2rad(phase["roll_deg"].astype("f8"))
    roll_acceleration = np.maximum(np.gradient(np.gradient(roll)), 0.0)
    settled_frame = int(np.flatnonzero(side_history >= side_history.max() - 1e-9)[0])
    curb_window = (np.arange(FRAMES) >= settled_frame + 1) & (np.arange(FRAMES) <= 22)
    curb_event = normalise(roll_acceleration * curb_window)

    # G1's bounded support-feedback load is the roof-support proxy.  The
    # cumulative plastic channel comes from Keelson's contact-gated history.
    roof_event = np.clip(load_feedback["load_index"], 0.0, 1.0).astype("f4")
    side_plastic = normalise(side_history)
    roof_plastic = normalise(roof_history)

    if "side_impact" in disabled:
        side_event[:] = 0.0
        side_plastic[:] = 0.0
    if "curb_snag" in disabled:
        curb_event[:] = 0.0
    if "roof_support" in disabled:
        roof_event[:] = 0.0
        roof_plastic[:] = 0.0

    event = np.stack((side_event, curb_event, roof_event), axis=1).astype("f4")

    # Rows are parts, columns are event channels.  Coefficients express an
    # authoring scope, not a stiffness matrix.  Curb snag has no plastic term
    # because the current solve does not isolate permanent curb damage.
    load_scope = np.array([
        [0.00, 0.18, 1.00],  # roof rail
        [0.14, 0.32, 0.82],  # rear pillar
        [0.62, 0.08, 0.22],  # rear panel
        [1.00, 0.00, 0.00],  # existing left-side damage
        [0.00, 0.12, 1.00],  # roof-road contact edge
        [0.28, 1.00, 0.08],  # wheel arch / snag region
    ], dtype="f4")
    load = np.clip(event @ load_scope.T, 0.0, 1.0).astype("f4")

    plastic = np.zeros((FRAMES, len(PARTS)), dtype="f4")
    plastic[:, 0] = roof_plastic
    plastic[:, 1] = np.maximum(0.22 * side_plastic, 0.78 * roof_plastic)
    plastic[:, 2] = 0.62 * side_plastic
    plastic[:, 3] = side_plastic
    plastic[:, 4] = roof_plastic
    plastic[:, 5] = 0.32 * side_plastic

    # Freeze is an appearance-history instruction.  It freezes the already
    # formed local damage only when its plastic value is no longer increasing.
    # It never freezes pose, camera, optical flow, wheel spin, or rigid motion.
    increments = np.maximum(np.diff(plastic, axis=0, prepend=plastic[:1]), 0.0)
    freeze = ((plastic > 1e-6) & (increments <= 1e-7)).astype("f4")

    return {
        "load": load,
        "plastic": plastic,
        "freeze": freeze,
        "event": event,
        "side_history_m": side_history.astype("f4"),
        "roof_history_m": roof_history.astype("f4"),
        "roll_acceleration_proxy": roll_acceleration.astype("f4"),
        "g10_source_time": motion_phase["light_guide_index"].astype("f4"),
    }


def write_csv(path: Path, arrays: dict[str, np.ndarray]) -> None:
    with path.open("w", newline="") as stream:
        fields = ["frame", "tick", *EVENTS]
        for channel in ("load", "plastic", "freeze"):
            fields.extend(f"{channel}_{part}" for part in PARTS)
        writer = csv.DictWriter(stream, fields, lineterminator="\n")
        writer.writeheader()
        for frame in range(FRAMES):
            row: dict[str, object] = {"frame": frame, "tick": frame * 5}
            row.update({name: f"{arrays['event'][frame, i]:.7f}"
                        for i, name in enumerate(EVENTS)})
            for channel in ("load", "plastic", "freeze"):
                row.update({f"{channel}_{part}": f"{arrays[channel][frame, i]:.7f}"
                            for i, part in enumerate(PARTS)})
            writer.writerow(row)


def first_last(values: np.ndarray, threshold: float = 1e-6) -> list[int] | None:
    index = np.flatnonzero(values > threshold)
    return None if len(index) == 0 else [int(index[0]), int(index[-1])]


def main() -> None:
    programs = HERE / "programs"
    evidence = HERE / "evidence"
    programs.mkdir(parents=True, exist_ok=True)
    evidence.mkdir(parents=True, exist_ok=True)
    result = compile_controls()

    np.savez_compressed(programs / "history.npz", **result)
    write_csv(evidence / "history.csv", result)

    counterfactual: dict[str, object] = {}
    for name in EVENTS:
        alternative = compile_controls(frozenset((name,)))
        changed = {
            channel: np.flatnonzero(np.any(np.abs(result[channel] - alternative[channel]) > 1e-7,
                                           axis=1)).astype(int).tolist()
            for channel in ("load", "plastic", "freeze")
        }
        counterfactual[name] = {
            "changed_frames": {key: [int(value[0]), int(value[-1])] if value else None
                               for key, value in changed.items()},
            "changed_frame_count": {key: len(value) for key, value in changed.items()},
            "changed_parts": {
                channel: [PARTS[i] for i in np.flatnonzero(np.any(
                    np.abs(result[channel] - alternative[channel]) > 1e-7, axis=0))]
                for channel in ("load", "plastic", "freeze")
            },
        }

    side = result["plastic"][:, 3]
    side_growth = np.maximum(np.diff(side, prepend=side[0]), 0.0)
    side_end = int(np.flatnonzero(side_growth > 1e-7)[-1])
    roof = result["plastic"][:, 4]
    roof_growth = np.maximum(np.diff(roof, prepend=roof[0]), 0.0)
    roof_end = int(np.flatnonzero(roof_growth > 1e-7)[-1])
    checks = {
        "shape": {key: list(result[key].shape) for key in ("load", "plastic", "freeze")},
        "finite": all(np.isfinite(result[key]).all() for key in ("load", "plastic", "freeze")),
        "bounded_0_1": all(float(result[key].min()) >= 0.0 and float(result[key].max()) <= 1.0
                           for key in ("load", "plastic", "freeze")),
        "plastic_monotone": bool(np.all(np.diff(result["plastic"], axis=0) >= -1e-7)),
        "old_side_last_growth_frame": side_end,
        "old_side_range_after_growth": float(np.ptp(side[side_end:])),
        "old_side_frozen_after_growth": bool(np.all(result["freeze"][side_end + 1:, 3] == 1)),
        "roof_last_growth_frame": roof_end,
        "roof_range_after_growth": float(np.ptp(roof[roof_end:])),
        "motion_not_in_interface": True,
    }
    assert checks["shape"] == {key: [96, 6] for key in ("load", "plastic", "freeze")}
    assert checks["finite"] and checks["bounded_0_1"] and checks["plastic_monotone"]
    assert checks["old_side_range_after_growth"] == 0.0
    assert checks["old_side_frozen_after_growth"]
    assert checks["roof_range_after_growth"] == 0.0
    assert counterfactual["curb_snag"]["changed_parts"]["plastic"] == []

    sources = [
        KEELSON / "physics/control.csv", KEELSON / "physics/state.csv",
        KEELSON / "evidence/phase.csv", RSI / "inputs/load/control.csv",
        G10 / "programs/phase.csv",
    ]
    report = {
        "schema": "foundry-g13-event-history-v1",
        "parts": list(PARTS),
        "events": list(EVENTS),
        "event_windows": {EVENTS[i]: first_last(result["event"][:, i])
                          for i in range(len(EVENTS))},
        "checks": checks,
        "counterfactual": counterfactual,
        "sources": {str(path.relative_to(ROOT)): digest(path) for path in sources},
        "limits": [
            "load is a normalized generation proxy, not force or stress",
            "curb snag timing is isolated from positive roll acceleration after side damage settles",
            "curb snag has no permanent-plastic channel because the solve does not isolate one",
            "freeze preserves local damage appearance only; it does not freeze motion",
            "six part scopes are authoring groups and do not replace a finite-element material model",
        ],
    }
    (programs / "history.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    (evidence / "history-check.json").write_text(
        json.dumps({"checks": checks, "counterfactual": counterfactual},
                   ensure_ascii=False, indent=2) + "\n"
    )
    print(json.dumps({"events": report["event_windows"], **checks}, ensure_ascii=False))


if __name__ == "__main__":
    main()
