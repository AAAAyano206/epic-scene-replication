#!/usr/bin/env python3
"""Build a single-shot railway-crossing brake revision from rail-b frames 20..157.

Only the black SUV is revised.  The camera, train, blue car, road, color and
framing remain those of the source.  Vehicle motion uses a rigid cutout plus
independent wheel-hub rotation and a small braking pitch, never a full-frame
2D warp.
"""

from __future__ import annotations

from pathlib import Path
import json
import math
import os
import subprocess

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-rail/outputs/rail-b.mp4"
OUTPUT = HERE / "brake.mp4"
FIRST, LAST = 20, 157
FPS = 24
REF_FRONT_X = 780.0
REF_Y = 310
CROP = (760, 310, 1230, 560)


def _load() -> list[np.ndarray]:
    capture = cv2.VideoCapture(str(SOURCE))
    frames = []
    for number in range(LAST + 1):
        ok, frame = capture.read()
        if not ok:
            raise RuntimeError(f"source ended at frame {number}")
        if number >= FIRST:
            frames.append(frame)
    capture.release()
    if len(frames) != LAST - FIRST + 1:
        raise RuntimeError("wrong source frame count")
    return frames


def _tracking(frames: list[np.ndarray]) -> list[tuple[float, float]]:
    """Measure camera drift in a stable grass patch without warping frames."""
    roi = (850, 0, 1344, 280)
    x0, y0, x1, y1 = roi
    reference = cv2.cvtColor(frames[0][y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32)
    window = cv2.createHanningWindow((x1 - x0, y1 - y0), cv2.CV_32F)
    shifts = []
    for frame in frames:
        value = cv2.cvtColor(frame[y0:y1, x0:x1], cv2.COLOR_BGR2GRAY).astype(np.float32)
        shift, _ = cv2.phaseCorrelate(reference, value, window)
        shifts.append((float(shift[0]), float(shift[1])))
    return shifts


def _reference_alpha(frame: np.ndarray) -> np.ndarray:
    """Segment the clean final SUV with explicit foreground/background seeds."""
    mask = np.full(frame.shape[:2], cv2.GC_BGD, np.uint8)
    outer = np.array(
        [
            [773, 432], [790, 404], [840, 376], [884, 344], [922, 326],
            [1133, 326], [1188, 350], [1212, 395], [1207, 456],
            [1171, 498], [1132, 515], [1025, 524], [943, 549],
            [884, 548], [844, 528], [799, 503], [777, 470],
        ],
        np.int32,
    )
    inner = np.array(
        [
            [794, 428], [848, 384], [891, 347], [932, 332], [1125, 332],
            [1178, 356], [1200, 401], [1192, 458], [1148, 493],
            [1022, 509], [936, 533], [882, 532], [831, 503], [795, 470],
        ],
        np.int32,
    )
    cv2.fillPoly(mask, [outer], cv2.GC_PR_FGD)
    cv2.fillPoly(mask, [inner], cv2.GC_FGD)
    for center, radius in (((908, 493), 48), ((1138, 463), 42)):
        cv2.circle(mask, center, radius, cv2.GC_FGD, -1)
    background = np.zeros((1, 65), np.float64)
    foreground = np.zeros((1, 65), np.float64)
    cv2.grabCut(frame, mask, None, background, foreground, 5, cv2.GC_INIT_WITH_MASK)
    alpha = np.where((mask == cv2.GC_FGD) | (mask == cv2.GC_PR_FGD), 255, 0).astype(np.uint8)
    alpha = cv2.morphologyEx(alpha, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    return cv2.GaussianBlur(alpha, (5, 5), 0.8)


def _original_front(index: int) -> float:
    u = index / (LAST - FIRST)
    return REF_FRONT_X + 357.0 * (1.0 - u) ** 1.9


def _target_front(index: int) -> float:
    """Fast approach, C1-continuous braking, then a four-pixel rebound."""
    if index <= 45:
        return 1275.0 - 9.0 * index
    if index <= 105:
        s = (index - 45) / 60.0
        return 700.0 + 170.0 * (1.0 - s) ** 3
    t = index - 105
    return 700.0 + 4.0 * math.exp(-t / 9.0) * math.sin(t * 0.58)


def _pitch(index: int) -> float:
    down = 6.0 * math.exp(-((index - 76.0) / 20.0) ** 2)
    rebound = 2.0 * math.exp(-((index - 108.0) / 9.0) ** 2)
    return down - rebound


def _translated_mask(alpha: np.ndarray, dx: float, dy: float = 0.0) -> np.ndarray:
    matrix = np.array(((1.0, 0.0, dx), (0.0, 1.0, dy)), np.float32)
    return cv2.warpAffine(alpha, matrix, (alpha.shape[1], alpha.shape[0]), flags=cv2.INTER_LINEAR)


def _rotate_wheels(sprite: np.ndarray, alpha: np.ndarray, degrees: float) -> np.ndarray:
    out = sprite.copy()
    # Centres are relative to the reference crop.  Rotate only the visible hub
    # and spokes, keeping tyre contact and body silhouette rigid.
    for center, radius in (((148, 183), 27), ((378, 153), 24)):
        x, y = center
        patch_radius = radius + 3
        patch = sprite[y - patch_radius:y + patch_radius + 1, x - patch_radius:x + patch_radius + 1]
        patch_alpha = alpha[y - patch_radius:y + patch_radius + 1, x - patch_radius:x + patch_radius + 1]
        rotation = cv2.getRotationMatrix2D((patch_radius, patch_radius), degrees, 1.0)
        rotated = cv2.warpAffine(patch, rotation, (patch.shape[1], patch.shape[0]), flags=cv2.INTER_CUBIC)
        rotated_alpha = cv2.warpAffine(patch_alpha, rotation, (patch.shape[1], patch.shape[0]), flags=cv2.INTER_LINEAR)
        yy, xx = np.ogrid[:patch.shape[0], :patch.shape[1]]
        circle = ((xx - patch_radius) ** 2 + (yy - patch_radius) ** 2 <= radius ** 2).astype(np.float32)
        blend = circle * (rotated_alpha.astype(np.float32) / 255.0)
        target = out[y - patch_radius:y + patch_radius + 1, x - patch_radius:x + patch_radius + 1]
        target[:] = np.uint8(rotated * blend[..., None] + target * (1.0 - blend[..., None]))
    return out


def _pitched(sprite: np.ndarray, alpha: np.ndarray, amount: float) -> tuple[np.ndarray, np.ndarray]:
    height, width = alpha.shape
    source = np.float32(((0, 0), (width - 1, 0), (width - 1, height - 1), (0, height - 1)))
    target = np.float32(
        ((0, amount), (width - 1, -0.22 * amount), (width - 1, height - 1 - 0.22 * amount), (0, height - 1 + amount))
    )
    transform = cv2.getPerspectiveTransform(source, target)
    return (
        cv2.warpPerspective(sprite, transform, (width, height), flags=cv2.INTER_CUBIC),
        cv2.warpPerspective(alpha, transform, (width, height), flags=cv2.INTER_LINEAR),
    )


def _foreground_mask(frame: np.ndarray, reference: np.ndarray) -> np.ndarray:
    """Keep train and blue-car pixels in front of the newly placed SUV."""
    difference = np.mean(cv2.absdiff(frame, reference), axis=2)
    height, width = difference.shape
    yy, xx = np.mgrid[:height, :width]
    centre = 340.0 + 0.33 * yy
    corridor = np.abs(xx - centre) < 120.0 + 0.75 * yy
    raw = np.uint8((difference > 23.0) & corridor) * 255
    raw = cv2.morphologyEx(raw, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    # Train and source SUV touch for a few late frames.  Erode the thresholded
    # foreground before component selection so the narrow contact bridge is
    # broken, then restore the selected train component to its original edge.
    separation = np.ones((15, 15), np.uint8)
    separated = cv2.erode(raw, separation)
    count, labels, stats, _ = cv2.connectedComponentsWithStats(separated)
    kept = np.zeros_like(raw)
    core = np.abs(xx - centre) < 75.0 + 0.22 * yy
    for label in range(1, count):
        if stats[label, cv2.CC_STAT_AREA] < 260:
            continue
        component = labels == label
        if np.any(component & core):
            kept[component] = 255
    # Difference thresholding leaves small holes in the similarly coloured
    # brown roof.  Closing and a three-pixel safety dilation keep the train a
    # solid foreground occluder instead of exposing pieces of the SUV through
    # its roof.
    kept = cv2.dilate(kept, separation)
    kept = cv2.morphologyEx(kept, cv2.MORPH_CLOSE, np.ones((31, 31), np.uint8))
    # Extend the recovered occluder slightly beyond its thresholded silhouette.
    # This hides wheels and bumper pixels that would otherwise peek through the
    # soft roof edge during frames 90..101.
    kept = cv2.dilate(kept, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (41, 41)))
    return cv2.GaussianBlur(kept, (5, 5), 0.8)


def _clean_road(frame: np.ndarray, removal: np.ndarray, seed: int) -> np.ndarray:
    """Replace the old SUV with a robustly fitted road surface.

    Large-object inpainting creates radial smears.  The road is approximately
    planar and low-texture here, so a robust quadratic color field plus subtle
    fixed-grain texture produces a cleaner plate without borrowing train or
    blue-car pixels.
    """
    height, width = removal.shape
    yy, xx = np.mgrid[:height, :width]
    top = 430.0 - 0.108 * xx
    bottom = 670.0 - 0.040 * xx
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    sample = (
        (xx >= 690)
        & (yy >= top + 5)
        & (yy <= bottom - 5)
        & (removal < 8)
        & (hsv[:, :, 1] < 58)
        & (gray > 55)
        & (gray < 150)
        & ((xx % 4) == 0)
        & ((yy % 4) == 0)
    )
    sx = (xx[sample] - 1000.0) / 400.0
    sy = (yy[sample] - 440.0) / 220.0
    design = np.c_[np.ones(len(sx)), sx, sy, sx * sx, sx * sy, sy * sy]
    if len(design) < 500:
        raise RuntimeError("insufficient clean road samples")
    field_design = np.stack(
        (
            np.ones_like(xx, np.float32),
            (xx - 1000.0) / 400.0,
            (yy - 440.0) / 220.0,
            ((xx - 1000.0) / 400.0) ** 2,
            ((xx - 1000.0) / 400.0) * ((yy - 440.0) / 220.0),
            ((yy - 440.0) / 220.0) ** 2,
        ),
        axis=2,
    )
    synthetic = np.empty_like(frame, np.float32)
    for channel in range(3):
        values = frame[:, :, channel][sample].astype(np.float64)
        keep = np.ones(len(values), bool)
        coefficients = np.zeros(6)
        for _ in range(3):
            coefficients, *_ = np.linalg.lstsq(design[keep], values[keep], rcond=None)
            residual = np.abs(design @ coefficients - values)
            keep = residual < np.percentile(residual, 72)
        synthetic[:, :, channel] = field_design @ coefficients
    rng = np.random.default_rng(seed)
    grain = rng.normal(0.0, 2.0, (height, width)).astype(np.float32)
    grain = cv2.GaussianBlur(grain, (0, 0), 0.55)
    synthetic += grain[:, :, None]
    synthetic = np.uint8(np.clip(synthetic, 0, 255))
    blend = cv2.GaussianBlur(np.uint8(removal > 8) * 255, (31, 31), 7.0).astype(np.float32) / 255.0
    return np.uint8(synthetic * blend[..., None] + frame * (1.0 - blend[..., None]))


def _composite(base: np.ndarray, sprite: np.ndarray, alpha: np.ndarray, left: int, top: int) -> None:
    height, width = alpha.shape
    x0, y0 = max(0, left), max(0, top)
    x1, y1 = min(base.shape[1], left + width), min(base.shape[0], top + height)
    if x0 >= x1 or y0 >= y1:
        return
    sx0, sy0 = x0 - left, y0 - top
    sx1, sy1 = sx0 + x1 - x0, sy0 + y1 - y0
    blend = alpha[sy0:sy1, sx0:sx1].astype(np.float32) / 255.0
    base[y0:y1, x0:x1] = np.uint8(
        sprite[sy0:sy1, sx0:sx1] * blend[..., None]
        + base[y0:y1, x0:x1] * (1.0 - blend[..., None])
    )


def _encode(frames: list[np.ndarray]) -> None:
    height, width = frames[0].shape[:2]
    source_start = FIRST / FPS
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", str(FPS), "-i", "pipe:0",
        "-ss", f"{source_start:.6f}", "-i", str(SOURCE),
        "-map", "0:v:0", "-map", "1:a:0?", "-c:v", "libx264", "-preset", "medium", "-crf", "16",
        "-threads", "2", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-af", "apad", "-t", f"{len(frames) / FPS:.6f}", str(OUTPUT),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert process.stdin is not None
    for frame in frames:
        process.stdin.write(np.ascontiguousarray(frame).tobytes())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError("ffmpeg encode failed")


def _review(before: list[np.ndarray], after: list[np.ndarray]) -> None:
    indices = (0, 38, 70, 100, 137)
    tiles = []
    for collection, label in ((before, "before"), (after, "after")):
        row = []
        for index in indices:
            image = cv2.resize(collection[index], (336, 192), interpolation=cv2.INTER_AREA)
            cv2.putText(image, f"{label}  {index:03d}", (12, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (245, 245, 245), 1, cv2.LINE_AA)
            row.append(image)
        tiles.append(np.hstack(row))
    cv2.imwrite(str(HERE / "review-before-after.jpg"), np.vstack(tiles), [cv2.IMWRITE_JPEG_QUALITY, 94])


def main() -> None:
    os.environ.setdefault("OMP_NUM_THREADS", "2")
    cv2.setNumThreads(2)
    frames = _load()
    shifts = _tracking(frames)
    drift = max(math.hypot(x, y) for x, y in shifts)
    if drift > 2.0:
        raise RuntimeError(f"stable-patch drift {drift:.3f}px exceeds the 2px stop condition")

    alpha_full = _reference_alpha(frames[-1])
    x0, y0, x1, y1 = CROP
    sprite = frames[-1][y0:y1, x0:x1].copy()
    sprite_alpha = alpha_full[y0:y1, x0:x1].copy()
    output = []
    wheel_degrees = 0.0
    previous_front = _target_front(0)
    # A generous silhouette margin removes source-model edge shimmer without
    # relying on a large-object inpaint operation.
    remove_kernel = np.ones((41, 41), np.uint8)
    for index, frame in enumerate(frames):
        original_dx = _original_front(index) - REF_FRONT_X
        removal = _translated_mask(alpha_full, original_dx)
        removal = cv2.dilate(np.uint8(removal > 16) * 255, remove_kernel)
        clean = _clean_road(frame, removal, index + 20261216)

        target_front = _target_front(index)
        travel = previous_front - target_front
        wheel_degrees += math.degrees(travel / 42.0)
        previous_front = target_front
        moving = _rotate_wheels(sprite, sprite_alpha, wheel_degrees)
        moving, moving_alpha = _pitched(moving, sprite_alpha, _pitch(index))
        left = int(round(target_front - (REF_FRONT_X - x0)))
        _composite(clean, moving, moving_alpha, left, REF_Y)

        # Before frame 70 the train and blue car do not intersect the revised
        # SUV.  Applying a broad foreground-difference mask there cut away the
        # headlamps and wheel arch, so preserve the complete vehicle instead.
        foreground = _foreground_mask(frame, frames[-1]) if index >= 70 else np.zeros(frame.shape[:2], np.uint8)
        blend = foreground.astype(np.float32) / 255.0
        clean = np.uint8(frame * blend[..., None] + clean * (1.0 - blend[..., None]))
        output.append(clean)

    _encode(output)
    _review(frames, output)
    report = {
        "source": str(SOURCE.relative_to(ROOT)),
        "source_frames_inclusive": [FIRST, LAST],
        "output_frames": len(output),
        "fps": FPS,
        "resolution": [frames[0].shape[1], frames[0].shape[0]],
        "stable_patch_max_translation_px": drift,
        "full_frame_warp": False,
        "color_transform": False,
        "crop": False,
        "target_front_x": {"first": _target_front(0), "brake_start": _target_front(45), "stop": _target_front(137)},
        "maximum_pitch_pixels": max(_pitch(i) for i in range(len(output))),
        "stop_condition_px": 2.0,
    }
    (HERE / "metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
