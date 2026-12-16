#!/usr/bin/env python3
"""Validate the fixed-duration shot and the spatial boundary of its repair."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SOURCE = ROOT / "research/2026-12-16-contact/transfer/roll.mp4"
OUTPUT = HERE / "roll.mp4"
REPORT = HERE / "validation.json"


def load_builder():
    specification = importlib.util.spec_from_file_location("roll_remove_debris", HERE / "remove-debris.py")
    if specification is None or specification.loader is None:
        raise RuntimeError("cannot load repair module")
    module = importlib.util.module_from_spec(specification)
    sys.modules[specification.name] = module
    specification.loader.exec_module(module)
    return module


def decode(path: Path) -> list[np.ndarray]:
    capture = cv2.VideoCapture(str(path), cv2.CAP_FFMPEG, [cv2.CAP_PROP_N_THREADS, 1])
    frames: list[np.ndarray] = []
    while True:
        ok, frame = capture.read()
        if not ok:
            break
        frames.append(frame)
    capture.release()
    return frames


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main() -> None:
    cv2.setNumThreads(1)
    builder = load_builder()
    source = decode(SOURCE)
    output = decode(OUTPUT)
    assert len(source) == len(output) == builder.FRAME_COUNT == 226
    before_mae: list[float] = []
    outside_mae: list[float] = []
    vehicle_mae: list[float] = []
    source_dark_pixels = 0
    output_dark_pixels = 0
    bounds: list[list[int]] = []
    for index, (original, repaired) in enumerate(zip(source, output)):
        difference = np.abs(original.astype(np.float32) - repaired.astype(np.float32))
        if index < builder.FIRST_CHANGED_FRAME:
            before_mae.append(float(np.mean(difference)))
            continue
        hard_mask = builder.fragment_mask(original, index)
        rows, columns = np.nonzero(hard_mask)
        bounds.append([index, int(columns.min()), int(rows.min()), int(columns.max()), int(rows.max())])
        assert int(columns.min()) >= 430 and int(columns.max()) <= 565
        assert int(rows.min()) >= 550 and int(rows.max()) <= 670
        protected = cv2.dilate(hard_mask, np.ones((17, 17), np.uint8)) > 0
        outside_mae.append(float(np.mean(difference[~protected])))
        vehicle_mae.append(float(np.mean(difference[200:740, 600:1150])))
        source_gray = cv2.cvtColor(original, cv2.COLOR_BGR2GRAY)
        output_gray = cv2.cvtColor(repaired, cv2.COLOR_BGR2GRAY)
        core = hard_mask > 0
        source_dark_pixels += int(np.count_nonzero(source_gray[core] < 54))
        output_dark_pixels += int(np.count_nonzero(output_gray[core] < 54))
    # These differences are the bounded H.264 re-encode.  The in-memory build
    # changes no pixel outside the mask; the decoded proof allows codec error.
    assert max(before_mae) < 3.2
    assert max(outside_mae) < 3.2
    assert max(vehicle_mae) < 2.4
    assert source_dark_pixels > 140_000
    assert output_dark_pixels < 8_000
    decode_log = subprocess.check_output(
        [
            "ffmpeg", "-nostdin", "-v", "error", "-xerror", "-threads", "2",
            "-i", str(OUTPUT), "-map", "0:v:0", "-progress", "pipe:1", "-nostats",
            "-fps_mode", "passthrough", "-f", "null", "-",
        ],
        text=True,
    )
    assert "frame=226" in decode_log and "progress=end" in decode_log
    report = {
        "source": str(SOURCE.relative_to(ROOT)),
        "source_sha256": digest(SOURCE),
        "output": str(OUTPUT.relative_to(ROOT)),
        "output_sha256": digest(OUTPUT),
        "decoded_frames": len(output),
        "fps": 24,
        "size": [1638, 768],
        "duration_seconds": 226 / 24,
        "first_changed_frame": builder.FIRST_CHANGED_FRAME,
        "changed_frame_count": 226 - builder.FIRST_CHANGED_FRAME,
        "unchanged_timing_frame_count": 226,
        "decoded_mae": {
            "frames_0_131_max": max(before_mae),
            "outside_repair_max": max(outside_mae),
            "vehicle_region_max": max(vehicle_mae),
        },
        "dark_pixels_inside_repair": {
            "source": source_dark_pixels,
            "output": output_dark_pixels,
            "remaining_ratio": output_dark_pixels / source_dark_pixels,
        },
        "repair_bounds": bounds,
        "result": "passed",
    }
    REPORT.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n")
    print(json.dumps({key: value for key, value in report.items() if key != "repair_bounds"}, indent=2))


if __name__ == "__main__":
    main()
