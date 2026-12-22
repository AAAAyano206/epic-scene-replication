#!/usr/bin/env python3
"""Apply a contact-aware photographic exposure to one aligned four-second take.

The generated 24 fps frame remains the centre exposure sample.  Motion comes
from the matching 120 Hz physical plate.  The program integrates two short
trajectory-derived subframes, rejects inconsistent flow, and limits exposure
per physical part.  It does not interpolate delivery frames or alter the
centre-time pose.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess as sp
from pathlib import Path

import cv2 as cv
import numpy as np


WIDTH, HEIGHT = 1344, 624
DELIVERY_FPS, PHYSICAL_FPS = 24, 120
DELIVERY_FRAMES, PHYSICAL_FRAMES = 96, 480


def video(path: Path, fps: int, frames: int) -> cv.VideoCapture:
    cap = cv.VideoCapture(str(path))
    if not cap.isOpened():
        raise RuntimeError(f"cannot open {path}")
    got = (
        int(round(cap.get(cv.CAP_PROP_FPS))),
        int(cap.get(cv.CAP_PROP_FRAME_COUNT)),
        int(cap.get(cv.CAP_PROP_FRAME_WIDTH)),
        int(cap.get(cv.CAP_PROP_FRAME_HEIGHT)),
    )
    assert got == (fps, frames, WIDTH, HEIGHT), (path, got)
    return cap


def sha256(path: Path) -> str:
    with path.open("rb") as handle:
        return hashlib.file_digest(handle, "sha256").hexdigest()


def output_writer(path: Path) -> sp.Popen:
    path.parent.mkdir(parents=True, exist_ok=True)
    return sp.Popen(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y", "-f", "rawvideo",
            "-pix_fmt", "bgr24", "-s", f"{WIDTH}x{HEIGHT}", "-r", "24",
            "-i", "-", "-an", "-threads", "3", "-c:v", "libx264",
            "-preset", "fast", "-crf", "13", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_trc", "bt709",
            "-color_primaries", "bt709", "-movflags", "+faststart", str(path),
        ],
        stdin=sp.PIPE,
    )


def grey_half(image: np.ndarray) -> np.ndarray:
    grey = cv.cvtColor(image, cv.COLOR_BGR2GRAY)
    return cv.resize(grey, (WIDTH // 2, HEIGHT // 2), interpolation=cv.INTER_AREA)


def read_physical(path: Path) -> tuple[list[np.ndarray], list[np.ndarray]]:
    """Keep 120 Hz greys and only the 96 delivery-time colour samples."""
    cap = video(path, PHYSICAL_FPS, PHYSICAL_FRAMES)
    greys: list[np.ndarray] = []
    centres: list[np.ndarray] = []
    for index in range(PHYSICAL_FRAMES):
        ok, image = cap.read()
        if not ok:
            raise RuntimeError(f"physical decode failed at {index}")
        greys.append(grey_half(image))
        if index % 5 == 0:
            centres.append(image)
    cap.release()
    assert len(centres) == DELIVERY_FRAMES
    return greys, centres


def backwards_flow(target: np.ndarray, centre: np.ndarray) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return target-pixel to centre-pixel flow and round-trip confidence."""
    params = dict(pyr_scale=0.5, levels=4, winsize=25, iterations=3, poly_n=7, poly_sigma=1.35, flags=0)
    backward = cv.calcOpticalFlowFarneback(target, centre, None, **params)
    forward = cv.calcOpticalFlowFarneback(centre, target, None, **params)
    hh, ww = centre.shape
    gx, gy = np.meshgrid(np.arange(ww, dtype=np.float32), np.arange(hh, dtype=np.float32))
    bx, by = gx + backward[..., 0], gy + backward[..., 1]
    rx = cv.remap(forward[..., 0], bx, by, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)
    ry = cv.remap(forward[..., 1], bx, by, cv.INTER_LINEAR, borderMode=cv.BORDER_REPLICATE)
    error = np.hypot(backward[..., 0] + rx, backward[..., 1] + ry)
    confidence = np.clip(1.0 - error / 1.45, 0.0, 1.0)
    return backward, confidence, error


def car_motion(ids: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Derive a dimensionless impact score and image direction from police silhouettes."""
    centres, angles, areas = [], [], []
    for mask in ids == 4:
        yy, xx = np.where(mask)
        if len(xx) < 32:
            raise RuntimeError("police mask is missing")
        x, y = float(xx.mean()), float(yy.mean())
        covariance = np.cov(np.stack([xx - x, yy - y]))
        vector = np.linalg.eigh(covariance)[1][:, -1]
        centres.append([x, y])
        angles.append(np.arctan2(vector[1], vector[0]))
        areas.append(len(xx))
    centres = np.asarray(centres, np.float32)
    angles = np.unwrap(2 * np.asarray(angles, np.float32)) / 2
    areas = np.asarray(areas, np.float32)
    acceleration = np.gradient(np.gradient(centres, axis=0), axis=0)
    angular = np.gradient(np.gradient(angles))[:, None] * 28.0
    area = (np.gradient(np.gradient(np.log(areas + 1))) * 70.0)[:, None]
    raw = np.linalg.norm(acceleration, axis=1) + np.abs(angular[:, 0]) + np.abs(area[:, 0])
    baseline = np.percentile(raw, 30)
    high = max(np.percentile(raw, 94), baseline + 1e-5)
    score = np.clip((raw - baseline) / (high - baseline), 0.0, 1.0)
    score = cv.GaussianBlur(score.reshape(-1, 1), (1, 0), 0.8).ravel()
    norm = np.linalg.norm(acceleration, axis=1, keepdims=True)
    direction = acceleration / np.maximum(norm, 1e-5)
    time_30 = np.arange(len(ids)) / 30.0
    time_24 = np.arange(DELIVERY_FRAMES) / 24.0
    sampled_score = np.interp(time_24, time_30, score)
    sampled_direction = np.stack(
        [np.interp(time_24, time_30, direction[:, axis]) for axis in range(2)], axis=1
    )
    return sampled_score.astype(np.float32), sampled_direction.astype(np.float32)


def plate_mask(image: np.ndarray, car: np.ndarray) -> np.ndarray:
    """Locate the plate colour in the aligned physical car, or safely return empty."""
    blue, green, red = cv.split(image.astype(np.float32))
    key = (
        car & (blue - red > 22) & (green - red > 12) & (green > 79)
        & (blue - green > 1) & (blue - green < 32)
    ).astype(np.uint8)
    key = cv.morphologyEx(key, cv.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    contours = cv.findContours(key, cv.RETR_EXTERNAL, cv.CHAIN_APPROX_SIMPLE)[0]
    plausible = []
    for contour in contours:
        (_, _), size, _ = cv.minAreaRect(contour)
        long, short = max(size), min(size)
        if 20 < long < 150 and short > 5 and 1.7 < long / short < 4.8:
            plausible.append(contour)
    out = np.zeros(car.shape, np.float32)
    if not plausible:
        return out
    contour = max(plausible, key=cv.contourArea)
    cv.fillConvexPoly(out, cv.convexHull(contour), 1.0)
    out = cv.dilate(out, np.ones((9, 9), np.uint8))
    return cv.GaussianBlur(out, (0, 0), 1.1)


def part_maps(ids: np.ndarray, parts: np.ndarray, plate: np.ndarray) -> tuple[np.ndarray, np.ndarray, dict[str, np.ndarray]]:
    car = ids == 4
    regions = {
        "background": ~car,
        "tyre_rim": (parts == 1) | (parts == 2),
        "underbody": parts == 3,
        "glass": parts == 4,
        "shell": parts == 5,
        "plate": plate > 0.08,
    }
    # Full-resolution displacement strength.  A tracked body stays crisp while
    # road, facades, fragments and spinning wheel surfaces receive more exposure.
    strength = np.full(car.shape, 0.72, np.float32)
    strength[car] = 0.22
    strength[regions["tyre_rim"]] = 0.58
    strength[regions["underbody"]] = 0.34
    strength[regions["glass"]] = 0.20
    strength[regions["shell"]] = 0.16
    strength = cv.GaussianBlur(strength, (0, 0), 1.2)
    strength *= 1.0 - 0.97 * plate
    # Limit each 8.33 ms subframe displacement.  This prevents a wrong physical
    # edge from becoming a second generated vehicle outline.
    maximum = np.full(car.shape, 4.2, np.float32)
    maximum[car] = 1.1
    maximum[regions["tyre_rim"]] = 2.8
    maximum[regions["underbody"]] = 1.8
    maximum[regions["glass"] | regions["shell"]] = 0.9
    maximum[regions["plate"]] = 0.12
    return strength, maximum, regions


def scaled_flow(
    flow_half: np.ndarray,
    strength: np.ndarray,
    maximum: np.ndarray,
    shutter_scale: float,
    direction: np.ndarray,
    impact: float,
    offset: int,
) -> tuple[np.ndarray, np.ndarray]:
    strength_half = cv.resize(strength, (WIDTH // 2, HEIGHT // 2), interpolation=cv.INTER_AREA)
    maximum_half = cv.resize(maximum, (WIDTH // 2, HEIGHT // 2), interpolation=cv.INTER_AREA) / 2.0
    flow = flow_half * (strength_half * shutter_scale)[..., None]
    magnitude = np.linalg.norm(flow, axis=2)
    flow *= np.minimum(1.0, maximum_half / np.maximum(magnitude, 1e-5))[..., None]
    # A sub-pixel, exposure-only response to projected vehicle acceleration.
    # Opposite shutter samples cancel at the centre time, so this cannot create
    # a frame-to-frame camera-position walk.
    impulse_full = min(0.55, 0.55 * impact)
    flow += (offset * impulse_full * direction / 2.0).reshape(1, 1, 2)
    return flow, magnitude * 2.0


def warp(image: np.ndarray, flow_half: np.ndarray) -> np.ndarray:
    flow = cv.resize(flow_half, (WIDTH, HEIGHT), interpolation=cv.INTER_LINEAR) * 2.0
    gx, gy = np.meshgrid(np.arange(WIDTH, dtype=np.float32), np.arange(HEIGHT, dtype=np.float32))
    return cv.remap(image, gx + flow[..., 0], gy + flow[..., 1], cv.INTER_CUBIC, borderMode=cv.BORDER_REPLICATE)


def run(args: argparse.Namespace) -> dict:
    physical = args.dynamics / "base-120.mp4"
    ids_path, parts_path = args.dynamics / "ids.npz", args.dynamics / "parts.npz"
    for item in (physical, ids_path, parts_path, args.picture_24):
        if not item.is_file():
            raise FileNotFoundError(item)
    greys, centres = read_physical(physical)
    ids = np.load(ids_path, allow_pickle=False)["ids"]
    parts = np.load(parts_path, allow_pickle=False)["parts"]
    assert ids.shape == parts.shape == (120, HEIGHT, WIDTH)
    indexed_ids, indexed_parts = ids, parts
    indexed_ids_path, indexed_parts_path = ids_path, parts_path
    if args.indexed:
        indexed_ids_path = args.indexed / "ids-24.npz"
        indexed_parts_path = args.indexed / "parts-24.npz"
        indexed_ids = np.load(indexed_ids_path, allow_pickle=False)["ids"]
        indexed_parts = np.load(indexed_parts_path, allow_pickle=False)["parts"]
        assert indexed_ids.shape == indexed_parts.shape == (DELIVERY_FRAMES, HEIGHT, WIDTH)
    impact, direction = car_motion(ids)
    picture = video(args.picture_24, DELIVERY_FPS, DELIVERY_FRAMES)
    encoder = output_writer(args.output)
    assert encoder.stdin is not None
    rows, seen = [], set()
    for frame in range(DELIVERY_FRAMES):
        ok, image = picture.read()
        if not ok:
            raise RuntimeError(f"picture decode failed at {frame}")
        if args.indexed:
            instance, part = indexed_ids[frame], indexed_parts[frame]
        else:
            control = min(119, (5 * frame + 2) // 4)
            instance, part = ids[control], parts[control]
        plate = plate_mask(centres[frame], instance == 4)
        strength, maximum, regions = part_maps(instance, part, plate)
        centre = frame * 5
        numerator = image.astype(np.float32) * 4.0
        denominator = np.full((HEIGHT, WIDTH, 1), 4.0, np.float32)
        dynamic_shutter = 0.82 + 0.43 * float(impact[frame])
        flow_p90, valid, roundtrip, displacements = [], [], [], []
        # There is no physical sample before frame zero.  Keep the opening
        # centre sample exact instead of creating a one-sided shutter bias.
        offsets = () if frame == 0 else (-1, 1)
        for offset in offsets:
            target = int(np.clip(centre + offset, 0, PHYSICAL_FRAMES - 1))
            if target == centre:
                continue
            flow, confidence_half, error = backwards_flow(greys[target], greys[centre])
            flow, original_magnitude = scaled_flow(
                flow, strength, maximum, dynamic_shutter, direction[frame], float(impact[frame]), offset
            )
            moved = warp(image, flow).astype(np.float32)
            confidence = cv.resize(confidence_half, (WIDTH, HEIGHT), interpolation=cv.INTER_LINEAR)
            confidence = cv.GaussianBlur(confidence, (0, 0), 0.9)
            # Plate identity is always the centre exposure sample.
            confidence *= 1.0 - plate
            numerator += moved * confidence[..., None]
            denominator += confidence[..., None]
            flow_p90.append(float(np.percentile(original_magnitude, 90)))
            valid.append(float(np.mean(confidence_half > 0.25)))
            roundtrip.append(float(np.percentile(error * 2.0, 90)))
            displacements.append(float(np.percentile(np.linalg.norm(flow, axis=2) * 2.0, 99)))
        result = np.clip(numerator / np.maximum(denominator, 1e-5), 0, 255).astype(np.uint8)
        encoder.stdin.write(result.tobytes())
        seen.add(hashlib.sha256(result.tobytes()).digest())
        difference = cv.cvtColor(cv.absdiff(image, result), cv.COLOR_BGR2GRAY)
        region_data = {}
        for name, mask in regions.items():
            region_data[name] = round(float(difference[mask].mean()), 4) if mask.any() else None
        rows.append(
            {
                "frame": frame,
                "time_seconds": round(frame / DELIVERY_FPS, 6),
                "impact_score": round(float(impact[frame]), 6),
                "effective_shutter_degrees": round(144.0 * dynamic_shutter, 3),
                "source_flow_p90_px_per_8_33ms": round(float(np.mean(flow_p90)), 4) if flow_p90 else 0.0,
                "applied_displacement_p99_px": round(float(np.mean(displacements)), 4) if displacements else 0.0,
                "valid_fraction": round(float(np.mean(valid)), 6) if valid else 1.0,
                "roundtrip_error_p90_px": round(float(np.mean(roundtrip)), 4) if roundtrip else 0.0,
                "plate_pixels": int(np.count_nonzero(plate > 0.5)),
                "mean_absolute_change": region_data,
            }
        )
        if frame % 24 == 0:
            print(f"exposure {frame:02d}/{DELIVERY_FRAMES}", flush=True)
    picture.release()
    encoder.stdin.close()
    if encoder.wait() != 0:
        raise RuntimeError("ffmpeg failed")
    report = {
        "schema": "bearing-contact-camera-v1",
        "picture": {"sha256": sha256(args.picture_24), "fps": 24, "frames": 96},
        "physical": {"sha256": sha256(physical), "fps": 120, "frames": 480},
        "ids_sha256": sha256(ids_path),
        "parts_sha256": sha256(parts_path),
        "indexed_ids_sha256": sha256(indexed_ids_path),
        "indexed_parts_sha256": sha256(indexed_parts_path),
        "output": {"sha256": sha256(args.output), "fps": 24, "frames": 96, "distinct_source_frames_written": len(seen)},
        "method": {
            "centre_sample": "unchanged generated 24 fps frame",
            "subframes": [-1, 1],
            "physical_sample_interval_seconds": 1 / 120,
            "base_shutter_degrees": 144,
            "effective_shutter_range_degrees": [round(144 * 0.82, 3), round(144 * 1.25, 3)],
            "impact_response": "exposure-only subpixel response from projected police silhouette acceleration",
            "identity_protection": "part-specific flow limits and centre-sample plate mask",
            "delivery_interpolation": False,
            "mask_sampling": "exact 24 fps index" if args.indexed else "nearest 30 fps control sample",
        },
        "summary": {
            "impact_peak_frame": int(np.argmax(impact)),
            "impact_peak_seconds": round(float(np.argmax(impact) / 24), 6),
            "valid_fraction_mean": round(float(np.mean([row["valid_fraction"] for row in rows])), 6),
            "applied_displacement_p99_mean_px": round(float(np.mean([row["applied_displacement_p99_px"] for row in rows])), 4),
            "applied_displacement_p99_max_px": round(float(np.max([row["applied_displacement_p99_px"] for row in rows])), 4),
            "plate_detected_frames": int(sum(row["plate_pixels"] > 0 for row in rows)),
        },
        "frames": rows,
        "limits": [
            "The generated picture has one appearance sample per delivery frame; subframes are physical-flow warps.",
            "The exposure changes visible motion but cannot repair dynamics, topology, reflections or material identity.",
            "Masks describe visible surfaces only; an occluded wheel cannot be certified by this process.",
            "The impact response acts only inside the shutter interval and does not simulate a camera rig or suspension.",
        ],
    }
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(report, indent=2) + "\n")
    return report


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--picture-24", type=Path, required=True)
    parser.add_argument("--dynamics", type=Path, required=True)
    parser.add_argument("--indexed", type=Path, help="optional directory containing ids-24.npz and parts-24.npz")
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    report = run(args)
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    cv.setNumThreads(1)
    main()
