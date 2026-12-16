#!/usr/bin/env python3
"""Rebuild shot 89 with a world-fixed barrier and retained impact evidence.

The repaired wall is reconstructed from the shot's own opening frames.  The
vehicle remains the foreground plate, including the prior structural warp and
the debris already simulated from the first observed contact.  No frame is
inserted, removed, blended with another time, or retimed.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-structure/outputs/impact-held.mp4"
WIDE_REFERENCE = ROOT / "research/2026-12-16-structure/outputs/roll-wide.mp4"
FRAGMENT_CONFIG = ROOT / "research/2026-12-16-impact/fragments/calibration.json"
STRUCTURE_LOG = ROOT / "research/2026-12-16-structure/logs/impact.json"
FPS = 24
FRAME_COUNT = 226
WIDTH = 1344
HEIGHT = 768
OUTPUT_WIDTH = 1638
ACTIVE_FIRST = 96
FULL_REPAIR = 108


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def smoothstep(value: np.ndarray | float) -> np.ndarray | float:
    value = np.clip(value, 0.0, 1.0)
    return value * value * (3.0 - 2.0 * value)


def interpolate_polygon(frame: int, keyframes: dict[str, list[list[int]]]) -> np.ndarray:
    keys = sorted(int(key) for key in keyframes)
    if frame <= keys[0]:
        return np.asarray(keyframes[str(keys[0])], np.float32)
    if frame >= keys[-1]:
        return np.asarray(keyframes[str(keys[-1])], np.float32)
    upper = next(key for key in keys if key >= frame)
    lower = keys[keys.index(upper) - 1]
    amount = (frame - lower) / (upper - lower)
    first = np.asarray(keyframes[str(lower)], np.float32)
    second = np.asarray(keyframes[str(upper)], np.float32)
    return first * (1.0 - amount) + second * amount


def opening_plate(path: Path) -> np.ndarray:
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    frames = []
    for _ in range(5):
        ok, frame = capture.read()
        if not ok:
            raise RuntimeError("cannot read the five opening plate frames")
        frames.append(frame)
    capture.release()
    return np.uint8(np.median(np.stack(frames).astype(np.float32), axis=0))


def geometry_masks() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return face, bevel, end-face and road-contact geometry masks."""
    face = np.zeros((HEIGHT, WIDTH), np.uint8)
    # This follows the actual barrier visible in frames 0..4.  Unlike the old
    # repair, its left edge does not move with the car or converge to x=1204.
    cv2.fillConvexPoly(
        face,
        np.int32(((997, 421), (WIDTH - 1, 421), (WIDTH - 1, HEIGHT - 1),
                  (976, HEIGHT - 1), (961, 705), (981, 640))),
        255,
        cv2.LINE_AA,
    )
    bevel = np.zeros_like(face)
    cv2.fillConvexPoly(
        bevel,
        np.int32(((992, 413), (WIDTH - 1, 413), (WIDTH - 1, 432), (997, 432))),
        255,
        cv2.LINE_AA,
    )
    # The narrow return plane is the visible thickness at the near end.  It is
    # intentionally small and fixed, not a soft diagonal extending to frame bottom.
    end_face = np.zeros_like(face)
    cv2.fillConvexPoly(
        end_face,
        np.int32(((979, 425), (998, 421), (982, 640), (961, 705),
                  (949, 691), (965, 635))),
        255,
        cv2.LINE_AA,
    )
    contact = np.zeros_like(face)
    cv2.fillConvexPoly(
        contact,
        np.int32(((965, 630), (1005, 632), (989, HEIGHT - 1), (884, HEIGHT - 1),
                  (937, 694))),
        255,
        cv2.LINE_AA,
    )
    contact = cv2.GaussianBlur(contact, (0, 0), 15.0)
    return face, bevel, end_face, contact


def foreground_mask(
    frame: np.ndarray,
    plate: np.ndarray,
    frame_number: int,
    polygons: dict[str, list[list[int]]],
) -> np.ndarray:
    """Recover only vehicle pixels in front of the reconstructed wall."""
    polygon = np.int32(np.round(interpolate_polygon(frame_number, polygons)))
    current_gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY).astype(np.float32)
    plate_gray = cv2.cvtColor(plate, cv2.COLOR_BGR2GRAY).astype(np.float32)
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    bounds = np.zeros((HEIGHT, WIDTH), np.uint8)
    cv2.fillConvexPoly(bounds, polygon, 255, cv2.LINE_AA)
    search = np.uint8(
        (current_gray < 112.0)
        & (np.indices(current_gray.shape)[0] > 45)
        & (np.indices(current_gray.shape)[0] < 710)
        & (np.indices(current_gray.shape)[1] > 145)
        & (np.indices(current_gray.shape)[1] < 1110)
    ) * 255
    search = cv2.morphologyEx(search, cv2.MORPH_CLOSE, np.ones((11, 11), np.uint8))
    count, labels, stats, _ = cv2.connectedComponentsWithStats(search, 8)
    candidates = [index for index in range(1, count) if stats[index, cv2.CC_STAT_AREA] > 5000]
    if not candidates:
        region = bounds
    else:
        largest = max(candidates, key=lambda index: stats[index, cv2.CC_STAT_AREA])
        region = np.uint8(labels == largest) * 255
        region = cv2.dilate(region, np.ones((17, 17), np.uint8))
        region = cv2.bitwise_and(region, bounds)
    darker = smoothstep((plate_gray - current_gray - 8.0) / 52.0)
    black_body = smoothstep((132.0 - current_gray) / 62.0)
    cool_reflection = smoothstep((frame[..., 0].astype(np.float32) - frame[..., 2] - 5.0) / 35.0)
    chroma = smoothstep((hsv[..., 1].astype(np.float32) - 28.0) / 78.0)
    material = np.maximum(darker, black_body * np.maximum(0.48, cool_reflection * chroma))
    alpha = material * (region.astype(np.float32) / 255.0)
    # By frame 128 the body has cleared the fixed wall in the photographed
    # plate.  Suppressing the mask after that point prevents long cyan source
    # streaks and road debris from being pasted onto the concrete face.
    alpha *= 1.0 - float(smoothstep((frame_number - 122.0) / 6.0))
    # The expansion carries the photographed motion blur with the car.  The
    # connected component prevents the distant black/yellow curb from being
    # misclassified as foreground damage on the wall.
    alpha = cv2.dilate(np.uint8(np.clip(alpha * 255.0, 0, 255)), np.ones((5, 5), np.uint8))
    return cv2.GaussianBlur(alpha, (0, 0), 2.2).astype(np.float32) / 255.0


def color_match(plate: np.ndarray, frame: np.ndarray) -> np.ndarray:
    """Follow the surviving curb illumination without inventing new texture."""
    roi = np.s_[430:500, 1120:1328]
    plate_hsv = cv2.cvtColor(plate[roi], cv2.COLOR_BGR2HSV)
    frame_hsv = cv2.cvtColor(frame[roi], cv2.COLOR_BGR2HSV)
    plate_yellow = (plate_hsv[..., 0] > 13) & (plate_hsv[..., 0] < 43) & (plate_hsv[..., 1] > 65)
    frame_yellow = (frame_hsv[..., 0] > 13) & (frame_hsv[..., 0] < 43) & (frame_hsv[..., 1] > 65)
    if np.count_nonzero(frame_yellow) < 80:
        ratios = np.ones(3, np.float32)
    else:
        source_median = np.median(plate[roi][plate_yellow], axis=0).astype(np.float32)
        target_median = np.median(frame[roi][frame_yellow], axis=0).astype(np.float32)
        ratios = np.clip(target_median / np.maximum(source_median, 1.0), 0.91, 1.09)
    return np.uint8(np.clip(plate.astype(np.float32) * ratios, 0, 255))


def wall_repair(
    frame: np.ndarray,
    plate: np.ndarray,
    frame_number: int,
    polygons: dict[str, list[list[int]]],
    detailed: bool,
) -> tuple[np.ndarray, dict[str, float]]:
    if frame_number < ACTIVE_FIRST:
        return frame, {"temporal": 0.0, "wall_pixels": 0.0, "foreground_pixels": 0.0}
    face, bevel, end_face, contact = geometry_masks()
    temporal = float(smoothstep((frame_number - ACTIVE_FIRST) / (FULL_REPAIR - ACTIVE_FIRST)))
    held = color_match(plate, frame)
    wall_alpha = cv2.GaussianBlur(face, (0, 0), 1.25).astype(np.float32) / 255.0
    if detailed:
        # Preserve the photographed concrete, then articulate planes through
        # bounded illumination only.  No synthetic flat-color polygon is used.
        bevel_f = cv2.GaussianBlur(bevel, (0, 0), 0.8).astype(np.float32) / 255.0
        end_f = cv2.GaussianBlur(end_face, (0, 0), 1.0).astype(np.float32) / 255.0
        held_f = held.astype(np.float32)
        held_f *= (1.0 + 0.065 * bevel_f[..., None])
        held_f *= (1.0 - 0.18 * end_f[..., None])
        held = np.uint8(np.clip(held_f, 0, 255))
        wall_alpha = np.maximum(wall_alpha, 0.84 * bevel_f)
        # The road-side shadow is under the wall edge.  It follows the fixed
        # wall geometry and never follows the vehicle silhouette.
        road_shadow = (contact.astype(np.float32) / 255.0) * temporal * 0.18
        shadowed = frame.astype(np.float32) * (1.0 - road_shadow[..., None])
        frame = np.uint8(np.clip(shadowed, 0, 255))
    alpha = wall_alpha * temporal
    composed = frame.astype(np.float32) * (1.0 - alpha[..., None]) + held.astype(np.float32) * alpha[..., None]
    foreground = foreground_mask(frame, held, frame_number, polygons)
    foreground *= alpha
    composed = composed * (1.0 - foreground[..., None]) + frame.astype(np.float32) * foreground[..., None]
    return np.uint8(np.clip(composed, 0, 255)), {
        "temporal": round(temporal, 4),
        "wall_pixels": float(np.count_nonzero(alpha > 0.05)),
        "foreground_pixels": float(np.count_nonzero(foreground > 0.05)),
    }


def wide_map() -> tuple[np.ndarray, np.ndarray]:
    side = (OUTPUT_WIDTH - WIDTH) / 2.0
    yy, xx = np.mgrid[:HEIGHT, :OUTPUT_WIDTH].astype(np.float32)
    source_x = xx - side
    stretch = (np.maximum(np.abs(source_x - 671.5) - 500.0, 0.0) / (671.5 + side - 500.0)) ** 2
    mapped_x = source_x - np.sign(source_x - 671.5) * side * stretch
    return mapped_x, yy


def render(output: Path, detailed: bool) -> list[dict[str, float]]:
    plate = opening_plate(SOURCE)
    polygons = json.loads(FRAGMENT_CONFIG.read_text())["vehicle_occlusion_polygons"]
    mapped_x, mapped_y = wide_map()
    capture = cv2.VideoCapture(str(SOURCE), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    observed = (
        int(capture.get(cv2.CAP_PROP_FRAME_WIDTH)),
        int(capture.get(cv2.CAP_PROP_FRAME_HEIGHT)),
        int(round(capture.get(cv2.CAP_PROP_FPS))),
        int(capture.get(cv2.CAP_PROP_FRAME_COUNT)),
    )
    if observed != (WIDTH, HEIGHT, FPS, FRAME_COUNT):
        raise ValueError(f"unexpected source {observed}")
    process = subprocess.Popen(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y",
            "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{OUTPUT_WIDTH}x{HEIGHT}",
            "-r", str(FPS), "-i", "-", "-an", "-c:v", "libx264", "-threads", "2",
            "-preset", "fast", "-crf", "12", "-pix_fmt", "yuv420p", "-movflags", "+faststart",
            str(output),
        ],
        stdin=subprocess.PIPE,
    )
    records = []
    for frame_number in range(FRAME_COUNT):
        ok, frame = capture.read()
        if not ok:
            raise RuntimeError(f"decode ended at frame {frame_number}")
        repaired, observation = wall_repair(frame, plate, frame_number, polygons, detailed)
        wide = cv2.remap(repaired, mapped_x, mapped_y, cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)
        if process.stdin is None:
            raise RuntimeError("encoder pipe is unavailable")
        process.stdin.write(wide.tobytes())
        records.append({"frame": frame_number, **observation})
    if capture.read()[0]:
        raise RuntimeError("source has more than 226 frames")
    capture.release()
    if process.stdin is None:
        raise RuntimeError("encoder pipe is unavailable")
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError("video encoding failed")
    return records


def probe(path: Path) -> dict[str, object]:
    return json.loads(
        subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height,r_frame_rate,nb_frames,duration",
                "-of", "json", str(path),
            ]
        )
    )["streams"][0]


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pass1", action="store_true", help="render the geometry-only first pass")
    args = parser.parse_args()
    cv2.setNumThreads(1)
    output = HERE / ("pass1.mp4" if args.pass1 else "roll.mp4")
    records = render(output, detailed=not args.pass1)
    report = {
        "question": "Can shot 89 retain a fixed, thick yellow barrier and trace debris to observed contact without changing time?",
        "pass": 1 if args.pass1 else 2,
        "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": digest(SOURCE),
        "wide_reference_sha256": digest(WIDE_REFERENCE),
        "fragment_config_sha256": digest(FRAGMENT_CONFIG),
        "structure_log_sha256": digest(STRUCTURE_LOG),
        "output": output.name,
        "output_sha256": digest(output),
        "probe": probe(output),
        "active_first": ACTIVE_FIRST,
        "full_repair": FULL_REPAIR,
        "geometry": "fixed barrier face, top bevel, return plane and road-contact shadow reconstructed from opening frames",
        "composite": "same-frame vehicle foreground restored over the wall; prior structure deformation and contact-seeded debris retained",
        "not_claimed": "no shell fracture, concrete fracture, tyre model or new material-break simulation",
        "samples": [records[index] for index in (0, 95, 96, 103, 108, 120, 129, 160, 225)],
    }
    (HERE / ("pass1.json" if args.pass1 else "roll.json")).write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n"
    )
    print(json.dumps({"output": output.name, "sha256": report["output_sha256"], "probe": report["probe"]}, indent=2))


if __name__ == "__main__":
    main()
