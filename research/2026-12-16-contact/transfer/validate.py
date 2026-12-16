#!/usr/bin/env python3
"""Validate shot lengths and ensure the paint pass does not touch the wall."""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
PAIRS = {
    "entry": (ROOT / "research/2026-12-16-structure/tail/entry-wide.mp4", HERE / "entry.mp4", 46),
    "roll": (ROOT / "research/2026-12-16-contact/roll/roll.mp4", HERE / "roll.mp4", 226),
}


def psnr(first: np.ndarray, second: np.ndarray) -> float:
    error = np.mean((first.astype(np.float32) - second.astype(np.float32)) ** 2)
    return 99.0 if error == 0 else 10.0 * math.log10(255.0**2 / error)


def probe(path: Path) -> dict[str, object]:
    return json.loads(
        subprocess.check_output(
            [
                "ffprobe", "-v", "error", "-select_streams", "v:0",
                "-show_entries", "stream=width,height,r_frame_rate,nb_frames,duration,bit_rate",
                "-of", "json", str(path),
            ]
        )
    )["streams"][0]


def main() -> None:
    cv2.setNumThreads(1)
    report = {}
    for name, (source, output, expected_frames) in PAIRS.items():
        source_probe = probe(source)
        output_probe = probe(output)
        for values in (source_probe, output_probe):
            if (values["width"], values["height"], values["r_frame_rate"], values["nb_frames"]) != (1638, 768, "24/1", str(expected_frames)):
                raise AssertionError(f"unexpected {name} probe {values}")
        captures = [cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1]) for path in (source, output)]
        full_psnr = []
        wall_psnr = []
        decoded = 0
        while True:
            reads = [capture.read() for capture in captures]
            if not any(ok for ok, _ in reads):
                break
            if not all(ok for ok, _ in reads):
                raise AssertionError(f"{name} decode mismatch at {decoded}")
            first, second = [frame for _, frame in reads]
            full_psnr.append(psnr(first, second))
            wall_psnr.append(psnr(first[:, 900:], second[:, 900:]))
            decoded += 1
        for capture in captures:
            capture.release()
        if decoded != expected_frames:
            raise AssertionError(f"{name} decoded {decoded}")
        # CRF-12 recompression of the existing H.264 sources is expected.  The
        # wall threshold detects content edits while allowing codec quantisation.
        if min(wall_psnr) < 38.5:
            raise AssertionError(f"{name} wall PSNR fell to {min(wall_psnr)}")
        report[name] = {
            "source_probe": source_probe,
            "output_probe": output_probe,
            "decoded_frames": decoded,
            "full_min_psnr_db": round(min(full_psnr), 4),
            "wall_min_psnr_db": round(min(wall_psnr), 4),
            "wall_mean_psnr_db": round(float(np.mean(wall_psnr)), 4),
        }
    (HERE / "validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
