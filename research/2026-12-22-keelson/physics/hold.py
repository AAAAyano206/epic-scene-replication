#!/usr/bin/env python3
"""Replay Refit while holding the last local damage state after tick 233."""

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
SCRATCH = ROOT / ".runtime/keelson-hold-replay"
FRAMES = 480
FPS = 120.0
HOLD_TICK = 233
HOLD_FROM_TICK = 234
FIRST_ROOF_CONTACT_TICK = 198
TARGET_GAP_M = 0.0015
ACTIVE_THRESHOLD_M = 0.0067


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

    report = json.loads((REFIT / "solve.json").read_text())
    surface_path = CACHE / "buckle-feedback.npz"
    structure_path = CACHE / "structure-feedback.npz"
    motion_path = REFIT / "motion.npz"
    for path, key in (
        (surface_path, "cache_sha256"),
        (structure_path, "structure_sha256"),
        (motion_path, "motion_sha256"),
    ):
        if sha256(path) != report[key]:
            raise RuntimeError(f"source hash mismatch for {path.name}")

    surface = np.load(surface_path, allow_pickle=False)["offset"].astype("f4")
    structure = np.load(structure_path, allow_pickle=False)["state"].astype("f4")
    motion = np.load(motion_path, allow_pickle=False)
    position = motion["position_m"].astype("f8")
    rotation = motion["rotation"].astype("f8")
    speed = np.linalg.norm(np.gradient(position[:, :2], axis=0), axis=1) * FPS

    solve.RUNTIME = SCRATCH
    SCRATCH.mkdir(parents=True, exist_ok=True)
    shell = solve.Shell()
    world = solve.base_world()
    start = solve.HIT
    # The surface lattice and structure channels are the main deformations.
    # `crush` is also a body-shape input in camera.vert, so it must freeze.
    # Damage is already saturated, but freezing it makes the contract explicit.
    for key in ("crush", "damage"):
        world[key][start + HOLD_FROM_TICK:start + FRAMES] = world[key][start + HOLD_TICK]
    # Keep current spin and wear. Spin preserves wheel rotation. Wear is already
    # constant by this point and does not create a new body damage epoch.
    police_spin = world["spin"][start:start + FRAMES, 3].copy()
    police_wear = world["wear"][start:start + FRAMES].copy()

    material = shell.vertices[:, 8].astype(int)
    lower_rear = (
        (shell.vertices[:, 1] < -2.05)
        & (shell.vertices[:, 2] < 0.30)
        & np.isin(material, (0, 1))
    )
    refs: dict[str, np.ndarray] = {}
    rows: list[dict[str, object]] = []
    audit_rows: list[dict[str, object]] = []
    try:
        for tick in range(FRAMES):
            source_tick = HOLD_TICK if tick >= HOLD_FROM_TICK else tick
            panel = shell.evaluate(tick, surface[source_tick], structure[source_tick], world)
            if tick == 0:
                refs["side"] = panel[shell.left].copy()
                refs["rear"] = panel[lower_rear].copy()
            if tick == 176:
                refs["roof"] = panel[shell.top_paint].copy()

            roof_local = panel[shell.top_paint]
            roof_world = roof_local @ rotation[tick].T + position[tick]
            raw_gap = float(roof_world[:, 2].min())
            support = 0.0
            if tick >= FIRST_ROOF_CONTACT_TICK:
                support = max(0.0, TARGET_GAP_M - raw_gap)
            corrected = roof_world.copy()
            corrected[:, 2] += support
            roof_gap = float(corrected[:, 2].min())
            active = int(
                tick >= FIRST_ROOF_CONTACT_TICK and roof_gap <= ACTIVE_THRESHOLD_M
            )
            near = corrected[:, 2] <= roof_gap + 0.004
            center = np.median(corrected[near], axis=0) if active and np.any(near) else None
            rows.append({
                "tick": tick,
                "raw_roof_gap_m": f"{raw_gap:.9f}",
                "roof_gap_m": f"{roof_gap:.9f}",
                "support_z_m": f"{support:.9f}",
                "roof_active": active,
                "contact_x_m": "" if center is None else f"{center[0]:.6f}",
                "contact_y_m": "" if center is None else f"{center[1]:.6f}",
                "contact_z_m": "" if center is None else f"{center[2]:.6f}",
                "speed_m_s": f"{speed[tick]:.6f}",
                "source_damage_tick": source_tick,
            })
            roof_deformation = 0.0
            if "roof" in refs:
                roof_deformation = float(
                    np.linalg.norm(roof_local - refs["roof"], axis=1).max()
                )
            audit_rows.append({
                "tick": tick,
                "roof_deformation_m": f"{roof_deformation:.9f}",
                "side_deformation_m": f"{np.linalg.norm(panel[shell.left] - refs['side'], axis=1).max():.9f}",
                "lower_rear_deformation_m": f"{np.linalg.norm(panel[lower_rear] - refs['rear'], axis=1).max():.9f}",
            })
    finally:
        shell.context.release()

    write_csv(
        HERE / "hold.csv",
        ["tick", "raw_roof_gap_m", "roof_gap_m", "support_z_m", "roof_active",
         "contact_x_m", "contact_y_m", "contact_z_m", "speed_m_s",
         "source_damage_tick"],
        rows,
    )
    write_csv(
        HERE / "hold-surface.csv",
        ["tick", "roof_deformation_m", "side_deformation_m",
         "lower_rear_deformation_m"],
        audit_rows,
    )
    np.savez_compressed(
        HERE / "hold-input.npz",
        hold_tick=np.asarray(HOLD_TICK, dtype="i4"),
        frozen_surface=surface[HOLD_TICK].astype("f2"),
        frozen_structure=structure[HOLD_TICK].astype("f4"),
        frozen_crush=world["crush"][start + HOLD_TICK].astype("f4"),
        frozen_damage=np.asarray(world["damage"][start + HOLD_TICK], dtype="f4"),
        position_m=position.astype("f4"),
        rotation=rotation.astype("f4"),
        police_spin=police_spin.astype("f4"),
        police_wear=police_wear.astype("f4"),
    )

    roof = np.asarray([float(row["roof_deformation_m"]) for row in audit_rows])
    side = np.asarray([float(row["side_deformation_m"]) for row in audit_rows])
    rear = np.asarray([float(row["lower_rear_deformation_m"]) for row in audit_rows])
    gap = np.asarray([float(row["roof_gap_m"]) for row in rows])
    raw_gap = np.asarray([float(row["raw_roof_gap_m"]) for row in rows])
    support = np.asarray([float(row["support_z_m"]) for row in rows])
    summary = {
        "schema": "keelson-damage-hold-replay-v1",
        "frames": FRAMES,
        "fps": FPS,
        "hold_tick": HOLD_TICK,
        "hold_from_tick": HOLD_FROM_TICK,
        "frozen": ["surface lattice", "structure state", "crush", "damage"],
        "preserved": ["XY position", "rotation", "wheel spin", "wear", "speed timeline"],
        "vertical_approximation": (
            "one-sided vertical support raises the held shell only when its roof would cross "
            "the 1.5 mm road clearance; it does not solve a new force impulse"
        ),
        "checks": {
            "raw_minimum_roof_gap_from_tick_234_m": float(raw_gap[HOLD_FROM_TICK:].min()),
            "corrected_minimum_roof_gap_from_tick_234_m": float(gap[HOLD_FROM_TICK:].min()),
            "maximum_support_z_m": float(support.max()),
            "support_active_ticks": int(np.count_nonzero(support > 0)),
            "roof_surface_range_from_tick_234_m": float(np.ptp(roof[HOLD_FROM_TICK:])),
            "left_door_surface_range_from_tick_234_m": float(np.ptp(side[HOLD_FROM_TICK:])),
            "lower_rear_surface_range_from_tick_234_m": float(np.ptp(rear[HOLD_FROM_TICK:])),
            "wheel_spin_change_from_tick_234_rad": float(
                police_spin[-1] - police_spin[HOLD_FROM_TICK]
            ),
            "last_speed_m_s": float(speed[-1]),
        },
        "inputs": {
            "surface": {"path": str(surface_path.relative_to(ROOT)), "sha256": sha256(surface_path)},
            "structure": {"path": str(structure_path.relative_to(ROOT)), "sha256": sha256(structure_path)},
            "motion": {"path": str(motion_path.relative_to(ROOT)), "sha256": sha256(motion_path)},
            "replay": {"path": str((HERE / 'hold-input.npz').relative_to(ROOT)),
                       "sha256": sha256(HERE / "hold-input.npz")},
        },
        "limits": [
            "the hold begins after an existing reduced-order solution and does not recompute impact forces",
            "vertical support is kinematic and one-sided; it can prevent penetration but cannot create bounce",
            "contact center is the median of roof vertices within 4 mm of the lowest point",
            "the lower rear check is a coordinate mask, not a semantic part label",
        ],
    }
    (HERE / "hold-summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary["checks"], indent=2))


if __name__ == "__main__":
    main()
