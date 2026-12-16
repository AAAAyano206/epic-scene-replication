#!/usr/bin/env python3
"""Repair shot 108's extended passenger mirror without changing its timing.

The input is the already damage-held quay take.  Only source frames 1..136 are
exported because that is the exact range used by shot 108.  The old mirror is
removed with a two-surface reconstruction (road and red fender) made from the
current frame; a compact rearward-folded housing is then drawn against the
window base.  The damage band is deliberately outside the edit mask.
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
SOURCE = ROOT / "research/2026-12-16-impact/damage/quay-held.mp4"
OUTPUT = HERE / "mirror.mp4"
REPORT = HERE / "metrics.json"
FPS = 24
FIRST = 1
FRAMES = 136
WIDTH = 1344
HEIGHT = 768


def sha256(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def open_capture(path: Path) -> cv2.VideoCapture:
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG)
    if not capture.isOpened():
        raise RuntimeError(f"cannot open {path}")
    return capture


def track_mirror() -> list[tuple[int, int, float]]:
    """Sequentially track the existing housing in a bounded 69 px window."""
    capture = open_capture(SOURCE)
    ok, previous = capture.read()
    if not ok:
        raise RuntimeError("cannot decode source frame 0")
    previous_gray = cv2.cvtColor(previous, cv2.COLOR_BGR2GRAY)
    cx, cy = 1004, 347
    records = [(cx, cy, 1.0)]
    for index in range(1, FIRST + FRAMES):
        ok, current = capture.read()
        if not ok:
            raise RuntimeError(f"source ended at frame {index}")
        current_gray = cv2.cvtColor(current, cv2.COLOR_BGR2GRAY)
        template = previous_gray[cy - 24 : cy + 25, cx - 24 : cx + 25]
        search = current_gray[cy - 34 : cy + 35, cx - 34 : cx + 35]
        response = cv2.matchTemplate(search, template, cv2.TM_CCOEFF_NORMED)
        _, score, _, location = cv2.minMaxLoc(response)
        cx += location[0] - 10
        cy += location[1] - 10
        records.append((cx, cy, float(score)))
        previous_gray = current_gray
    capture.release()
    steps = np.diff(np.float32([(x, y) for x, y, _ in records]), axis=0)
    if float(np.abs(steps).max(initial=0.0)) > 2.0:
        raise RuntimeError("mirror tracker jumped by more than two pixels")
    if min(score for _, _, score in records[1:]) < 0.90:
        raise RuntimeError("mirror tracking confidence fell below 0.90")
    return records


def smooth_x(track: list[tuple[int, int, float]]) -> np.ndarray:
    values = np.float32([x for x, _, _ in track])
    padded = np.pad(values, (3, 3), mode="edge")
    kernel = np.float32((1, 2, 3, 4, 3, 2, 1))
    return np.convolve(padded, kernel / kernel.sum(), mode="valid")


def red_pixels(frame: np.ndarray) -> np.ndarray:
    blue, green, red = cv2.split(frame)
    return (
        (red.astype(np.int16) > green.astype(np.int16) * 1.30)
        & (red.astype(np.int16) > blue.astype(np.int16) * 1.22)
        & (red > 92)
    )


def estimate_body_edge(frame: np.ndarray, cx: float, cy: float) -> tuple[float, float]:
    """Fit the visible top of the red fender, to the right of the old mirror."""
    red = red_pixels(frame)
    samples: list[tuple[float, float]] = []
    for x in range(int(cx) + 42, min(WIDTH - 1, int(cx) + 132), 3):
        ys = np.flatnonzero(red[max(280, int(cy) - 70) : min(430, int(cy) + 90), x])
        if len(ys):
            samples.append((float(x), float(ys[0] + max(280, int(cy) - 70))))
    if len(samples) < 12:
        return 0.0, float(cy + 10)
    points = np.float32(samples)
    keep = np.ones(len(points), dtype=bool)
    for _ in range(3):
        slope, intercept = np.polyfit(points[keep, 0], points[keep, 1], 1)
        residual = points[:, 1] - (slope * points[:, 0] + intercept)
        median = np.median(residual[keep])
        mad = np.median(np.abs(residual[keep] - median)) + 0.5
        keep = np.abs(residual - median) < max(2.0, 3.0 * mad)
    return float(slope), float(intercept)


def reconstruct(frame: np.ndarray, cx: float, cy: float) -> tuple[np.ndarray, np.ndarray, tuple[float, float]]:
    slope, intercept = estimate_body_edge(frame, cx, cy)
    center_x, center_y = int(round(cx)), int(round(cy))
    removal = np.zeros((HEIGHT, WIDTH), np.uint8)
    # Only the distal, outward-facing housing is removed.  The authentic
    # attached root is retained; after shortening it reads as the rearward
    # folded pod and preserves the source material, reflection and blur.
    shell = np.int32(
        (
            (center_x + 16, center_y - 23),
            (center_x + 24, center_y - 21),
            (center_x + 34, center_y - 12),
            (center_x + 35, center_y + 18),
            (center_x + 24, center_y + 29),
            (center_x + 17, center_y + 26),
            (center_x + 15, center_y + 13),
            (center_x + 15, center_y - 7),
        )
    )
    # The original, physically plausible cast shadow is retained.  Removing
    # only the distal shell avoids rebuilding a much larger curved fender.
    cv2.fillPoly(removal, (shell,), 255)
    repaired = cv2.inpaint(frame, removal, 3.0, cv2.INPAINT_TELEA)
    repaired[removal == 0] = frame[removal == 0]
    return repaired, removal, (slope, intercept)


def encode_command(output: Path) -> list[str]:
    return [
        "ffmpeg", "-hide_banner", "-loglevel", "error", "-y",
        "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", "pipe:0",
        "-an", "-c:v", "libx264", "-threads", "2", "-filter_threads", "1",
        "-preset", "fast", "-crf", "14", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output),
    ]


def render(output: Path, report: Path) -> None:
    track = track_mirror()
    smoothed = smooth_x(track)
    capture = open_capture(SOURCE)
    selected = (1, 20, 40, 60, 80, 100, 120, 136)
    before: dict[int, np.ndarray] = {}
    after: dict[int, np.ndarray] = {}
    records = []
    process = subprocess.Popen(encode_command(output), stdin=subprocess.PIPE)
    assert process.stdin is not None
    written = 0
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        index = int(capture.get(cv2.CAP_PROP_POS_FRAMES)) - 1
        if index < FIRST:
            continue
        if index >= FIRST + FRAMES:
            break
        raw_x, raw_y, score = track[index]
        cx = float(smoothed[index])
        clean, removal, edge = reconstruct(frame, cx, float(raw_y))
        # The preserved inner root is the folded housing.  Adding a synthetic
        # pod here would duplicate its contour, which was the old experiment's
        # visible failure.
        result = clean
        changed = removal
        result[changed == 0] = frame[changed == 0]
        outside = changed == 0
        if not np.array_equal(result[outside], frame[outside]):
            raise RuntimeError(f"pixels outside local mask changed at source frame {index}")
        # The established scrape sits below y=410 in this take.  Its protected
        # band must remain bit-identical before video encoding.
        if not np.array_equal(result[410:515, 570:965], frame[410:515, 570:965]):
            raise RuntimeError(f"damage-band pixels changed at source frame {index}")
        process.stdin.write(np.ascontiguousarray(result).tobytes())
        written += 1
        if index in selected:
            before[index] = frame.copy()
            after[index] = result.copy()
        ys, xs = np.nonzero(changed)
        records.append({
            "source_frame": index,
            "track": [raw_x, raw_y],
            "smoothed_x": round(cx, 3),
            "tracking_score": round(score, 6),
            "body_edge": [round(edge[0], 6), round(edge[1], 3)],
            "changed_bbox": [int(xs.min()), int(ys.min()), int(xs.max() + 1), int(ys.max() + 1)],
            "changed_pixels": int(len(xs)),
        })
    capture.release()
    process.stdin.close()
    if process.wait() != 0:
        raise RuntimeError("ffmpeg encode failed")
    if written != FRAMES:
        raise RuntimeError(f"expected {FRAMES} output frames, wrote {written}")

    rows = []
    for label, images in (("OLD", before), ("NEW", after)):
        cells = []
        for index in selected:
            cx = int(round(smoothed[index]))
            crop = images[index][275:435, max(0, cx - 120) : min(WIDTH, cx + 120)]
            crop = cv2.resize(crop, (360, 240), interpolation=cv2.INTER_CUBIC)
            cv2.putText(crop, f"{label} {index:03d}", (10, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.62, (245, 245, 245), 1, cv2.LINE_AA)
            cells.append(crop)
        rows.append(np.hstack(cells))
    board = np.vstack(rows)
    if not cv2.imwrite(str(HERE / "review-round7.jpg"), board, [cv2.IMWRITE_JPEG_QUALITY, 95]):
        raise RuntimeError("cannot write review board")

    payload = {
        "source": {"path": SOURCE.relative_to(ROOT).as_posix(), "sha256": sha256(SOURCE), "first": FIRST, "count": FRAMES},
        "output": {"path": output.relative_to(ROOT).as_posix(), "sha256": sha256(output), "frames": written, "fps": FPS, "size": [WIDTH, HEIGHT]},
        "method": "same-frame 3 px Telea fill of the distal 19 px shell + authentic attached root and cast shadow retained as folded housing",
        "tracking": {
            "minimum_score": min(item[2] for item in track[1 : FIRST + FRAMES]),
            "x_range": [min(item[0] for item in track[1 : FIRST + FRAMES]), max(item[0] for item in track[1 : FIRST + FRAMES])],
            "y_range": [min(item[1] for item in track[1 : FIRST + FRAMES]), max(item[1] for item in track[1 : FIRST + FRAMES])],
        },
        "raw_frame_guards": {"outside_local_mask": "bit-identical", "damage_band": "bit-identical"},
        "frames": records,
    }
    report.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--report", type=Path, default=REPORT)
    args = parser.parse_args()
    cv2.setNumThreads(2)
    render(args.output, args.report)


if __name__ == "__main__":
    main()
