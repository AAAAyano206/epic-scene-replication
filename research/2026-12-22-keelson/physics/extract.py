#!/usr/bin/env python3
"""Extract auditable 120 Hz contact and damage state from Bearing Refit.

The published state is measured from the stored deformed Taurus surface.  A
second file provides an explicitly derived, monotone control history for video
generation.  Keeping the two files separate avoids presenting a control rule
as a physical measurement.
"""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path
import sys

import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
BEARING = ROOT / "research/2026-12-22-bearing"
REFIT = BEARING / "refit"
CACHE = ROOT / ".runtime/bearing-refit"
SCRATCH = ROOT / ".runtime/keelson-physics-extract"
FRAMES = 480
FPS = 120.0
ROOF_REFERENCE_TICK = 176
SIDE_REFERENCE_TICK = 0
SIDE_SETTLED_TICK = 81
LAST_REFIT_TICK = 233
REJOIN_TICK = 234
CONTACT_THRESHOLD_M = 0.0067


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write_csv(path: Path, fields: list[str], rows: list[dict[str, object]]) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    sys.path.insert(0, str(BEARING / "dynamics"))
    import solve  # noqa: PLC0415

    spec = json.loads((REFIT / "solve.json").read_text())
    sources = {
        "surface": CACHE / "buckle-feedback.npz",
        "structure": CACHE / "structure-feedback.npz",
        "motion": REFIT / "motion.npz",
        "contact": REFIT / "contact-final.tsv",
        "abrasion": BEARING / "evidence/abrasion-refit.tsv",
    }
    for key in ("surface", "structure", "motion"):
        expected = spec[{"surface": "cache_sha256", "structure": "structure_sha256",
                         "motion": "motion_sha256"}[key]]
        actual = sha256(sources[key])
        if actual != expected:
            raise RuntimeError(f"{key} source hash does not match Refit report")

    field = np.load(sources["surface"], allow_pickle=False)["offset"].astype("f4")
    state = np.load(sources["structure"], allow_pickle=False)["state"]
    motion = np.load(sources["motion"], allow_pickle=False)
    position = motion["position_m"].astype("f8")
    speed = np.linalg.norm(np.gradient(position[:, :2], axis=0), axis=1) * FPS
    contact_table = np.loadtxt(sources["contact"], skiprows=1)
    if field.shape[0] < FRAMES or state.shape[0] < FRAMES:
        raise RuntimeError("Refit caches do not contain 480 frames")
    if contact_table.shape != (FRAMES, 6):
        raise RuntimeError(f"unexpected contact table shape {contact_table.shape}")
    if not np.array_equal(contact_table[:, 0].astype(int), np.arange(FRAMES)):
        raise RuntimeError("contact table is not a continuous 0..479 timeline")

    solve.RUNTIME = SCRATCH
    SCRATCH.mkdir(parents=True, exist_ok=True)
    shell = solve.Shell()
    world = solve.base_world()
    material = shell.vertices[:, 8].astype(int)
    # A lower rear-body audit region. It excludes the roof, and is used only to
    # test whether an area with no new contact continues changing.
    lower_rear = (
        (shell.vertices[:, 1] < -2.05)
        & (shell.vertices[:, 2] < 0.30)
        & np.isin(material, (0, 1))
    )
    if not (shell.left.any() and shell.top_paint.any() and lower_rear.any()):
        raise RuntimeError("one or more surface audit regions are empty")

    side_reference = None
    roof_reference = None
    rear_reference = None
    measured: list[dict[str, object]] = []
    rear_rows: list[dict[str, object]] = []
    try:
        for tick in range(FRAMES):
            panel = shell.evaluate(tick, field[tick], state[tick], world)
            if tick == SIDE_REFERENCE_TICK:
                side_reference = panel[shell.left].copy()
                rear_reference = panel[lower_rear].copy()
            if tick == ROOF_REFERENCE_TICK:
                roof_reference = panel[shell.top_paint].copy()
            if side_reference is None or rear_reference is None:
                raise RuntimeError("side reference was not initialized")
            side_deformation = float(
                np.linalg.norm(panel[shell.left] - side_reference, axis=1).max()
            )
            rear_deformation = float(
                np.linalg.norm(panel[lower_rear] - rear_reference, axis=1).max()
            )
            roof_deformation = 0.0
            if roof_reference is not None:
                roof_deformation = float(
                    np.linalg.norm(panel[shell.top_paint] - roof_reference, axis=1).max()
                )
            roof_gap = float(contact_table[tick, 2])
            roof_active = int(roof_gap <= CONTACT_THRESHOLD_M)
            measured.append({
                "tick": tick,
                "roof_gap_m": f"{roof_gap:.9f}",
                "roof_deformation_m": f"{roof_deformation:.9f}",
                "side_deformation_m": f"{side_deformation:.9f}",
                "speed_m_s": f"{speed[tick]:.6f}",
                "roof_active": roof_active,
            })
            rear_rows.append({
                "tick": tick,
                "lower_rear_deformation_m": f"{rear_deformation:.9f}",
            })
    finally:
        shell.context.release()

    roof_measured = np.asarray([float(row["roof_deformation_m"]) for row in measured])
    side_measured = np.asarray([float(row["side_deformation_m"]) for row in measured])
    rear_measured = np.asarray([float(row["lower_rear_deformation_m"]) for row in rear_rows])
    active = np.asarray([int(row["roof_active"]) for row in measured], dtype=bool)

    # These are video-control histories. Side damage is irreversible after its
    # settled frame. Roof history grows only while geometrically in contact and
    # is frozen after the final local Refit tick. It is not a force solution.
    side_history = np.maximum.accumulate(side_measured)
    side_history[SIDE_SETTLED_TICK + 1:] = side_history[SIDE_SETTLED_TICK]
    roof_history = np.zeros(FRAMES, dtype=float)
    for tick in range(ROOF_REFERENCE_TICK + 1, FRAMES):
        roof_history[tick] = roof_history[tick - 1]
        if active[tick] and tick <= LAST_REFIT_TICK:
            roof_history[tick] = max(roof_history[tick], roof_measured[tick])
    control_rows = []
    for tick in range(FRAMES):
        if tick < 72:
            epoch = "undamaged"
        elif tick <= SIDE_SETTLED_TICK:
            epoch = "side-impact"
        elif tick < ROOF_REFERENCE_TICK:
            epoch = "side-damage-frozen"
        elif tick <= LAST_REFIT_TICK:
            epoch = "roof-contact"
        else:
            epoch = "all-damage-frozen"
        control_rows.append({
            "tick": tick,
            "vehicle_identity": "police-taurus-01",
            "damage_epoch": epoch,
            "side_damage_history_m": f"{side_history[tick]:.9f}",
            "roof_damage_history_m": f"{roof_history[tick]:.9f}",
            "roof_contact_active": int(active[tick]),
        })

    abrasion = np.loadtxt(sources["abrasion"], skiprows=1)
    if abrasion.ndim == 1:
        abrasion = abrasion[None, :]
    abrasion_by_tick = {int(row[0]): row for row in abrasion}
    contact_rows = []
    for tick in range(FRAMES):
        row = abrasion_by_tick.get(tick)
        contact_rows.append({
            "tick": tick,
            "active": int(active[tick]),
            "x_m": "" if row is None else f"{row[4]:.5f}",
            "y_m": "" if row is None else f"{row[5]:.5f}",
            "z_m": "" if row is None else f"{row[6]:.5f}",
            "clearance_m": f"{float(measured[tick]['roof_gap_m']):.9f}",
            "speed_m_s": f"{speed[tick]:.6f}",
            "position_kind": "" if row is None else "near-minimum roof patch proxy",
        })

    state_fields = [
        "tick", "roof_gap_m", "roof_deformation_m", "side_deformation_m",
        "speed_m_s", "roof_active",
    ]
    write_csv(HERE / "state.csv", state_fields, measured)
    write_csv(
        HERE / "control.csv",
        ["tick", "vehicle_identity", "damage_epoch", "side_damage_history_m",
         "roof_damage_history_m", "roof_contact_active"],
        control_rows,
    )
    write_csv(
        HERE / "contact.csv",
        ["tick", "active", "x_m", "y_m", "z_m", "clearance_m", "speed_m_s",
         "position_kind"],
        contact_rows,
    )
    write_csv(HERE / "rear-audit.csv", ["tick", "lower_rear_deformation_m"], rear_rows)

    response_step = np.abs(np.diff(contact_table[:, 1], prepend=contact_table[0, 1]))
    roof_post_refit = roof_measured[REJOIN_TICK:]
    side_post_settle = side_measured[SIDE_SETTLED_TICK:]
    rear_post_side = rear_measured[SIDE_SETTLED_TICK:]
    report = {
        "schema": "keelson-contact-damage-state-v1",
        "frames": FRAMES,
        "fps": FPS,
        "measurement": {
            "roof_gap_m": "minimum final top-paint world z from Refit contact-final.tsv",
            "roof_deformation_m": "maximum local top-paint vertex displacement from tick 176",
            "side_deformation_m": "maximum local left-door vertex displacement from tick 0",
            "speed_m_s": "central finite difference of XY position at 120 Hz",
            "roof_active": f"roof_gap_m <= {CONTACT_THRESHOLD_M}; proximity proxy, not force",
        },
        "control_derivation": {
            "vehicle_identity": "police-taurus-01 for all 480 ticks",
            "side_history": f"running maximum, frozen after tick {SIDE_SETTLED_TICK}",
            "roof_history": (
                f"running maximum only on active ticks, frozen after tick {LAST_REFIT_TICK}"
            ),
            "warning": "control.csv is a generation constraint, not a physical measurement",
        },
        "events": {
            "first_side_deformation_over_1mm_tick": int(np.flatnonzero(side_measured > 0.001)[0]),
            "side_settled_tick": SIDE_SETTLED_TICK,
            "first_roof_active_tick": int(np.flatnonzero(active)[0]),
            "last_local_refit_tick": LAST_REFIT_TICK,
            "rejoin_tick": REJOIN_TICK,
        },
        "checks": {
            "side_deformation_range_after_tick_81_m": float(np.ptp(side_post_settle)),
            "lower_rear_deformation_range_after_tick_81_m": float(np.ptp(rear_post_side)),
            "roof_deformation_range_from_tick_234_m": float(np.ptp(roof_post_refit)),
            "roof_deformation_jump_at_rejoin_tick_234_m": float(
                roof_measured[REJOIN_TICK] - roof_measured[REJOIN_TICK - 1]
            ),
            "response_index_changes_after_tick_233": int(
                np.count_nonzero(response_step[REJOIN_TICK: ] > 1e-7)
            ),
            "last_speed_m_s": float(speed[-1]),
        },
        "sources": {key: {"path": str(path.relative_to(ROOT)), "sha256": sha256(path)}
                    for key, path in sources.items()},
        "limits": [
            "surface displacement comes from the reduced-order Taurus renderer",
            "roof active is a clearance threshold and does not measure contact force",
            "contact x/y/z is the abrasion pass near-minimum roof patch proxy",
            "lower rear is a coordinate mask, not a semantic panel annotation",
        ],
    }
    (HERE / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report["events"], indent=2))
    print(json.dumps(report["checks"], indent=2))


if __name__ == "__main__":
    main()
