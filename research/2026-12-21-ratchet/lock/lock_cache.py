#!/usr/bin/env python3
"""Separate the vault dent from later roof-loading in the Taurus lattice.

The inherited reduced-order lattice mixed all load cases into one displacement
field.  That made cells on the struck, negative-local-X side continue to move
after the vault had separated.  This module freezes the affected side-shell
cells at the final direct-contact sample.  Roof, upper window frame, opposite
side, tyres, rigid poses and the rope solve remain unchanged.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np


CONTACT_FIRST = 72
CONTACT_LAST = 81
GRID_X = -1.15 + 0.10 * np.arange(24)
GRID_Y = -2.55 + 0.10 * np.arange(52)
GRID_Z = -0.75 + 0.10 * np.arange(18)


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def shell_mask() -> np.ndarray:
    """Cells owned by the left exterior below the roof/window-frame hinge."""
    z, y, x = np.meshgrid(GRID_Z, GRID_Y, GRID_X, indexing="ij")
    return (
        (x <= 0.05)
        # One-cell halo is required because the GPU samples this lattice with
        # trilinear filtering. Without it, vertices inside the locked sheet
        # still blend against a changing roof or fender cell at the boundary.
        & (y >= -2.15)
        & (y <= 1.45)
        & (z >= -0.65)
        & (z <= 0.65)
    )


def build(source: Path, destination: Path, report_path: Path, chart_path: Path) -> dict:
    original = np.asarray(np.load(source, allow_pickle=False)["offset"], np.float32)
    if original.shape != (690, 18, 52, 24, 3):
        raise ValueError(f"unexpected lattice {original.shape}")
    locked = original.copy()
    mask = shell_mask()
    locked[CONTACT_LAST + 1 :, mask] = original[CONTACT_LAST, mask]

    original_delta = np.max(
        np.linalg.norm(np.diff(original[:, mask], axis=0), axis=-1), axis=1
    )
    locked_delta = np.max(
        np.linalg.norm(np.diff(locked[:, mask], axis=0), axis=-1), axis=1
    )
    roof = np.broadcast_to(GRID_Z[:, None, None] >= 0.58, original.shape[1:4])
    roof_delta = np.max(
        np.linalg.norm(np.diff(locked[:, roof], axis=0), axis=-1), axis=1
    )
    if np.max(locked_delta[CONTACT_LAST:]) != 0.0:
        raise AssertionError("left shell changed after separation")
    if not np.any(roof_delta[176:] > 1e-5):
        raise AssertionError("roof response was accidentally frozen")
    if not np.array_equal(locked[: CONTACT_LAST + 1], original[: CONTACT_LAST + 1]):
        raise AssertionError("direct-contact response changed")
    if not np.array_equal(locked[:, ~mask], original[:, ~mask]):
        raise AssertionError("non-side-shell cells changed")

    destination.parent.mkdir(parents=True, exist_ok=True)
    report_path.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(destination, offset=locked.astype(np.float16))
    rows = np.column_stack(
        [
            np.arange(1, len(original)),
            original_delta,
            locked_delta,
            roof_delta,
        ]
    )
    np.savetxt(
        report_path.with_suffix(".tsv"),
        rows,
        delimiter="\t",
        fmt=["%d", "%.7f", "%.7f", "%.7f"],
        header="frame\toriginal_left_increment_m\tlocked_left_increment_m\troof_increment_m",
    )

    # A compact visual proof.  It is intentionally a measured curve rather
    # than a beauty render, so a late deformation is immediately visible.
    canvas = np.full((480, 1280, 3), 244, np.uint8)
    left, right, top, bottom = 84, 1245, 42, 420
    cv.rectangle(canvas, (left, top), (right, bottom), (75, 75, 75), 1)
    scale = max(float(original_delta[:479].max()), 1e-6)
    xpix = np.linspace(left, right, 479).astype(np.int32)
    for values, colour, label, row in (
        (original_delta[:479], (45, 65, 220), "original mixed lattice", 0),
        (locked_delta[:479], (40, 155, 45), "locked left shell", 1),
        (roof_delta[:479], (220, 125, 30), "independent roof/frame", 2),
    ):
        ypix = bottom - np.rint(np.clip(values / scale, 0, 1) * (bottom - top)).astype(np.int32)
        cv.polylines(canvas, [np.column_stack([xpix, ypix])], False, colour, 2, cv.LINE_AA)
        cv.putText(canvas, label, (left + 15 + row * 330, 27), cv.FONT_HERSHEY_SIMPLEX,
                   .62, colour, 2, cv.LINE_AA)
    for frame, label in ((CONTACT_FIRST, "vault contact"), (CONTACT_LAST, "separation"),
                         (177, "roof contact"), (203, "inverted")):
        px = int(round(left + frame / 478 * (right - left)))
        cv.line(canvas, (px, top), (px, bottom), (90, 90, 90), 1, cv.LINE_AA)
        cv.putText(canvas, f"{frame} {label}", (px + 4, bottom - 10),
                   cv.FONT_HERSHEY_SIMPLEX, .47, (50, 50, 50), 1, cv.LINE_AA)
    cv.imwrite(str(chart_path), canvas, [cv.IMWRITE_PNG_COMPRESSION, 5])

    report = {
        "schema": "ratchet-independent-damage-zones-v1",
        "source_sha256": sha256(source),
        "output_sha256": sha256(destination),
        "contact_frame_range": [CONTACT_FIRST, CONTACT_LAST],
        "contact_seconds": [CONTACT_FIRST / 120.0, CONTACT_LAST / 120.0],
        "locked_region": {
            "vehicle_side": "negative_local_x (vehicle left)",
            "x_m": [float(GRID_X.min()), 0.05],
            "y_m": [-2.15, 1.45],
            "z_m": [-0.65, 0.65],
            "halo_reason": "one 0.1 m cell for GPU trilinear sampling",
            "cells": int(mask.sum()),
        },
        "maximum_original_left_increment_after_separation_m": float(
            original_delta[CONTACT_LAST:].max()
        ),
        "maximum_locked_left_increment_after_separation_m": float(
            locked_delta[CONTACT_LAST:].max()
        ),
        "maximum_roof_increment_after_roof_contact_m": float(roof_delta[176:].max()),
        "direct_contact_samples_bit_identical": True,
        "non_locked_cells_bit_identical": True,
        "rigid_pose_changed": False,
        "camera_changed": False,
        "rope_changed": False,
    }
    report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    parser.add_argument("report", type=Path)
    parser.add_argument("chart", type=Path)
    args = parser.parse_args()
    print(json.dumps(build(args.source, args.destination, args.report, args.chart),
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
