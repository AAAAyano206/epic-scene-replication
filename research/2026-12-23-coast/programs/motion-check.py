#!/usr/bin/env python3
"""Measure whether the overturned car still travels relative to the street.

The detector keeps three observations separate:

* a small vehicle patch that is propagated with a robust partial affine fit;
* a fixed patch of the road at lower right;
* a fixed patch of the building facade at upper left.

All reported values are image-space observations.  They do not estimate world
speed, stopping distance, friction, or vehicle mass.  Their purpose is to
catch a shot in which a following camera, sparks, or traffic keep changing
while the road itself has become nearly static behind the overturned car.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from dataclasses import dataclass
from pathlib import Path

import cv2 as cv
import numpy as np


cv.setNumThreads(1)

WINDOWS = ((48, 59), (60, 71), (72, 83), (84, 95))


@dataclass
class Track:
    dx: float
    dy: float
    detected: int
    retained: int
    fb_median_px: float
    affine: np.ndarray | None = None

    @property
    def reliable(self) -> bool:
        return self.retained >= 12 and self.retained >= 0.38 * self.detected


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def parse_box(text: str) -> tuple[float, float, float, float]:
    values = tuple(float(item) for item in text.split(","))
    if len(values) != 4:
        raise argparse.ArgumentTypeError("box must be x,y,width,height")
    if values[2] <= 0 or values[3] <= 0:
        raise argparse.ArgumentTypeError("box width and height must be positive")
    return values


def box_mask(shape: tuple[int, int], box: np.ndarray) -> np.ndarray:
    height, width = shape
    x, y, w, h = box
    x0 = int(np.clip(np.floor(x), 0, width - 1))
    y0 = int(np.clip(np.floor(y), 0, height - 1))
    x1 = int(np.clip(np.ceil(x + w), x0 + 1, width))
    y1 = int(np.clip(np.ceil(y + h), y0 + 1, height))
    mask = np.zeros(shape, np.uint8)
    mask[y0:y1, x0:x1] = 255
    return mask


def estimate_motion(first: np.ndarray, second: np.ndarray, mask: np.ndarray) -> Track:
    points = cv.goodFeaturesToTrack(
        first,
        maxCorners=280,
        qualityLevel=0.008,
        minDistance=5,
        mask=mask,
        blockSize=5,
    )
    if points is None or len(points) < 12:
        return Track(0.0, 0.0, 0 if points is None else len(points), 0, float("inf"))

    options = dict(
        winSize=(21, 21),
        maxLevel=3,
        criteria=(cv.TERM_CRITERIA_EPS | cv.TERM_CRITERIA_COUNT, 30, 0.01),
    )
    forward, status_f, error = cv.calcOpticalFlowPyrLK(first, second, points, None, **options)
    backward, status_b, _ = cv.calcOpticalFlowPyrLK(second, first, forward, None, **options)
    p = points[:, 0]
    q = forward[:, 0]
    fb = np.linalg.norm(p - backward[:, 0], axis=1)
    good = (
        (status_f[:, 0] > 0)
        & (status_b[:, 0] > 0)
        & np.isfinite(q).all(axis=1)
        & (fb < 0.8)
        & (error[:, 0] < 24)
    )
    if good.sum() < 8:
        return Track(0.0, 0.0, len(points), int(good.sum()), float(np.median(fb[good])) if good.any() else float("inf"))

    delta = q[good] - p[good]
    centre = np.median(delta, axis=0)
    residual = np.linalg.norm(delta - centre, axis=1)
    robust = residual <= max(1.25, float(np.percentile(residual, 72)))
    src, dst = p[good][robust], q[good][robust]
    centre = np.median(dst - src, axis=0)
    affine = None
    if len(src) >= 8:
        affine, inliers = cv.estimateAffinePartial2D(
            src,
            dst,
            method=cv.RANSAC,
            ransacReprojThreshold=1.4,
            maxIters=600,
            confidence=0.995,
            refineIters=10,
        )
        if affine is not None and inliers is not None and int(inliers.sum()) < 8:
            affine = None
    return Track(
        float(centre[0]),
        float(centre[1]),
        len(points),
        len(src),
        float(np.median(fb[good][robust])),
        affine,
    )


def propagate_box(box: np.ndarray, track: Track, shape: tuple[int, int]) -> np.ndarray:
    x, y, width, height = box
    corners = np.float32([[x, y], [x + width, y], [x + width, y + height], [x, y + height]])
    if track.affine is not None:
        moved = cv.transform(corners[None], track.affine)[0]
        low, high = moved.min(axis=0), moved.max(axis=0)
        candidate = np.array([low[0], low[1], high[0] - low[0], high[1] - low[1]], np.float32)
        scale = candidate[2:] / box[2:]
        if np.all((scale > 0.88) & (scale < 1.12)):
            box = candidate
        else:
            box[:2] += (track.dx, track.dy)
    else:
        box[:2] += (track.dx, track.dy)

    frame_h, frame_w = shape
    box[2] = np.clip(box[2], 0.13 * frame_w, 0.48 * frame_w)
    box[3] = np.clip(box[3], 0.12 * frame_h, 0.34 * frame_h)
    box[0] = np.clip(box[0], 0, frame_w - box[2])
    box[1] = np.clip(box[1], 0, frame_h - box[3])
    return box


def as_record(frame: int, vehicle: Track, road: Track, facade: Track, box: np.ndarray) -> dict:
    relative_road = np.array([vehicle.dx - road.dx, vehicle.dy - road.dy])
    relative_facade = np.array([vehicle.dx - facade.dx, vehicle.dy - facade.dy])

    def fields(track: Track) -> dict:
        return {
            "dx_px": round(track.dx, 5),
            "dy_px": round(track.dy, 5),
            "speed_px_per_frame": round(float(np.hypot(track.dx, track.dy)), 5),
            "detected": track.detected,
            "retained": track.retained,
            "retained_fraction": round(track.retained / max(track.detected, 1), 5),
            "forward_backward_median_px": None if not np.isfinite(track.fb_median_px) else round(track.fb_median_px, 5),
            "reliable": track.reliable,
        }

    return {
        "from_frame": frame,
        "to_frame": frame + 1,
        "vehicle_box_xywh": [round(float(value), 3) for value in box],
        "vehicle": fields(vehicle),
        "road": fields(road),
        "facade": fields(facade),
        "vehicle_minus_road": {
            "dx_px": round(float(relative_road[0]), 5),
            "dy_px": round(float(relative_road[1]), 5),
            "speed_px_per_frame": round(float(np.linalg.norm(relative_road)), 5),
            "reliable": vehicle.reliable and road.reliable,
        },
        "vehicle_minus_facade": {
            "dx_px": round(float(relative_facade[0]), 5),
            "dy_px": round(float(relative_facade[1]), 5),
            "speed_px_per_frame": round(float(np.linalg.norm(relative_facade)), 5),
            "reliable": vehicle.reliable and facade.reliable,
        },
    }


def vector_summary(rows: list[dict], key: str) -> dict:
    usable = [row[key] for row in rows if row[key].get("reliable", True)]
    if not usable:
        return {"reliable_intervals": 0, "total_intervals": len(rows)}
    vectors = np.array([[row["dx_px"], row["dy_px"]] for row in usable])
    speeds = np.linalg.norm(vectors, axis=1)
    return {
        "reliable_intervals": len(usable),
        "total_intervals": len(rows),
        "median_dx_px_per_frame": round(float(np.median(vectors[:, 0])), 4),
        "median_dy_px_per_frame": round(float(np.median(vectors[:, 1])), 4),
        "median_speed_px_per_frame": round(float(np.median(speeds)), 4),
        "p90_speed_px_per_frame": round(float(np.percentile(speeds, 90)), 4),
        "vector_sum_px": [round(float(value), 3) for value in vectors.sum(axis=0)],
        "path_length_px": round(float(speeds.sum()), 3),
    }


def summarize(records: list[dict]) -> dict:
    windows = {}
    for first, last in WINDOWS:
        rows = [row for row in records if first <= row["from_frame"] < last]
        windows[f"F{first:02d}-{last:02d}"] = {
            key: vector_summary(rows, key)
            for key in ("vehicle", "road", "facade", "vehicle_minus_road", "vehicle_minus_facade")
        }
    all_rows = [row for row in records if row["from_frame"] >= WINDOWS[0][0]]
    result = {
        "windows": windows,
        "whole_F48-F95": {
            key: vector_summary(all_rows, key)
            for key in ("vehicle", "road", "facade", "vehicle_minus_road", "vehicle_minus_facade")
        },
    }
    early, late = windows["F48-59"], windows["F84-95"]
    ratios = {}
    for key in ("road", "facade"):
        before = early[key].get("median_speed_px_per_frame")
        after = late[key].get("median_speed_px_per_frame")
        ratios[key] = None if before in (None, 0) or after is None else round(after / before, 4)
    result["slide_readability"] = {
        "late_road_speed_px_per_frame": late["road"].get("median_speed_px_per_frame"),
        "late_facade_speed_px_per_frame": late["facade"].get("median_speed_px_per_frame"),
        "late_to_early_speed_ratio": ratios,
        "background_motion_collapses": bool(
            ratios["road"] is not None
            and ratios["facade"] is not None
            and ratios["road"] < 0.30
            and ratios["facade"] < 0.30
            and late["road"].get("median_speed_px_per_frame", float("inf")) < 1.0
            and late["facade"].get("median_speed_px_per_frame", float("inf")) < 1.0
        ),
        "interpretation": "If true, the fixed road and facade lose most screen motion by F84-F95; this is a visual stopping cue, not a physical stopping-distance estimate.",
    }
    return result


def self_test() -> dict:
    rng = np.random.default_rng(9652259)
    image = np.zeros((240, 360), np.uint8)
    for x, y, value in zip(rng.integers(15, 345, 250), rng.integers(15, 225, 250), rng.integers(80, 256, 250)):
        cv.circle(image, (int(x), int(y)), 2, int(value), -1)
    image = cv.GaussianBlur(image, (3, 3), 0.5)
    mask = np.full_like(image, 255)
    static = estimate_motion(image, image.copy(), mask)
    wanted = np.array([5.0, -3.0])
    moved = cv.warpAffine(image, np.float32([[1, 0, wanted[0]], [0, 1, wanted[1]]]), image.shape[::-1])
    positive = estimate_motion(image, moved, mask)
    measured = np.array([positive.dx, positive.dy])
    result = {
        "negative_control_static": {"measured_vector_px": [static.dx, static.dy], "speed_px": float(np.hypot(static.dx, static.dy))},
        "positive_control_translation": {"expected_vector_px": wanted.tolist(), "measured_vector_px": measured.round(5).tolist(), "absolute_error_px": float(np.linalg.norm(measured - wanted))},
    }
    assert result["negative_control_static"]["speed_px"] < 0.05
    assert result["positive_control_translation"]["absolute_error_px"] < 0.25
    return result


def inspect(video: Path, label: str, output_dir: Path, vehicle_box: tuple[float, float, float, float] | None) -> dict:
    capture = cv.VideoCapture(str(video))
    if not capture.isOpened():
        raise RuntimeError(f"cannot open {video}")
    frame_count = int(capture.get(cv.CAP_PROP_FRAME_COUNT))
    fps = float(capture.get(cv.CAP_PROP_FPS))
    width = int(capture.get(cv.CAP_PROP_FRAME_WIDTH))
    height = int(capture.get(cv.CAP_PROP_FRAME_HEIGHT))
    if frame_count != 96 or abs(fps - 24.0) > 0.01 or (width, height) != (1344, 624):
        raise ValueError(f"expected 96 frames, 24 fps, 1344x624; got {frame_count}, {fps}, {width}x{height}")

    capture.set(cv.CAP_PROP_POS_FRAMES, WINDOWS[0][0])
    ok, previous_bgr = capture.read()
    if not ok:
        raise RuntimeError("cannot read start frame")
    previous = cv.cvtColor(previous_bgr, cv.COLOR_BGR2GRAY)
    if vehicle_box is None:
        box = np.array([0.15 * width, 0.41 * height, 0.35 * width, 0.30 * height], np.float32)
    else:
        box = np.array(vehicle_box, np.float32)
    start_box = box.copy()
    road_mask = box_mask((height, width), np.array([0.70 * width, 0.60 * height, 0.29 * width, 0.36 * height]))
    facade_mask = box_mask((height, width), np.array([0.01 * width, 0.12 * height, 0.24 * width, 0.34 * height]))
    records = []
    for frame in range(WINDOWS[0][0], WINDOWS[-1][1]):
        ok, current_bgr = capture.read()
        if not ok:
            raise RuntimeError(f"cannot read frame {frame + 1}")
        current = cv.cvtColor(current_bgr, cv.COLOR_BGR2GRAY)
        before_box = box.copy()
        vehicle = estimate_motion(previous, current, box_mask(previous.shape, before_box))
        road = estimate_motion(previous, current, road_mask)
        facade = estimate_motion(previous, current, facade_mask)
        records.append(as_record(frame, vehicle, road, facade, before_box))
        if vehicle.reliable:
            box = propagate_box(box, vehicle, previous.shape)
        previous = current
    capture.release()

    result = {
        "schema": "coast-image-travel-v1",
        "role": "image-space diagnostic; not a world-speed, friction, or stopping-distance estimate",
        "label": label,
        "media": {"file": video.name, "sha256": sha256(video), "frames": frame_count, "fps": fps, "width": width, "height": height},
        "method": {
            "flow": "Shi-Tomasi corners and pyramidal Lucas-Kanade, forward/backward error below 0.8 px",
            "vehicle": "propagated partial-affine patch over the rear body; initialized at F48",
            "road": "fixed lower-right screen region",
            "facade": "fixed upper-left screen region",
            "reliable_interval": "at least 12 retained corners and at least 38% of detected corners",
            "units": "decoded image pixels per source frame",
            "source_frames_per_second": 24,
            "excluded_claims": ["world speed", "stopping distance", "friction", "mass", "physical contact force"],
        },
        "regions": {
            "vehicle_start_box_xywh": start_box.round(3).tolist(),
            "vehicle_end_box_xywh": box.round(3).tolist(),
            "road_box_xywh": [round(value, 3) for value in (0.70 * width, 0.60 * height, 0.29 * width, 0.36 * height)],
            "facade_box_xywh": [round(value, 3) for value in (0.01 * width, 0.12 * height, 0.24 * width, 0.34 * height)],
        },
        **summarize(records),
        "per_transition": records,
    }
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / f"travel-{label}.json"
    target.write_text(json.dumps(result, ensure_ascii=False, indent=1, allow_nan=False) + "\n")
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--label", required=True, help="safe output slug, for example old or candidate")
    parser.add_argument("--output-dir", type=Path, default=Path("research/2026-12-23-coast/evidence"))
    parser.add_argument("--vehicle-box", type=parse_box, help="optional F48 vehicle box as x,y,width,height in pixels")
    args = parser.parse_args()
    if not args.label.replace("-", "").isalnum():
        parser.error("label must contain only letters, numbers, and hyphens")
    test = self_test()
    args.output_dir.mkdir(parents=True, exist_ok=True)
    (args.output_dir / "travel-self-test.json").write_text(json.dumps(test, indent=1) + "\n")
    result = inspect(args.video, args.label, args.output_dir, args.vehicle_box)
    print(json.dumps({"output": f"travel-{args.label}.json", "summary": result["windows"]}, ensure_ascii=False))


if __name__ == "__main__":
    main()
