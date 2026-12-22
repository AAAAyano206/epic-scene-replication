#!/usr/bin/env python3
"""Audit decoded four-second videos without trusting generator-side signals."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
from pathlib import Path

import cv2 as cv
import numpy as np

cv.setNumThreads(1)

EXPECTED_FRAMES = 96
EXPECTED_FPS = 24.0
EVENT_WINDOWS = {
    "approach_and_trip": [8, 35],
    "rear_identity": [36, 45],
    "roof_landing": [40, 55],
    "inverted_slide": [55, 95],
}


def decode(path: Path) -> tuple[list[np.ndarray], dict[str, object]]:
    cap = cv.VideoCapture(str(path))
    fps = float(cap.get(cv.CAP_PROP_FPS))
    frames: list[np.ndarray] = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    if not frames:
        raise ValueError(f"cannot decode {path}")
    height, width = frames[0].shape[:2]
    if any(frame.shape[:2] != (height, width) for frame in frames):
        raise ValueError(f"changing dimensions in {path}")
    return frames, {
        "file": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "width": width,
        "height": height,
        "frames": len(frames),
        "fps": round(fps, 6),
        "duration_seconds": round(len(frames) / fps, 6),
    }


def robust_high(values: np.ndarray, floor: float, z: float = 6.0) -> np.ndarray:
    median = float(np.median(values))
    mad = float(np.median(np.abs(values - median)))
    limit = max(floor, median + z * max(mad, 1e-6))
    return np.flatnonzero(values > limit)


def longest_true_run(values: list[bool]) -> int:
    best = current = 0
    for value in values:
        current = current + 1 if value else 0
        best = max(best, current)
    return best


def measure(frames: list[np.ndarray]) -> tuple[list[dict[str, float | int]], dict[str, object]]:
    height, width = frames[0].shape[:2]
    small = [cv.resize(frame, (448, 208), interpolation=cv.INTER_AREA) for frame in frames]
    gray = [cv.cvtColor(frame, cv.COLOR_BGR2GRAY) for frame in small]
    rows: list[dict[str, float | int]] = []
    for index, (frame, mono) in enumerate(zip(small, gray)):
        hsv = cv.cvtColor(frame, cv.COLOR_BGR2HSV)
        lower = frame[int(0.57 * 208) :, : int(0.78 * 448)]
        lower_hsv = cv.cvtColor(lower, cv.COLOR_BGR2HSV)
        orange = (
            (lower_hsv[:, :, 0] >= 3)
            & (lower_hsv[:, :, 0] <= 30)
            & (lower_hsv[:, :, 1] >= 115)
            & (lower_hsv[:, :, 2] >= 150)
        )
        row: dict[str, float | int] = {
            "frame": index,
            "mean_luma": round(float(mono.mean()), 5),
            "blur_variance": round(float(cv.Laplacian(mono, cv.CV_32F).var()), 5),
            "saturated_fraction": round(float((hsv[:, :, 2] > 247).mean()), 7),
            "ground_orange_pixels": int(orange.sum()),
            "equal_to_previous": 0,
            "adjacent_mae": 0.0,
            "motion_residual": 0.0,
        }
        if index:
            row["equal_to_previous"] = int(np.array_equal(frames[index - 1], frames[index]))
            row["adjacent_mae"] = round(float(cv.absdiff(small[index - 1], frame).mean()), 6)
            flow = cv.calcOpticalFlowFarneback(
                gray[index - 1], mono, None, 0.5, 3, 19, 3, 5, 1.1, 0
            )
            yy, xx = np.mgrid[:208, :448].astype(np.float32)
            warped = cv.remap(
                gray[index - 1], xx - flow[:, :, 0], yy - flow[:, :, 1], cv.INTER_LINEAR
            )
            roi = cv.absdiff(warped, mono)[56:204, 62:330]
            row["motion_residual"] = round(float(np.percentile(roi, 90)), 5)
        rows.append(row)

    luma = np.array([float(row["mean_luma"]) for row in rows])
    blur = np.array([float(row["blur_variance"]) for row in rows])
    residual = np.array([float(row["motion_residual"]) for row in rows])
    exposure_step = np.abs(np.diff(luma, prepend=luma[0]))
    blur_ratio = blur / np.maximum(np.median(blur), 1e-6)
    exact_duplicate = [
        int(row["frame"])
        for row in rows
        if row["equal_to_previous"]
    ]
    near_duplicate = [
        int(row["frame"])
        for row in rows
        if not row["equal_to_previous"] and 0 < float(row["adjacent_mae"]) < 0.025
    ]
    exposure = [int(x) for x in robust_high(exposure_step, floor=10.0)]
    motion = [int(x) for x in robust_high(residual[1:], floor=40.0) + 1]
    blur_frames = np.flatnonzero(blur_ratio < 0.28).tolist()
    landing = rows[EVENT_WINDOWS["roof_landing"][0] : EVENT_WINDOWS["roof_landing"][1] + 1]
    sparks = [int(row["ground_orange_pixels"]) >= 12 for row in landing]
    spark_frames = [int(row["frame"]) for row, active in zip(landing, sparks) if active]
    first_spark = spark_frames[0] if spark_frames else None
    hard_failures: list[str] = []
    if exact_duplicate:
        hard_failures.append("exact_duplicate_frame")
    if blur_frames:
        hard_failures.append("severe_local_or_global_blur")
    # An exposure change is a review cue. It only becomes a machine failure
    # when the same frame also has a large motion-compensated residual.
    if set(exposure).intersection(motion):
        hard_failures.append("exposure_and_motion_discontinuity")
    result = {
        "event_windows": EVENT_WINDOWS,
        "integrity": {
            "expected_frames": EXPECTED_FRAMES,
            "expected_fps": EXPECTED_FPS,
            "frame_count_ok": len(frames) == EXPECTED_FRAMES,
            "exact_duplicate_frames": exact_duplicate,
            "near_duplicate_frames": near_duplicate,
        },
        "temporal_flags": {
            "motion_residual_outliers": motion,
            "exposure_step_outliers": exposure,
            "blur_outliers": blur_frames,
        },
        "landing_evidence": {
            "first_ground_orange_frame": first_spark,
            "active_frames": spark_frames,
            "longest_continuous_run": longest_true_run(sparks),
            "warning": "orange light is only an image cue and cannot establish roof support or crush",
        },
        "machine_disposition": "fail" if hard_failures else "needs_visual_review",
        "hard_failures": hard_failures,
        "mandatory_visual_questions": [
            "one police car remains one car throughout frames 0-95",
            "rear plate, lamps and rear panel remain one structure in frames 36-45",
            "a load-bearing roof contact and subsequent settling are visible in frames 40-55",
            "old side damage does not grow without a new load after separation",
            "inverted slide has plausible mass and decay in frames 55-95",
        ],
    }
    return rows, result


def evidence_sheet(frames: list[np.ndarray], result: dict[str, object], path: Path) -> None:
    selected = [8, 14, 20, 28, 36, 40, 41, 44, 48, 55, 64, 95]
    flags = result["temporal_flags"]
    marked = set(flags["motion_residual_outliers"] + flags["exposure_step_outliers"] + flags["blur_outliers"])
    tiles = []
    for index in selected:
        tile = cv.resize(frames[index], (448, 208), interpolation=cv.INTER_AREA)
        color = (40, 60, 240) if index in marked else (40, 220, 255)
        cv.putText(tile, f"f{index:02d} {index / 24:.3f}s", (8, 24), cv.FONT_HERSHEY_SIMPLEX, 0.62, color, 2)
        tiles.append(tile)
    sheet = cv.vconcat([cv.hconcat(tiles[n : n + 4]) for n in range(0, 12, 4)])
    assert cv.imwrite(str(path), sheet, [cv.IMWRITE_JPEG_QUALITY, 94])


def audit(name: str, path: Path, out: Path) -> dict[str, object]:
    frames, media = decode(path)
    rows, result = measure(frames)
    result = {"name": name, "media": media, **result}
    out.mkdir(parents=True, exist_ok=True)
    with (out / f"{name}-frames.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0], lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (out / f"{name}.json").write_text(json.dumps(result, indent=2) + "\n")
    evidence_sheet(frames, result, out / f"{name}.jpg")
    return result


def parse_video(value: str) -> tuple[str, Path]:
    if "=" not in value:
        raise argparse.ArgumentTypeError("video must be NAME=PATH")
    name, raw_path = value.split("=", 1)
    path = Path(raw_path)
    if not name or not path.is_file():
        raise argparse.ArgumentTypeError(f"invalid video {value}")
    return name, path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("video", nargs="+", type=parse_video)
    args = parser.parse_args()
    reports = [audit(name, path, args.out) for name, path in args.video]
    summary = {
        "schema": "rsi-g0-judge-v1",
        "reports": [
            {
                "name": report["name"],
                "sha256": report["media"]["sha256"],
                "machine_disposition": report["machine_disposition"],
                "hard_failures": report["hard_failures"],
            }
            for report in reports
        ],
        "limitation": "machine checks do not pass semantic identity, contact load, damage history or realism",
    }
    (args.out / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
