#!/usr/bin/env python3
"""Fold only the red car's visible right mirror in quay-held.mp4."""

from __future__ import annotations

from pathlib import Path
import hashlib
import json
import math
import subprocess

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-impact/damage/quay-held.mp4"
OUTPUT = HERE / "dock-held.mp4"
FPS = 24
FRAMES = 158


def load() -> list[np.ndarray]:
    capture = cv2.VideoCapture(str(SOURCE))
    frames = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    if len(frames) != FRAMES:
        raise RuntimeError(f"expected {FRAMES} frames, got {len(frames)}")
    return frames


def track(frames: list[np.ndarray]) -> list[tuple[int, int, float]]:
    """Track the mirror head sequentially in a small local search window."""
    cx, cy = 1004, 347
    points = []
    for index, frame in enumerate(frames):
        score = 1.0
        if index:
            previous = cv2.cvtColor(frames[index - 1], cv2.COLOR_BGR2GRAY)
            current = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            template = previous[cy - 24:cy + 25, cx - 24:cx + 25]
            search = current[cy - 34:cy + 35, cx - 34:cx + 35]
            response = cv2.matchTemplate(search, template, cv2.TM_CCOEFF_NORMED)
            _, score, _, location = cv2.minMaxLoc(response)
            cx += location[0] - 10
            cy += location[1] - 10
        points.append((cx, cy, float(score)))
    steps = np.diff(np.asarray([(x, y) for x, y, _ in points]), axis=0)
    if np.abs(steps).max(initial=0) > 2:
        raise RuntimeError("mirror tracking jumped by more than two pixels")
    if min(score for _, _, score in points[1:]) < 0.70:
        raise RuntimeError("mirror tracking confidence fell below 0.70")
    return points


def fold(frame: np.ndarray, cx: int, cy: int) -> tuple[np.ndarray, np.ndarray]:
    """Remove the extended head and reproject it as a short rearward fold."""
    height, width = frame.shape[:2]
    removal = np.zeros((height, width), np.uint8)
    outline = np.array(
        [
            [cx - 18, cy - 19], [cx + 14, cy - 15], [cx + 18, cy + 14],
            [cx + 5, cy + 22], [cx - 16, cy + 14], [cx - 34, cy + 13],
            [cx - 35, cy + 3], [cx - 16, cy - 8],
        ],
        np.int32,
    )
    cv2.fillPoly(removal, [outline], 255)
    removal = cv2.GaussianBlur(removal, (7, 7), 1.4)

    # The mirror straddles the sloping red fender/road boundary.  Sampling the
    # same boundary 30 px forward and 12 px down preserves both sides without
    # a large-object inpaint or a smeared door panel.
    sample_transform = np.float32(((1, 0, -30), (0, 1, -12)))
    sampled = cv2.warpAffine(frame, sample_transform, (width, height), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REFLECT)
    blend = removal.astype(np.float32) / 255.0
    clean = np.uint8(sampled * blend[..., None] + frame * (1.0 - blend[..., None]))

    x0, y0 = cx - 20, cy - 24
    patch_width, patch_height = 40, 48
    patch = frame[y0:y0 + patch_height, x0:x0 + patch_width]
    alpha = np.zeros((patch_height, patch_width), np.uint8)
    cv2.fillPoly(
        alpha,
        [np.array(((4, 6), (31, 9), (36, 34), (24, 44), (5, 36), (1, 15)), np.int32)],
        255,
    )
    alpha = cv2.GaussianBlur(alpha, (5, 5), 0.8)
    source_quad = np.float32(((0, 0), (patch_width - 1, 0), (patch_width - 1, patch_height - 1), (0, patch_height - 1)))
    target_quad = np.float32(
        ((cx - 43, cy - 6), (cx - 12, cy), (cx - 14, cy + 17), (cx - 44, cy + 11))
    )
    transform = cv2.getPerspectiveTransform(source_quad, target_quad)
    folded = cv2.warpPerspective(patch, transform, (width, height), flags=cv2.INTER_CUBIC)
    folded_alpha = cv2.warpPerspective(alpha, transform, (width, height), flags=cv2.INTER_LINEAR)
    folded_blend = folded_alpha.astype(np.float32) / 255.0
    output = np.uint8(folded * folded_blend[..., None] + clean * (1.0 - folded_blend[..., None]))
    changed = np.maximum(removal, folded_alpha)
    output[changed == 0] = frame[changed == 0]
    return output, changed


def encode(frames: list[np.ndarray]) -> None:
    height, width = frames[0].shape[:2]
    command = [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{width}x{height}", "-r", str(FPS), "-i", "pipe:0",
        "-i", str(SOURCE), "-map", "0:v:0", "-map", "1:a:0?", "-c:v", "libx264", "-preset", "medium",
        "-crf", "16", "-threads", "2", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-af", "apad", "-t", f"{FRAMES / FPS:.6f}", str(OUTPUT),
    ]
    process = subprocess.Popen(command, stdin=subprocess.PIPE)
    assert process.stdin is not None
    for frame in frames:
        process.stdin.write(np.ascontiguousarray(frame).tobytes())
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError("ffmpeg encode failed")


def review(before: list[np.ndarray], after: list[np.ndarray], tracks) -> None:
    indices = (0, 30, 60, 90, 120, 157)
    rows = []
    for label, frames in (("before", before), ("after", after)):
        images = []
        for index in indices:
            cx, cy, _ = tracks[index]
            crop = frames[index][cy - 58:cy + 58, cx - 85:cx + 85]
            crop = cv2.resize(crop, (340, 232), interpolation=cv2.INTER_CUBIC)
            cv2.putText(crop, f"{label} {index:03d}", (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (250, 250, 250), 1, cv2.LINE_AA)
            images.append(crop)
        rows.append(np.hstack(images))
    if not cv2.imwrite(str(HERE / "review-before-after.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 95]):
        raise RuntimeError("failed to write review board")


def main() -> None:
    cv2.setNumThreads(2)
    before = load()
    tracks = track(before)
    after = []
    changed_counts = []
    for frame, (cx, cy, _) in zip(before, tracks):
        result, changed = fold(frame, cx, cy)
        outside = changed == 0
        if not np.array_equal(result[outside], frame[outside]):
            raise RuntimeError("pixels outside the mirror mask changed")
        after.append(result)
        changed_counts.append(int(np.count_nonzero(changed > 1)))
    encode(after)
    review(before, after, tracks)
    digest = hashlib.sha256(OUTPUT.read_bytes()).hexdigest()
    report = {
        "source": str(SOURCE.relative_to(ROOT)),
        "output": str(OUTPUT.relative_to(ROOT)),
        "frames": len(after),
        "fps": FPS,
        "resolution": [before[0].shape[1], before[0].shape[0]],
        "tracking_x_range_px": [min(x for x, _, _ in tracks), max(x for x, _, _ in tracks)],
        "tracking_y_range_px": [min(y for _, y, _ in tracks), max(y for _, y, _ in tracks)],
        "tracking_min_score": min(score for _, _, score in tracks[1:]),
        "tracking_max_step_px": int(np.abs(np.diff(np.asarray([(x, y) for x, y, _ in tracks]), axis=0)).max()),
        "changed_pixels_per_frame": [min(changed_counts), max(changed_counts)],
        "full_frame_warp": False,
        "color_transform": False,
        "crop": False,
        "sha256": digest,
    }
    (HERE / "metrics.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
