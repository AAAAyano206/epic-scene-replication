#!/usr/bin/env python3
"""Sample final Taurus exterior vertices in vehicle coordinates after separation."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2 as cv
import numpy as np


LAST_CONTACT = 81
FRAMES = 480
HIT = 6433 * 5


def smooth(a: float, b: float, x: np.ndarray) -> np.ndarray:
    u = np.clip((x - a) / (b - a), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def band(x: np.ndarray, a: float, b: float, c: float, d: float) -> np.ndarray:
    return smooth(a, b, x) * (1.0 - smooth(c, d, x))


def sample_lattice(cache: np.ndarray, points: np.ndarray) -> np.ndarray:
    """Match normalized OpenGL trilinear sampling at Taurus rest positions."""
    coordinate = (points + np.array([1.15, 2.55, 0.75], np.float32)) * 10.0
    coordinate[:, 0] = np.clip(coordinate[:, 0], 0.0, 23.0)
    coordinate[:, 1] = np.clip(coordinate[:, 1], 0.0, 51.0)
    coordinate[:, 2] = np.clip(coordinate[:, 2], 0.0, 17.0)
    lo = np.floor(coordinate).astype(np.int32)
    hi = np.minimum(lo + 1, np.array([23, 51, 17], np.int32))
    f = coordinate - lo
    result = np.zeros((len(points), 3), np.float32)
    for dz in (0, 1):
        for dy in (0, 1):
            for dx in (0, 1):
                ix = hi[:, 0] if dx else lo[:, 0]
                iy = hi[:, 1] if dy else lo[:, 1]
                iz = hi[:, 2] if dz else lo[:, 2]
                weight = (
                    (f[:, 0] if dx else 1.0 - f[:, 0])
                    * (f[:, 1] if dy else 1.0 - f[:, 1])
                    * (f[:, 2] if dz else 1.0 - f[:, 2])
                )
                result += cache[iz, iy, ix] * weight[:, None]
    return result


def fixed_panel_offset(rows: np.ndarray) -> np.ndarray:
    p = rows[:, :3]
    pigment = rows[:, 9:12]
    baked = pigment[:, 0]
    offset = np.column_stack(
        [
            baked,
            baked * 0.045 * np.sin(p[:, 1] * 7.9 - p[:, 2] * 5.3),
            baked * 0.058 * np.sin(p[:, 1] * 4.1 - p[:, 2] * 13.7),
        ]
    )
    side = 1.0 - smooth(-0.72, -0.42, p[:, 0])
    y = band(p[:, 1], -1.54, -1.18, 0.78, 1.16)
    z = band(p[:, 2], -0.43, -0.22, 0.40, 0.65)
    core = side * y * z
    crease = 0.58 + 0.42 * np.cos(p[:, 1] * 8.7 - p[:, 2] * 13.2)
    offset[:, 0] += core * (0.026 + 0.022 * crease)
    offset[:, 1] += core * 0.010 * np.sin(p[:, 1] * 10.4 + p[:, 2] * 5.1)
    offset[:, 2] += core * 0.013 * np.sin(p[:, 1] * 4.3 - p[:, 2] * 14.7)
    return offset.astype(np.float32)


def audit(model_path: Path, original_path: Path, locked_path: Path, path_path: Path,
          structure_path: Path, report_path: Path, chart_path: Path) -> dict:
    mesh = np.asarray(np.load(model_path, allow_pickle=False)["mesh"], np.float32)
    p = mesh[:, :3]
    material = np.rint(mesh[:, 8]).astype(np.int16)
    structure = mesh[:, 12:16]
    selected = (
        (mesh[:, 6] < 0.1)
        & (p[:, 0] < -0.08)
        & (p[:, 1] > -2.05)
        & (p[:, 1] < 1.35)
        & (p[:, 2] > -0.55)
        & (p[:, 2] < 0.58)
        & np.isin(material, (0, 1))
        & (np.maximum(structure[:, 0], structure[:, 1]) < 0.02)
    )
    indices = np.flatnonzero(selected)
    # The Taurus mesh duplicates triangle corners. A fixed-stride audit keeps
    # coverage deterministic while bounding memory on the local workstation.
    stride = max(1, int(np.ceil(len(indices) / 50000)))
    rows = mesh[indices[::stride]]
    points = rows[:, :3]
    original = np.load(original_path, allow_pickle=False)["offset"].astype(np.float32)
    locked = np.load(locked_path, allow_pickle=False)["offset"].astype(np.float32)
    baseline_original = sample_lattice(original[LAST_CONTACT], points)
    baseline_locked = sample_lattice(locked[LAST_CONTACT], points)
    original_error = np.zeros(FRAMES, np.float32)
    locked_error = np.zeros(FRAMES, np.float32)
    ground_correction = np.zeros(FRAMES, np.float32)
    world = np.load(path_path, allow_pickle=False)
    fixed = points + fixed_panel_offset(rows)
    for frame in range(LAST_CONTACT, FRAMES):
        original_sample = sample_lattice(original[frame], points)
        locked_sample = sample_lattice(locked[frame], points)
        original_error[frame] = np.linalg.norm(
            original_sample - baseline_original, axis=1
        ).max(initial=0.0)
        locked_error[frame] = np.linalg.norm(
            locked_sample - baseline_locked, axis=1
        ).max(initial=0.0)
        local = fixed + locked_sample
        rotation = world["rot"][HIT + frame, 3]
        centre = world["pos"][HIT + frame, 3]
        world_z = (local @ rotation.T + centre)[:, 2] - 0.001
        correction = 0.5 * (np.sqrt(world_z * world_z + 0.000036) - world_z)
        ground_correction[frame] = correction.max(initial=0.0)
    state = np.load(structure_path, allow_pickle=False)["state"]
    roof_frame = np.max(state[:FRAMES, :, :2], axis=(1, 2))

    canvas = np.full((600, 1280, 3), 246, np.uint8)
    left, right, top, bottom = 90, 1245, 58, 522
    cv.rectangle(canvas, (left, top), (right, bottom), (80, 80, 80), 1)
    maximum = max(float(original_error.max()), float(roof_frame.max()), 1e-6)
    x = np.linspace(left, right, FRAMES).astype(np.int32)
    for values, colour, name, row in (
        (original_error, (35, 55, 220), "original left-sheet drift", 0),
        (locked_error, (40, 150, 45), "locked left-sheet drift", 1),
        (roof_frame, (220, 120, 25), "retained roof/pillar response", 2),
    ):
        y = bottom - np.rint(np.clip(values / maximum, 0, 1) * (bottom - top)).astype(np.int32)
        cv.polylines(canvas, [np.column_stack([x, y])], False, colour, 2, cv.LINE_AA)
        cv.putText(canvas, name, (90 + row * 375, 34), cv.FONT_HERSHEY_SIMPLEX,
                   0.62, colour, 2, cv.LINE_AA)
    for frame, name, dx, y_text in (
        (72, "contact", -72, top + 22),
        (81, "separation", 4, top + 43),
        (177, "roof contact", -92, bottom - 12),
        (203, "inverted", 4, bottom - 34),
    ):
        px = int(round(left + frame / (FRAMES - 1) * (right - left)))
        cv.line(canvas, (px, top), (px, bottom), (95, 95, 95), 1, cv.LINE_AA)
        cv.putText(canvas, f"{frame} {name}", (px + dx, y_text),
                   cv.FONT_HERSHEY_SIMPLEX, 0.46, (55, 55, 55), 1, cv.LINE_AA)
    cv.imwrite(str(chart_path), canvas, [cv.IMWRITE_PNG_COMPRESSION, 5])

    report = {
        "schema": "ratchet-final-vertex-sample-v1",
        "coordinate_system": "Rivet Taurus vehicle-local, negative X is vehicle left",
        "selected_exterior_vertices": int(len(indices)),
        "sampled_vertices": int(len(rows)),
        "sample_stride": stride,
        "selection": "paint materials 0/1, left exterior below roof, excluding roof/pillar memberships",
        "baseline_frame": LAST_CONTACT,
        "maximum_original_local_drift_after_separation_m": float(original_error.max()),
        "maximum_locked_local_drift_after_separation_m": float(locked_error.max()),
        "maximum_retained_roof_pillar_response_m": float(roof_frame.max()),
        "maximum_world_pavement_clearance_correction_m": float(ground_correction.max()),
        "pavement_clearance_note": "world-space non-penetration only, not stored plastic deformation",
        "maximum_error_frames": {
            "original": int(np.argmax(original_error)),
            "locked": int(np.argmax(locked_error)),
            "pavement_clearance": int(np.argmax(ground_correction)),
        },
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    np.savetxt(
        report_path.with_suffix(".tsv"),
        np.column_stack([np.arange(FRAMES), original_error, locked_error, roof_frame, ground_correction]),
        delimiter="\t", fmt=["%d", "%.8f", "%.8f", "%.8f", "%.8f"],
        header="frame\toriginal_left_drift_m\tlocked_left_drift_m\troof_pillar_response_m\tpavement_correction_m",
    )
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path)
    parser.add_argument("original", type=Path)
    parser.add_argument("locked", type=Path)
    parser.add_argument("path", type=Path)
    parser.add_argument("structure", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("chart", type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.model, args.original, args.locked, args.path, args.structure,
                           args.report, args.chart), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
