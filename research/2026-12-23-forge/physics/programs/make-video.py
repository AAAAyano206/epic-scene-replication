#!/usr/bin/env python3
"""Synchronize F with original and differentiable roof-state curves."""
from __future__ import annotations

import subprocess
from pathlib import Path

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parents[1]
EVIDENCE = HERE / "evidence"
OUTPUTS = HERE / "outputs"
SOURCE_VIDEO = ROOT / "research/2026-12-23-rebar/outputs/support.mp4"
SOURCE_STATE = ROOT / "research/2026-12-23-spindle/free/evidence/states.csv"


def polyline(canvas: np.ndarray, values: np.ndarray, upto: int, colour: tuple[int, int, int],
             maximum: float, top: int = 50, bottom: int = 270) -> None:
    width = canvas.shape[1]
    x = np.linspace(58, width - 25, len(values))[:upto]
    y = bottom - np.clip(values[:upto] / maximum, 0.0, 1.0) * (bottom - top)
    points = np.column_stack([x, y]).astype("i4")
    if len(points) > 1:
        cv.polylines(canvas, [points], False, colour, 3, cv.LINE_AA)


def chart(tick: int, base: np.ndarray, candidate: np.ndarray, load: np.ndarray, width: int) -> np.ndarray:
    image = np.full((310, width, 3), (25, 37, 45), dtype="u1")
    cv.rectangle(image, (58, 50), (width - 25, 270), (55, 72, 82), 1)
    for mm in (0, 40, 80, 120, 160):
        y = int(270 - mm / 160 * 220)
        cv.line(image, (58, y), (width - 25, y), (43, 58, 67), 1)
        cv.putText(image, str(mm), (8, y + 6), cv.FONT_HERSHEY_SIMPLEX, .55, (170, 188, 197), 1, cv.LINE_AA)
    polyline(image, base * 1000.0, tick + 1, (225, 211, 91), 160.0)
    polyline(image, candidate * 1000.0, tick + 1, (101, 222, 167), 160.0)
    # Load is scaled only as a timing guide and is labelled separately.
    polyline(image, load, tick + 1, (112, 171, 240), max(float(load.max()), 1.0))
    x = int(58 + tick / 479 * (width - 83))
    cv.line(image, (x, 48), (x, 272), (240, 240, 240), 1, cv.LINE_AA)
    cv.putText(image, "roof travel (mm)", (8, 24), cv.FONT_HERSHEY_SIMPLEX, .57, (214, 225, 231), 1, cv.LINE_AA)
    cv.putText(image, "F baseline", (240, 25), cv.FONT_HERSHEY_SIMPLEX, .57, (225, 211, 91), 2, cv.LINE_AA)
    cv.putText(image, "1440 Hz differentiable candidate", (390, 25), cv.FONT_HERSHEY_SIMPLEX, .57, (101, 222, 167), 2, cv.LINE_AA)
    cv.putText(image, "instantaneous contact timing", (750, 25), cv.FONT_HERSHEY_SIMPLEX, .57, (112, 171, 240), 2, cv.LINE_AA)
    cv.putText(image, f"tick {tick:03d}  {tick / 120:5.3f} s", (width - 245, 298), cv.FONT_HERSHEY_SIMPLEX, .58, (230, 235, 238), 1, cv.LINE_AA)
    return image


def main() -> None:
    state = np.genfromtxt(SOURCE_STATE, delimiter=",", names=True)
    candidate = np.genfromtxt(EVIDENCE / "roof-state-1440.csv", delimiter=",", names=True)
    trace = np.genfromtxt(EVIDENCE / "roof-loads-1440.csv", delimiter=",", names=True)
    base = np.maximum(np.column_stack([state[f"d{i}"] for i in range(4)]), 0.0).max(1)
    predicted = np.column_stack([candidate[f"d{i}_m"] for i in range(4)]).max(1)
    load = np.column_stack([trace[f"f{i}_N"] for i in range(4)]).reshape(480, 12, 4).max((1, 2))
    cap = cv.VideoCapture(str(SOURCE_VIDEO))
    fps = cap.get(cv.CAP_PROP_FPS)
    width, height = int(cap.get(cv.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv.CAP_PROP_FRAME_HEIGHT))
    frames = int(cap.get(cv.CAP_PROP_FRAME_COUNT))
    assert fps == 24 and frames == 96 and width == 1344 and height == 624
    OUTPUTS.mkdir(parents=True, exist_ok=True)
    temporary = OUTPUTS / "physics-sync.avi"
    writer = cv.VideoWriter(str(temporary), cv.VideoWriter_fourcc(*"MJPG"), fps, (width, height + 310))
    for frame in range(frames):
        ok, picture = cap.read()
        assert ok
        tick = min(frame * 5 + 2, 479)
        panel = chart(tick, base, predicted, load, width)
        cv.putText(picture, "Rebar F image is unchanged; curves are synchronized diagnostics", (22, 38),
                   cv.FONT_HERSHEY_SIMPLEX, .66, (245, 245, 245), 2, cv.LINE_AA)
        writer.write(np.vstack([panel, picture]))
    cap.release(); writer.release()
    output = OUTPUTS / "physics-sync.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(temporary),
                    "-an", "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(output)], check=True)
    temporary.unlink()
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(output),
                    "-an", "-c:v", "copy", "-bsf:v",
                    "setts=pts=4*PTS:dts=4*DTS:duration=4*DURATION", "-movflags", "+faststart",
                    str(OUTPUTS / "physics-sync-slow.mp4")], check=True)
    print(output)


if __name__ == "__main__":
    main()
