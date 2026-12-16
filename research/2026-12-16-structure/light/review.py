#!/usr/bin/env python3
"""Produce reproducible same-frame evidence for the 01:00 lighting repair."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-15-crossing/outputs/takes/pair.mp4"
OUTPUT = HERE / "pair-relit.mp4"
COMPARE = HERE / "compare.mp4"
FRAMES = (62, 70, 80, 90, 100, 110, 120, 126)


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def probe(path: Path) -> dict:
    return json.loads(
        subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height,r_frame_rate,nb_frames,duration",
                "-of", "json", str(path),
            ]
        )
    )["streams"][0]


def build_compare() -> None:
    """Encode a full-length source/repair pair without changing timing."""
    subprocess.run(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-y",
            "-i", str(SOURCE), "-i", str(OUTPUT),
            "-filter_complex",
            "[0:v]scale=672:384:flags=lanczos[left];"
            "[1:v]scale=672:384:flags=lanczos[right];"
            "[left][right]hstack=inputs=2[comparison]",
            "-map", "[comparison]", "-map", "0:a:0",
            "-c:v", "libx264", "-threads", "2", "-preset", "fast",
            "-crf", "16", "-pix_fmt", "yuv420p", "-c:a", "copy",
            "-movflags", "+faststart", str(COMPARE),
        ],
        check=True,
    )


def main() -> None:
    cv2.setNumThreads(1)
    build_compare()
    captures = [
        cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
        for path in (SOURCE, OUTPUT)
    ]
    rows: list[np.ndarray] = []
    road_luma: dict[str, list[float]] = {"source": [], "relit": []}
    stripe_chroma: dict[str, list[float]] = {"source": [], "relit": []}
    for frame_number in FRAMES:
        panels = []
        for label, capture in zip(("source", "relit"), captures):
            capture.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError(f"cannot decode {label} frame {frame_number}")
            lamps = __import__("relight").detect_headlights(frame)
            left_x, left_y = lamps[0]
            right_x, _ = lamps[1]
            x0 = max(0, int(left_x - 55))
            x1 = min(frame.shape[1], int(right_x + 55))
            y0 = min(frame.shape[0] - 1, int(left_y + 150))
            road_luma[label].append(float(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)[y0:, x0:x1].mean()))
            hood = frame[max(0, int(left_y - 135)):max(1, int(left_y - 25)), x0:x1].astype(np.float32)
            stripe_chroma[label].append(float(np.mean(hood[..., 0] - hood[..., 2])))
            tile = cv2.resize(frame, (448, 256), interpolation=cv2.INTER_AREA)
            cv2.rectangle(tile, (0, 0), (152, 27), (8, 8, 8), -1)
            cv2.putText(tile, f"{label} {frame_number}", (5, 19), 0, 0.58, (255, 250, 235), 1, cv2.LINE_AA)
            panels.append(tile)
        rows.append(np.hstack(panels))
    for capture in captures:
        capture.release()
    cv2.imwrite(str(HERE / "review.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 93])
    source_probe, output_probe, compare_probe = probe(SOURCE), probe(OUTPUT), probe(COMPARE)
    assert source_probe["nb_frames"] == output_probe["nb_frames"] == "158"
    assert compare_probe["nb_frames"] == "158"
    assert output_probe["r_frame_rate"] == "24/1"
    report = {
        "source_sha256": digest(SOURCE),
        "output_sha256": digest(OUTPUT),
        "comparison_sha256": digest(COMPARE),
        "frames": list(FRAMES),
        "source_probe": source_probe,
        "output_probe": output_probe,
        "comparison_probe": compare_probe,
        "mean_sampled_road_luma": {key: round(float(np.mean(value)), 3) for key, value in road_luma.items()},
        "mean_sampled_hood_blue_minus_red": {key: round(float(np.mean(value)), 3) for key, value in stripe_chroma.items()},
        "limits": [
            "road luminance is only a coarse region statistic, not a photometric calibration",
            "stripe chroma includes adjacent black paint and is used only as a same-frame directional check",
        ],
    }
    (HERE / "review.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
