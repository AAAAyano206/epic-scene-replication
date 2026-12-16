#!/usr/bin/env python3
"""Decode and validate the shot-89 replacement and its first-frame contract."""

from __future__ import annotations

import hashlib
import json
import math
import subprocess
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUTPUT = HERE / "roll.mp4"
REFERENCE = ROOT / "research/2026-12-16-structure/outputs/roll-wide.mp4"
PASS1 = HERE / "pass1.mp4"
REPORT = HERE / "validation.json"


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def psnr(first: np.ndarray, second: np.ndarray) -> float:
    error = np.mean((first.astype(np.float32) - second.astype(np.float32)) ** 2)
    return 99.0 if error == 0 else 10.0 * math.log10(255.0**2 / error)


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
    cv2.setNumThreads(1)
    probes = {path.name: probe(path) for path in (REFERENCE, PASS1, OUTPUT)}
    expected = {"width": 1638, "height": 768, "r_frame_rate": "24/1", "nb_frames": "226"}
    for path, values in probes.items():
        for key, value in expected.items():
            if values[key] != value:
                raise AssertionError(f"{path} {key} is {values[key]}, expected {value}")

    captures = [cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1]) for path in (REFERENCE, PASS1, OUTPUT)]
    first_frame_psnr = None
    pre_repair_psnr = []
    protected_car_psnr = []
    cyan_counts = {"pass1": [], "final": []}
    decoded = 0
    while True:
        reads = [capture.read() for capture in captures]
        if not any(ok for ok, _ in reads):
            break
        if not all(ok for ok, _ in reads):
            raise AssertionError(f"decode lengths disagree at frame {decoded}")
        reference, pass1, output = [frame for _, frame in reads]
        if decoded == 0:
            first_frame_psnr = psnr(reference, output)
        if decoded < 96:
            pre_repair_psnr.append(psnr(reference, output))
        # The structural vehicle deformation is left of the repaired wall.
        # This ROI includes the car but excludes the new barrier and its shadow.
        if decoded >= 61:
            protected_car_psnr.append(psnr(reference[40:710, 120:1020], output[40:710, 120:1020]))
        if decoded >= 136:
            for name, frame in (("pass1", pass1), ("final", output)):
                roi = frame[420:735, 1110:1320]
                cool = (
                    (roi[..., 0].astype(np.int16) - roi[..., 2].astype(np.int16) > 42)
                    & (roi[..., 0] > 105)
                )
                cyan_counts[name].append(int(np.count_nonzero(cool)))
        decoded += 1
    for capture in captures:
        capture.release()
    if decoded != 226:
        raise AssertionError(f"decoded {decoded} frames")
    if first_frame_psnr is None or first_frame_psnr < 38.0:
        raise AssertionError(f"first frame PSNR {first_frame_psnr}")
    if min(pre_repair_psnr) < 37.5:
        raise AssertionError(f"pre-repair PSNR fell to {min(pre_repair_psnr)}")
    if min(protected_car_psnr) < 35.0:
        raise AssertionError(f"protected car PSNR fell to {min(protected_car_psnr)}")

    report = {
        "output_sha256": digest(OUTPUT),
        "reference_sha256": digest(REFERENCE),
        "pass1_sha256": digest(PASS1),
        "probes": probes,
        "decoded_frames": decoded,
        "first_frame_psnr_db": round(first_frame_psnr, 4),
        "pre_repair_min_psnr_db": round(min(pre_repair_psnr), 4),
        "pre_repair_mean_psnr_db": round(float(np.mean(pre_repair_psnr)), 4),
        "protected_car_min_psnr_db": round(min(protected_car_psnr), 4),
        "late_wall_cyan_pixels_peak": {name: max(values) for name, values in cyan_counts.items()},
        "late_wall_cyan_pixels_mean": {name: round(float(np.mean(values)), 3) for name, values in cyan_counts.items()},
        "interpretation": "PSNR differences before frame 96 are H.264 generation differences. Final late-wall cyan is measured against pass 1 to catch foreground streaks pasted onto concrete.",
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
