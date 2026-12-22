#!/usr/bin/env python3
"""Build labeled synthetic faults and negative controls from the Coherent take."""

from __future__ import annotations

import argparse
import json
import subprocess as sp
from pathlib import Path

import cv2 as cv
import numpy as np

cv.setNumThreads(1)


def decode(path: Path) -> list[np.ndarray]:
    cap = cv.VideoCapture(str(path))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    assert len(frames) == 96
    return frames


def encode(frames: list[np.ndarray], path: Path, crf: int = 14) -> None:
    height, width = frames[0].shape[:2]
    process = sp.Popen(
        [
            "ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
            "-s", f"{width}x{height}", "-r", "24", "-i", "-", "-an", "-c:v", "libx264",
            "-crf", str(crf), "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(path),
        ],
        stdin=sp.PIPE,
    )
    for frame in frames:
        assert process.stdin is not None
        process.stdin.write(frame.tobytes())
    assert process.stdin is not None
    process.stdin.close()
    assert process.wait() == 0


def affine_patch(frame: np.ndarray, rect: tuple[int, int, int, int], matrix: np.ndarray) -> np.ndarray:
    x, y, width, height = rect
    result = frame.copy()
    patch = frame[y : y + height, x : x + width]
    warped = cv.warpAffine(patch, matrix, (width, height), flags=cv.INTER_LINEAR, borderMode=cv.BORDER_REFLECT)
    result[y : y + height, x : x + width] = warped
    return result


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    base = decode(args.source)
    cases: dict[str, list[np.ndarray]] = {}

    duplicate = [frame.copy() for frame in base]
    duplicate[64] = duplicate[63].copy()
    cases["fault-duplicate"] = duplicate

    blur = [frame.copy() for frame in base]
    for index in range(42, 46):
        blur[index] = cv.GaussianBlur(blur[index], (0, 0), 15)
    cases["fault-blur"] = blur

    exposure = [frame.copy() for frame in base]
    exposure[43] = np.clip(exposure[43].astype(np.float32) * 1.62 + 18, 0, 255).astype(np.uint8)
    cases["fault-exposure"] = exposure

    plate = [frame.copy() for frame in base]
    for index in range(40, 45):
        offset = (index - 39) * 5
        plate[index] = affine_patch(plate[index], (285, 285, 330, 275), np.float32([[1, 0, offset], [0, 1, 0]]))
    cases["fault-rear-jump"] = plate

    creep = [frame.copy() for frame in base]
    for index in range(58, 82):
        scale = 1 + (index - 57) * 0.0045
        creep[index] = affine_patch(
            creep[index], (260, 260, 430, 330), np.float32([[scale, 0, -33 * (scale - 1)], [0, 1, 0]])
        )
    cases["fault-damage-creep"] = creep

    early = [frame.copy() for frame in base]
    for index in range(30, 35):
        cv.ellipse(early[index], (500 - 7 * (index - 30), 520), (45, 7), -8, 0, 360, (20, 155, 255), -1, cv.LINE_AA)
    cases["fault-early-spark"] = early

    control = [frame.copy() for frame in base]
    for index in range(36, 46):
        control[index] = np.clip(control[index].astype(np.float32) * 1.035 + 1.5, 0, 255).astype(np.uint8)
    cases["control-exposure-ramp"] = control

    cases["control-reencode"] = [frame.copy() for frame in base]
    cases["control-roundtrip"] = [frame.copy() for frame in base]
    manifest = {}
    for name, frames in cases.items():
        path = args.out / f"{name}.mp4"
        encode(frames, path, crf=19 if name == "control-reencode" else 14)
        manifest[name] = {
            "path": str(path),
            "intended_change": name.removeprefix("fault-").removeprefix("control-"),
            "is_fault": name.startswith("fault-"),
        }
    (args.out / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    main()
