#!/usr/bin/env python3
"""Build same-frame evidence for the world-fixed wall hold."""

from __future__ import annotations

import hashlib
import json
import subprocess
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-impact/fragments/outputs/pin-fragments.mp4"
OUTPUT = HERE / "held.mp4"
COMPARE = HERE / "compare.mp4"
FRAMES = (90, 100, 110, 120, 130, 150, 180, 225)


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


def yellow_fraction(frame: np.ndarray) -> float:
    hsv = cv2.cvtColor(frame[560:740, 1260:1330], cv2.COLOR_BGR2HSV)
    yellow = (hsv[..., 0] > 15) & (hsv[..., 0] < 45) & (hsv[..., 1] > 70)
    return float(yellow.mean())


def build_compare() -> None:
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
    captures = [cv2.VideoCapture(str(path)) for path in (SOURCE, OUTPUT)]
    rows = []
    samples = {"source": [], "held": []}
    for frame_number in FRAMES:
        panels = []
        for label, capture in zip(("source", "held"), captures):
            capture.set(cv2.CAP_PROP_POS_FRAMES, frame_number)
            ok, frame = capture.read()
            if not ok:
                raise RuntimeError(f"cannot decode {label} frame {frame_number}")
            samples[label].append(round(yellow_fraction(frame), 4))
            tile = cv2.resize(frame, (448, 256), interpolation=cv2.INTER_AREA)
            cv2.rectangle(tile, (0, 0), (158, 27), (8, 8, 8), -1)
            cv2.putText(tile, f"{label} {frame_number}", (5, 19), 0, 0.58, (255, 250, 235), 1, cv2.LINE_AA)
            panels.append(tile)
        rows.append(np.hstack(panels))
    for capture in captures:
        capture.release()
    cv2.imwrite(str(HERE / "review.jpg"), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 93])
    probes = {key: probe(path) for key, path in (("source", SOURCE), ("held", OUTPUT), ("compare", COMPARE))}
    assert probes["source"]["nb_frames"] == probes["held"]["nb_frames"] == probes["compare"]["nb_frames"] == "226"
    report = {
        "source_sha256": digest(SOURCE),
        "output_sha256": digest(OUTPUT),
        "comparison_sha256": digest(COMPARE),
        "frames": list(FRAMES),
        "probes": probes,
        "right_lower_yellow_fraction": samples,
        "note": "coverage statistic only checks wall persistence; car protection is asserted on pre-encode frames by test_hold_wall.py",
    }
    (HERE / "review.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
