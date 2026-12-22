#!/usr/bin/env python3
"""Check that contact-aware exposure preserves timing and tracked identity detail."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np

from physical_camera import DELIVERY_FPS, DELIVERY_FRAMES, HEIGHT, WIDTH, plate_mask, video


def decoded(path: Path) -> list[np.ndarray]:
    cap = video(path, DELIVERY_FPS, DELIVERY_FRAMES)
    frames = []
    for index in range(DELIVERY_FRAMES):
        ok, image = cap.read()
        if not ok:
            raise RuntimeError(f"decode failed at {index}: {path}")
        frames.append(image)
    assert not cap.read()[0]
    cap.release()
    return frames


def sharpness(image: np.ndarray, mask: np.ndarray) -> float | None:
    if np.count_nonzero(mask) < 25:
        return None
    grey = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
    lap = np.abs(cv.Laplacian(grey, cv.CV_32F, ksize=3))
    return float(np.mean(lap[mask]))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--before", type=Path, required=True)
    parser.add_argument("--after", type=Path, required=True)
    parser.add_argument("--dynamics", type=Path, required=True)
    parser.add_argument("--indexed", type=Path, help="optional directory containing exact 24 fps masks")
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--sheet", type=Path)
    args = parser.parse_args()
    before, after = decoded(args.before), decoded(args.after)
    ids = np.load(args.dynamics / "ids.npz", allow_pickle=False)["ids"]
    parts = np.load(args.dynamics / "parts.npz", allow_pickle=False)["parts"]
    if args.indexed:
        ids = np.load(args.indexed / "ids-24.npz", allow_pickle=False)["ids"]
        parts = np.load(args.indexed / "parts-24.npz", allow_pickle=False)["parts"]
        assert ids.shape == parts.shape == (DELIVERY_FRAMES, HEIGHT, WIDTH)
    physical = video(args.dynamics / "base-120.mp4", 120, 480)
    physical_centres = []
    for index in range(480):
        ok, image = physical.read()
        assert ok
        if index % 5 == 0:
            physical_centres.append(image)
    physical.release()
    rows, before_delta, after_delta = [], [], []
    sheets = []
    for index, (source, result) in enumerate(zip(before, after)):
        control = index if args.indexed else min(119, (5 * index + 2) // 4)
        car = ids[control] == 4
        part = parts[control]
        plate = plate_mask(physical_centres[index], car) > 0.5
        source_plate, result_plate = sharpness(source, plate), sharpness(result, plate)
        source_car, result_car = sharpness(source, car), sharpness(result, car)
        rows.append(
            {
                "frame": index,
                "mean_absolute_change": round(float(cv.absdiff(source, result).mean()), 5),
                "plate_sharpness_ratio": None if source_plate is None else round(result_plate / max(source_plate, 1e-5), 6),
                "car_sharpness_ratio": round(result_car / max(source_car, 1e-5), 6),
                "tyre_rim_sharpness_ratio": (
                    None
                    if sharpness(source, (part == 1) | (part == 2)) is None
                    else round(
                        sharpness(result, (part == 1) | (part == 2))
                        / max(sharpness(source, (part == 1) | (part == 2)), 1e-5), 6
                    )
                ),
            }
        )
        if index:
            before_delta.append(float(cv.absdiff(before[index - 1], source).mean()))
            after_delta.append(float(cv.absdiff(after[index - 1], result).mean()))
        if args.sheet and index in (0, 12, 24, 34, 37, 43, 49, 60, 72, 95):
            tile = np.vstack([source, result])
            cv.putText(tile, f"before  F{index:03d}  {index / 24:.3f}s", (12, 27), cv.FONT_HERSHEY_SIMPLEX, .72, (230, 236, 240), 1, cv.LINE_AA)
            cv.putText(tile, "after", (12, HEIGHT + 27), cv.FONT_HERSHEY_SIMPLEX, .72, (230, 236, 240), 1, cv.LINE_AA)
            sheets.append(cv.resize(tile, (672, 624), interpolation=cv.INTER_AREA))
    if args.sheet:
        args.sheet.parent.mkdir(parents=True, exist_ok=True)
        sheet = np.vstack([np.hstack(sheets[i:i + 2]) for i in range(0, len(sheets), 2)])
        cv.imwrite(str(args.sheet), sheet, [cv.IMWRITE_JPEG_QUALITY, 94])
    seen = {hashlib.sha256(frame.tobytes()).digest() for frame in after}
    plate_ratios = [row["plate_sharpness_ratio"] for row in rows if row["plate_sharpness_ratio"] is not None]
    summary = {
        "decoded_frames": len(after),
        "distinct_decoded_frames": len(seen),
        "mean_absolute_change": round(float(np.mean([row["mean_absolute_change"] for row in rows])), 5),
        "plate_detected_frames": len(plate_ratios),
        "plate_sharpness_ratio_mean": round(float(np.mean(plate_ratios)), 6),
        "plate_sharpness_ratio_min": round(float(np.min(plate_ratios)), 6),
        "car_sharpness_ratio_mean": round(float(np.mean([row["car_sharpness_ratio"] for row in rows])), 6),
        "tyre_rim_sharpness_ratio_mean": round(float(np.mean([row["tyre_rim_sharpness_ratio"] for row in rows if row["tyre_rim_sharpness_ratio"] is not None])), 6),
        "temporal_delta_ratio_mean": round(float(np.mean(after_delta) / np.mean(before_delta)), 6),
        "temporal_delta_ratio_max": round(float(np.max(np.asarray(after_delta) / np.maximum(before_delta, 1e-5))), 6),
    }
    checks = {
        "all_frames_distinct": len(seen) == DELIVERY_FRAMES,
        "plate_mean_retains_90pct": summary["plate_sharpness_ratio_mean"] >= 0.9,
        "car_mean_retains_75pct": summary["car_sharpness_ratio_mean"] >= 0.75,
        "no_temporal_spike_over_10pct": summary["temporal_delta_ratio_max"] <= 1.1,
    }
    report = {"schema": "bearing-contact-camera-audit-v1", "summary": summary, "checks": checks, "frames": rows}
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"summary": summary, "checks": checks}, indent=2))
    if not all(checks.values()):
        raise SystemExit(2)


if __name__ == "__main__":
    cv.setNumThreads(1)
    main()
