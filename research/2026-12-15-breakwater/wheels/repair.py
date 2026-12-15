#!/usr/bin/env python3
"""Repair the apparent static front wheel in the interlock H3 take.

The tire, outer rim, contact patch, bodywork, and debris stay in the source.
Only the inner spoke annulus is reconstructed from a projected rotating wheel
plane and integrated over a 180-degree shutter interval.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import subprocess
import tempfile
from pathlib import Path

import cv2
import numpy as np

cv2.setNumThreads(2)
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

FPS = 24.0
WHEEL_RADIUS_M = 0.36
SHUTTER_FRACTION = 0.5
SHUTTER_SAMPLES = 12
SPOKES = 6


def sha256(path: Path) -> str:
    value = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(block)
    return value.hexdigest()


def detect_candidates(frame: np.ndarray) -> list[tuple[float, float, float]]:
    gray = cv2.cvtColor(frame[380:750, 650:1344], cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (9, 9), 2.0)
    circles = cv2.HoughCircles(
        gray,
        cv2.HOUGH_GRADIENT,
        dp=1.2,
        minDist=24,
        param1=110,
        param2=36,
        minRadius=55,
        maxRadius=98,
    )
    if circles is None:
        return []
    return [(float(x + 650), float(y + 380), float(r)) for x, y, r in circles[0]]


def track_wheel(frames: list[np.ndarray]) -> tuple[np.ndarray, np.ndarray]:
    """Choose the smooth Hough path with a deterministic forward tracker."""
    track = []
    confidence = []
    prediction = np.array([1025.0, 577.0, 76.0], np.float64)
    velocity = np.zeros(3, np.float64)
    for index, frame in enumerate(frames):
        candidates = detect_candidates(frame)
        if candidates:
            scored = []
            for item in candidates:
                point = np.array(item)
                delta = point - prediction
                score = delta[0] ** 2 + 1.5 * delta[1] ** 2 + 2.2 * delta[2] ** 2
                if not (650 < point[0] < 1338 and 500 < point[1] < 700):
                    score += 1e6
                scored.append((score, point))
            score, observed = min(scored, key=lambda row: row[0])
            if score < 2500:
                point = 0.78 * observed + 0.22 * prediction
                confidence.append(1.0)
            else:
                point = prediction
                confidence.append(0.0)
        else:
            point = prediction
            confidence.append(0.0)
        track.append(point)
        new_velocity = point - (track[-2] if len(track) > 1 else point)
        velocity = 0.72 * velocity + 0.28 * new_velocity
        prediction = point + velocity

    raw = np.asarray(track)
    smooth = raw.copy()
    # Symmetric local polynomial-like smoothing. Endpoints use reflected samples.
    kernel = np.array([1, 3, 6, 7, 6, 3, 1], np.float64)
    kernel /= kernel.sum()
    for column in range(3):
        padded = np.pad(raw[:, column], (3, 3), mode="reflect")
        smooth[:, column] = np.convolve(padded, kernel, mode="valid")
    smooth[:, 2] = np.clip(smooth[:, 2], 69, 91)
    return smooth, np.asarray(confidence)


def radial_background(patch: np.ndarray, cx: float, cy: float, radius: float) -> np.ndarray:
    """Estimate the stationary dark brake cavity without retaining source spokes."""
    height, width = patch.shape[:2]
    yy, xx = np.mgrid[:height, :width]
    rr = np.hypot(xx - cx, yy - cy)
    result = patch.astype(np.float32).copy()
    # A lower percentile retains the true black cavity between the metal spokes.
    for ring in range(max(1, int(radius * 0.17)), int(radius * 0.64) + 1):
        sample = patch[(rr >= ring - 1.2) & (rr < ring + 1.2)]
        if len(sample) < 16:
            continue
        color = np.percentile(sample, 31, axis=0)
        mask = (rr >= ring - 0.7) & (rr < ring + 0.7)
        result[mask] = color
    return cv2.GaussianBlur(result, (0, 0), 0.65)


def project(point: tuple[float, float], radius: float) -> tuple[float, float]:
    """Project a point on a slightly yawed 3-D wheel plane through a pinhole camera."""
    y, z = point
    depth = 7.5 * radius + 0.075 * y
    focal = 7.5 * radius
    return focal * y / depth, focal * z / depth


def spoke_polygon(angle: float, radius: float) -> np.ndarray:
    inner = 0.28 * radius
    outer = 0.58 * radius
    half_inner = 0.095 * radius
    half_outer = 0.060 * radius
    direction = np.array([math.cos(angle), math.sin(angle)])
    tangent = np.array([-direction[1], direction[0]])
    points = [
        direction * inner + tangent * half_inner,
        direction * outer + tangent * half_outer,
        direction * outer - tangent * half_outer,
        direction * inner - tangent * half_inner,
    ]
    return np.asarray([project(tuple(point), radius) for point in points], np.float32)


def render_spokes(
    shape: tuple[int, int],
    center: tuple[float, float],
    radius: float,
    phase: float,
    shutter_angle: float,
    metal: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    height, width = shape
    accumulation = np.zeros((height, width, 3), np.float32)
    coverage = np.zeros((height, width), np.float32)
    cx, cy = center
    for sample in range(SHUTTER_SAMPLES):
        offset = ((sample + 0.5) / SHUTTER_SAMPLES - 0.5) * shutter_angle
        layer = np.zeros((height, width), np.uint8)
        for spoke in range(SPOKES):
            angle = phase + offset + spoke * math.tau / SPOKES
            polygon = spoke_polygon(angle, radius) + np.array([cx, cy], np.float32)
            cv2.fillConvexPoly(layer, np.round(polygon).astype(np.int32), 255, cv2.LINE_AA)
        alpha = layer.astype(np.float32) / 255.0
        # Fixed world light plus rotating grazing highlight makes the hub read as metal.
        highlight = 0.82 + 0.18 * math.cos(phase + offset - 0.55)
        accumulation += alpha[..., None] * metal * highlight
        coverage += alpha
    return accumulation / SHUTTER_SAMPLES, coverage / SHUTTER_SAMPLES


def repair_frame(
    frame: np.ndarray,
    center_x: float,
    center_y: float,
    radius: float,
    phase: float,
    shutter_angle: float,
) -> np.ndarray:
    pad = int(math.ceil(radius * 0.72))
    x0 = max(0, int(center_x) - pad)
    x1 = min(frame.shape[1], int(center_x) + pad + 1)
    y0 = max(0, int(center_y) - pad)
    y1 = min(frame.shape[0], int(center_y) + pad + 1)
    source = frame[y0:y1, x0:x1].copy()
    local_x, local_y = center_x - x0, center_y - y0
    base = radial_background(source, local_x, local_y, radius)

    yy, xx = np.mgrid[: source.shape[0], : source.shape[1]]
    radial = np.hypot(xx - local_x, yy - local_y) / radius
    ring_sample = source[(radial > 0.47) & (radial < 0.61)]
    if len(ring_sample):
        metal = np.percentile(ring_sample, 72, axis=0).astype(np.float32)
    else:
        metal = np.array([150, 150, 150], np.float32)
    metal = np.clip(metal * np.array([0.92, 0.98, 1.03], np.float32), 45, 230)
    spokes, spoke_coverage = render_spokes(
        source.shape[:2], (local_x, local_y), radius, phase, shutter_angle, metal
    )

    # Feathered annulus. The center cap and outer bright rim stay untouched.
    # Preserve the center cap and bolt circle. Their small diameter does not read
    # as a static wheel at delivery speed, while keeping them avoids a flat disk.
    inner = np.clip((radial - 0.265) / 0.050, 0, 1)
    outer = np.clip((0.625 - radial) / 0.055, 0, 1)
    annulus = inner * outer
    rendered = base * (1.0 - spoke_coverage[..., None]) + spokes

    hsv = cv2.cvtColor(source, cv2.COLOR_BGR2HSV)
    red_fragment = ((hsv[..., 0] < 12) | (hsv[..., 0] > 170)) & (hsv[..., 1] > 115)
    # Small red tail-lamp shards cross in front of the wheel after contact.
    protect = cv2.GaussianBlur(red_fragment.astype(np.float32), (0, 0), 1.0)
    alpha = np.clip(annulus * 0.88 * (1.0 - protect), 0, 0.88)
    output = source.astype(np.float32) * (1.0 - alpha[..., None]) + rendered * alpha[..., None]

    result = frame.copy()
    result[y0:y1, x0:x1] = np.clip(output, 0, 255).astype(np.uint8)
    return result


def make_sheet(source: Path, repaired: Path, target: Path) -> None:
    indexes = [0, 12, 24, 36, 48, 60, 72, 84, 96, 108, 120, 132, 143]
    rows = []
    captures = [cv2.VideoCapture(str(source)), cv2.VideoCapture(str(repaired))]
    for frame_index in indexes:
        pair = []
        for cap, label in zip(captures, ("before", "after")):
            cap.set(cv2.CAP_PROP_POS_FRAMES, frame_index)
            ok, frame = cap.read()
            if not ok:
                raise RuntimeError(f"Cannot read frame {frame_index}")
            crop = frame[470:710, 760:1320]
            crop = cv2.resize(crop, (448, 192), interpolation=cv2.INTER_AREA)
            cv2.putText(
                crop,
                f"{label}  f{frame_index:03d}",
                (8, 22),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.56,
                (245, 245, 245),
                2,
                cv2.LINE_AA,
            )
            pair.append(crop)
        rows.append(np.hstack(pair))
    for cap in captures:
        cap.release()
    cv2.imwrite(str(target), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 92])


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--report", type=Path, required=True)
    parser.add_argument("--sheet", type=Path, required=True)
    args = parser.parse_args()

    capture = cv2.VideoCapture(str(args.source))
    capture.set(cv2.CAP_PROP_N_THREADS, 2)
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if len(frames) != 144:
        raise ValueError(f"Expected 144 frames, found {len(frames)}")

    track, confidence = track_wheel(frames)
    # Engineering estimate from the structural solver, eased across the visible impact.
    velocity = np.interp(np.arange(144), [0, 14, 70, 143], [21.5, 21.5, 16.0, 14.6])
    radians_per_frame = velocity / WHEEL_RADIUS_M / FPS
    phase = np.cumsum(radians_per_frame) - radians_per_frame

    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.report.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="breakwater-wheel-") as temporary:
        picture = Path(temporary) / "picture.mp4"
        writer = cv2.VideoWriter(str(picture), cv2.VideoWriter_fourcc(*"avc1"), FPS, (1344, 768))
        if not writer.isOpened():
            picture = Path(temporary) / "picture.avi"
            writer = cv2.VideoWriter(str(picture), cv2.VideoWriter_fourcc(*"MJPG"), FPS, (1344, 768))
        if not writer.isOpened():
            raise RuntimeError("No local video writer is available")
        for index, frame in enumerate(frames):
            writer.write(
                repair_frame(
                    frame,
                    *track[index],
                    phase[index],
                    radians_per_frame[index] * SHUTTER_FRACTION,
                )
            )
        writer.release()
        subprocess.run(
            [
                "ffmpeg",
                "-hide_banner",
                "-loglevel",
                "error",
                "-nostdin",
                "-y",
                "-threads",
                "2",
                "-i",
                str(picture),
                "-i",
                str(args.source),
                "-map",
                "0:v:0",
                "-map",
                "1:a:0",
                "-c:v",
                "libx264",
                "-preset",
                "slow",
                "-crf",
                "15",
                "-pix_fmt",
                "yuv420p",
                "-c:a",
                "copy",
                "-movflags",
                "+faststart",
                "-map_metadata",
                "-1",
                str(args.output),
            ],
            check=True,
        )

    make_sheet(args.source, args.output, args.sheet)
    repaired_capture = cv2.VideoCapture(str(args.output))
    repaired_count = 0
    dark_frames = 0
    repeated_frames = 0
    previous = None
    while True:
        ok, image = repaired_capture.read()
        if not ok:
            break
        repaired_count += 1
        dark_frames += int(float(image.mean()) < 3.0)
        if previous is not None:
            repeated_frames += int(np.array_equal(previous, image))
        previous = image
    repaired_capture.release()
    residual = track - np.asarray(
        [
            detect_candidates(frame)[0] if detect_candidates(frame) else tuple(track[i])
            for i, frame in enumerate(frames)
        ]
    )
    receipt = {
        "source": str(args.source),
        "source_sha256": sha256(args.source),
        "output": str(args.output),
        "output_sha256": sha256(args.output),
        "frames": repaired_count,
        "fps": FPS,
        "size": [1344, 768],
        "black_frames": dark_frames,
        "consecutive_duplicate_frames": repeated_frames,
        "track_detection_ratio": round(float(confidence.mean()), 6),
        "track_median_residual_px": round(float(np.median(np.linalg.norm(residual[:, :2], axis=1))), 4),
        "rim_radius_px": [round(float(track[:, 2].min()), 3), round(float(track[:, 2].max()), 3)],
        "speed_mps": [round(float(velocity.min()), 3), round(float(velocity.max()), 3)],
        "angular_step_rad_per_frame": [
            round(float(radians_per_frame.min()), 4),
            round(float(radians_per_frame.max()), 4),
        ],
        "shutter_fraction": SHUTTER_FRACTION,
        "shutter_samples": SHUTTER_SAMPLES,
        "synthetic_region": "inner spoke annulus 0.265R to 0.625R",
    }
    args.report.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(receipt, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
