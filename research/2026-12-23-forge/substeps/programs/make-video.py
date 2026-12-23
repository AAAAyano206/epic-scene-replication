#!/usr/bin/env python3
"""Synchronize three full forward replays with the unchanged Rebar F picture."""
from __future__ import annotations

import subprocess
from pathlib import Path

import cv2 as cv
import numpy as np


ROOT = Path(__file__).resolve().parents[4]
HERE = Path(__file__).resolve().parents[1]
E = HERE / "evidence"
O = HERE / "outputs"
SOURCE = ROOT / "research/2026-12-23-rebar/outputs/support.mp4"


def line(image, values, tick, colour, maximum, top=52, bottom=268):
    width = image.shape[1]
    x = np.linspace(60, width - 24, len(values))[:tick + 1]
    y = bottom - np.clip(values[:tick + 1] / maximum, 0, 1) * (bottom - top)
    points = np.column_stack([x, y]).astype("i4")
    if len(points) > 1:
        cv.polylines(image, [points], False, colour, 3, cv.LINE_AA)


def main() -> None:
    states = {scale: np.genfromtxt(E / f"forward-roof-{scale}.csv", delimiter=",", names=True)
              for scale in ("090", "100", "110")}
    roof = {scale: np.maximum(np.column_stack([state[f"d{i}"] for i in range(4)]), 0).max(1) * 1000
            for scale, state in states.items()}
    base_xyz = np.column_stack([states["100"][name] for name in ("x", "y", "z")])
    delta = {scale: np.linalg.norm(np.column_stack([state[name] for name in ("x", "y", "z")]) - base_xyz, axis=1) * 1000
             for scale, state in states.items()}
    cap = cv.VideoCapture(str(SOURCE))
    fps, frames = cap.get(cv.CAP_PROP_FPS), int(cap.get(cv.CAP_PROP_FRAME_COUNT))
    width, height = int(cap.get(cv.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv.CAP_PROP_FRAME_HEIGHT))
    assert fps == 24 and frames == 96
    O.mkdir(parents=True, exist_ok=True)
    temporary = O / "substep-sync.avi"
    writer = cv.VideoWriter(str(temporary), cv.VideoWriter_fourcc(*"MJPG"), fps, (width, height + 310))
    colours = {"090": (93, 184, 244), "100": (100, 222, 167), "110": (238, 177, 109)}
    for frame in range(frames):
        ok, picture = cap.read(); assert ok
        tick = min(frame * 5 + 2, 479)
        panel = np.full((310, width, 3), (25, 37, 45), dtype="u1")
        cv.rectangle(panel, (60, 52), (width - 24, 268), (55, 72, 82), 1)
        for mm in (0, 40, 80, 120, 160):
            y = int(268 - mm / 160 * 216)
            cv.line(panel, (60, y), (width - 24, y), (43, 58, 67), 1)
            cv.putText(panel, str(mm), (9, y + 6), cv.FONT_HERSHEY_SIMPLEX, .55, (170, 188, 197), 1, cv.LINE_AA)
        for scale in colours:
            line(panel, roof[scale], tick, colours[scale], 160.0)
        contact_x = int(60 + 198 / 479 * (width - 84))
        cv.line(panel, (contact_x, 52), (contact_x, 268), (195, 195, 195), 1, cv.LINE_AA)
        x = int(60 + tick / 479 * (width - 84))
        cv.line(panel, (x, 50), (x, 270), (245, 245, 245), 1, cv.LINE_AA)
        cv.putText(panel, "roof travel (mm)", (9, 24), cv.FONT_HERSHEY_SIMPLEX, .56, (220, 230, 234), 1, cv.LINE_AA)
        for j, (scale, label) in enumerate((("090", "post-contact force 90%"), ("100", "parent 100%"), ("110", "post-contact force 110%"))):
            cv.putText(panel, label, (225 + j * 300, 25), cv.FONT_HERSHEY_SIMPLEX, .56, colours[scale], 2, cv.LINE_AA)
        cv.putText(panel, f"pose delta 90/110: {delta['090'][tick]:.1f}/{delta['110'][tick]:.1f} mm",
                   (60, 298), cv.FONT_HERSHEY_SIMPLEX, .55, (226, 232, 235), 1, cv.LINE_AA)
        cv.putText(panel, f"tick {tick:03d}  {tick / 120:5.3f} s", (width - 245, 298),
                   cv.FONT_HERSHEY_SIMPLEX, .58, (230, 235, 238), 1, cv.LINE_AA)
        cv.putText(picture, "F image unchanged; all curves come from complete forward scene replays", (20, 38),
                   cv.FONT_HERSHEY_SIMPLEX, .65, (245, 245, 245), 2, cv.LINE_AA)
        writer.write(np.vstack([panel, picture]))
    cap.release(); writer.release()
    output = O / "substep-sync.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(temporary), "-an",
                    "-c:v", "libx264", "-crf", "18", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(output)], check=True)
    temporary.unlink()
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(output), "-an", "-c:v", "copy",
                    "-bsf:v", "setts=pts=4*PTS:dts=4*DTS:duration=4*DURATION", "-movflags", "+faststart",
                    str(O / "substep-sync-slow.mp4")], check=True)
    print(output)


if __name__ == "__main__":
    main()
