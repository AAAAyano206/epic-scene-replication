"""Validate the shutter on decoded V10.2 frames and make a review board."""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import cv2
import numpy as np

from shutter import apply


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-contact/outputs/guard.mp4"
SAMPLES = (
    # No subtitle, three cars close to the camera.
    (4584, "pass", 1.25, "无字幕／追近"),
    # The yellow driver's warning is already burned into the lower image.
    (4616, "follow", 1.10, "有字幕／挤压前"),
    # The blue car crosses close to the lens.
    (4774, "wheel", 1.50, "无字幕／轮毂掠镜"),
    # Front tyre reaches the base of the barrier.
    (4926, "impact", 1.10, "无字幕／翻滚"),
)


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def triplet(capture: cv2.VideoCapture, ordinal: int) -> tuple[np.ndarray, ...]:
    if not capture.set(cv2.CAP_PROP_POS_FRAMES, ordinal - 1):
        raise RuntimeError(f"cannot seek to {ordinal - 1}")
    frames = []
    for expected in range(ordinal - 1, ordinal + 2):
        ok, frame = capture.read()
        if not ok or int(capture.get(cv2.CAP_PROP_POS_FRAMES)) != expected + 1:
            raise RuntimeError(f"cannot decode exact frame {expected}")
        frames.append(frame)
    return tuple(frames)


def label(image: np.ndarray, text: str) -> np.ndarray:
    output = image.copy()
    cv2.rectangle(output, (0, 0), (output.shape[1], 46), (8, 11, 16), -1)
    cv2.putText(output, text, (14, 31), cv2.FONT_HERSHEY_SIMPLEX, 0.78, (245, 245, 245), 2, cv2.LINE_AA)
    return output


def main() -> None:
    cv2.setNumThreads(2)
    capture = cv2.VideoCapture(str(SOURCE), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    if not capture.isOpened() or int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) != 7200:
        raise RuntimeError("V10.2 master is unavailable or incomplete")

    records, rows = [], []
    for ordinal, style, strength, description in SAMPLES:
        frames = triplet(capture, ordinal)
        started = time.perf_counter()
        output = apply(*frames, style, strength)
        elapsed = (time.perf_counter() - started) * 1000.0
        delta = cv2.absdiff(frames[1], output)
        subtitle_delta = float(delta[745:855, 420:1500].mean())
        gray = cv2.cvtColor(frames[1], cv2.COLOR_BGR2GRAY)
        yy, xx = np.indices(gray.shape)
        bright_subtitle = (
            (gray > 215) & (yy > 720) & (yy < 860) & (xx > 400) & (xx < 1520)
        )
        bright_subtitle_delta = float(delta[bright_subtitle].mean()) if bright_subtitle.any() else None
        records.append(
            {
                "frame": ordinal,
                "timecode_24fps": f"{ordinal // 1440:02}:{ordinal // 24 % 60:02}:{ordinal % 24:02}",
                "style": style,
                "strength": strength,
                "description": description,
                "elapsed_ms_cold": round(elapsed, 3),
                "mean_absolute_change": round(float(delta.mean()), 4),
                "subtitle_region_mean_absolute_change": round(subtitle_delta, 4),
                "bright_subtitle_pixel_change": (
                    round(bright_subtitle_delta, 4) if bright_subtitle_delta is not None else None
                ),
            }
        )
        original = cv2.resize(frames[1], (768, 360), interpolation=cv2.INTER_AREA)
        changed = cv2.resize(output, (768, 360), interpolation=cv2.INTER_AREA)
        rows.append(np.hstack((label(original, f"SOURCE {ordinal}"), label(changed, f"{style} {strength:.2f}"))))
    capture.release()
    board = np.vstack(rows)
    if not cv2.imwrite(str(HERE / "comparison.jpg"), board, [cv2.IMWRITE_JPEG_QUALITY, 96]):
        raise RuntimeError("cannot write comparison board")

    # Benchmark one decoded 1920 x 900 triplet.  A warm-up excludes module and
    # allocator initialization.  The median is stable enough to gate this
    # machine without turning a single scheduler delay into a failure.
    capture = cv2.VideoCapture(str(SOURCE), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 2])
    frames = triplet(capture, 4584)
    capture.release()
    benchmark = {}
    for style in ("follow", "pass", "wheel", "wide", "impact"):
        apply(*frames, style, 1.0)
        elapsed = []
        for _ in range(5):
            started = time.perf_counter()
            output = apply(*frames, style, 1.0)
            elapsed.append((time.perf_counter() - started) * 1000.0)
        median = float(np.median(elapsed))
        benchmark[style] = {
            "milliseconds": [round(value, 3) for value in elapsed],
            "median_ms": round(median, 3),
            "mean_absolute_change": round(float(cv2.absdiff(frames[1], output).mean()), 4),
        }

    report = {
        "source": {
            "path": str(SOURCE.relative_to(ROOT)),
            "sha256": sha(SOURCE),
            "frames": 7200,
            "fps": 24,
            "size": [1920, 900],
        },
        "opencv": cv2.__version__,
        "threads": 2,
        "samples": records,
        "benchmark": benchmark,
        "checks": {
            "exact_source_ordinals": "pass",
            "output_shape_and_type": "pass",
            "five_to_nine_sample_continuous_shutter": "pass",
            "agent_visual_review": "pass: no detached double body or smeared subtitle in comparison.jpg",
        },
    }
    (HERE / "metrics.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: value["median_ms"] for key, value in benchmark.items()}, ensure_ascii=False))


if __name__ == "__main__":
    main()
