"""Trim a new Cosmos result, make playback comparisons, and measure alignment."""

from __future__ import annotations

import hashlib
import json
import subprocess as sp
import sys
from pathlib import Path

import cv2 as cv
import numpy as np


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
OUT = HERE / "outputs"
CONTROL = HERE / "controls"


def run(*args: str) -> None:
    sp.run(args, check=True)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def decode(path: Path) -> list[np.ndarray]:
    cap = cv.VideoCapture(str(path))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    return frames


def main(raw: Path) -> None:
    assert raw.is_file()
    OUT.mkdir(exist_ok=True)
    world = OUT / "world.mp4"
    physical = OUT / "physical-30.mp4"
    compare = OUT / "compare.mp4"
    slow = OUT / "world-slow.mp4"
    compare_slow = OUT / "compare-slow.mp4"
    run("ffmpeg", "-v", "error", "-y", "-i", str(raw), "-vf", "crop=832:386:0:47",
        "-frames:v", "120", "-an", "-c:v", "libx264", "-crf", "14", "-preset", "fast",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(world))
    run("ffmpeg", "-v", "error", "-y", "-i", str(ROOT / "research/2026-12-23-rebar/outputs/support-120.mp4"),
        "-vf", "fps=30,scale=832:386", "-frames:v", "120",
        "-an", "-c:v", "libx264", "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", str(physical))
    run("ffmpeg", "-v", "error", "-y", "-i", str(physical), "-i", str(world),
        "-filter_complex", "[0:v]pad=iw+8:ih:0:0:black[a];[a][1:v]hstack=inputs=2",
        "-frames:v", "120", "-an", "-c:v", "libx264", "-crf", "16", "-preset", "fast",
        "-pix_fmt", "yuv420p", str(compare))
    for source, target in ((world, slow), (compare, compare_slow)):
        run("ffmpeg", "-v", "error", "-y", "-i", str(source), "-vf", "setpts=5*PTS",
            "-r", "6", "-an", "-c:v", "libx264", "-crf", "15", "-preset", "fast",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target))

    frames = decode(world)
    assert len(frames) == 120
    masks = np.load(CONTROL / "visible.npz")["visible"]
    assert masks.shape == (120, 624, 1344)
    coverages = []
    gray_delta = []
    previous = None
    unique = set()
    sheets = []
    for index, frame in enumerate(frames):
        gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY)
        unique.add(hashlib.sha256(frame.tobytes()).digest())
        if previous is not None:
            gray_delta.append(float(cv.absdiff(gray, previous).mean()))
        previous = gray
        mask = cv.resize(masks[index].astype(np.uint8), (832, 386), interpolation=cv.INTER_NEAREST)
        boundary = cv.morphologyEx(mask, cv.MORPH_GRADIENT, np.ones((5, 5), np.uint8)) > 0
        edges = cv.Canny(gray, 35, 90, L2gradient=True)
        near = cv.dilate(edges, np.ones((7, 7), np.uint8)) > 0
        if boundary.sum() > 25:
            coverages.append(float((near & boundary).sum() / boundary.sum()))
        if index in (0, 15, 30, 45, 60, 75, 90, 105, 119):
            sheets.append(frame)
    cv.imwrite(str(OUT / "review.jpg"), np.vstack([np.hstack(sheets[i:i + 3]) for i in range(0, 9, 3)]),
               [cv.IMWRITE_JPEG_QUALITY, 94])
    report = {
        "result": "new Cosmos3-Nano-Sim-Transfer depth-conditioned sample",
        "frames": len(frames),
        "fps": 30,
        "duration_s": 4,
        "unique_decoded_frames": len(unique),
        "visible_boundary_edge_coverage_mean": round(float(np.mean(coverages)), 6),
        "visible_boundary_edge_coverage_min": round(float(np.min(coverages)), 6),
        "mean_adjacent_gray_change": round(float(np.mean(gray_delta)), 6),
        "max_adjacent_gray_change": round(float(np.max(gray_delta)), 6),
        "limitations": [
            "boundary coverage measures image edges near projected visible geometry, not identity or damage correctness",
            "background depth is an analytic road/horizon prior, not a measured street reconstruction",
            "single seed and single camera; no cross-template claim",
        ],
        "files": {path.name: {"bytes": path.stat().st_size, "sha256": sha(path)} for path in OUT.glob("*.mp4")},
    }
    (HERE / "evidence.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
