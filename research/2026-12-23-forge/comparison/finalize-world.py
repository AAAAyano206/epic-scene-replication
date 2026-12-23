"""Create four-second deliveries and comparable evidence for W2/W3."""

from __future__ import annotations

import hashlib
import json
import subprocess as sp
import sys
from pathlib import Path

import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parents[3]


def command(*args: str) -> None:
    sp.run(args, check=True)


def decode(path: Path) -> list[np.ndarray]:
    cap = cv.VideoCapture(str(path)); frames = []
    while True:
        ok, frame = cap.read()
        if not ok: break
        frames.append(frame)
    cap.release(); return frames


def main(folder: Path) -> None:
    out = folder / "outputs"; out.mkdir(exist_ok=True)
    raw, world = folder / "raw.mp4", out / "world.mp4"
    physical, compare = out / "physical-30.mp4", out / "compare.mp4"
    command("ffmpeg", "-v", "error", "-y", "-i", str(raw), "-vf", "crop=832:386:0:47",
            "-frames:v", "120", "-an", "-c:v", "libx264", "-crf", "14", "-preset", "fast",
            "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(world))
    command("ffmpeg", "-v", "error", "-y", "-i", str(ROOT / "research/2026-12-23-rebar/outputs/support-120.mp4"),
            "-vf", "fps=30,scale=832:386", "-frames:v", "120", "-an", "-c:v", "libx264",
            "-crf", "14", "-preset", "fast", "-pix_fmt", "yuv420p", str(physical))
    command("ffmpeg", "-v", "error", "-y", "-i", str(physical), "-i", str(world),
            "-filter_complex", "[0:v]pad=iw+8:ih:0:0:black[a];[a][1:v]hstack=inputs=2", "-frames:v", "120",
            "-an", "-c:v", "libx264", "-crf", "16", "-preset", "fast", "-pix_fmt", "yuv420p", str(compare))
    for source, target in ((world, out / "world-slow.mp4"), (compare, out / "compare-slow.mp4")):
        command("ffmpeg", "-v", "error", "-y", "-i", str(source), "-vf", "setpts=5*PTS", "-r", "6",
                "-an", "-c:v", "libx264", "-crf", "15", "-preset", "fast", "-pix_fmt", "yuv420p", str(target))
    frames = decode(world); assert len(frames) == 120
    masks = np.load(folder.parent / "world2/controls/geometry.npz")["visible"]
    coverage, delta, unique, previous, selected = [], [], set(), None, []
    for index, frame in enumerate(frames):
        gray = cv.cvtColor(frame, cv.COLOR_BGR2GRAY); unique.add(hashlib.sha256(frame.tobytes()).digest())
        if previous is not None: delta.append(float(cv.absdiff(gray, previous).mean()))
        previous = gray
        mask = cv.resize(masks[index].astype(np.uint8), (832, 386), interpolation=cv.INTER_NEAREST)
        boundary = cv.morphologyEx(mask, cv.MORPH_GRADIENT, np.ones((5, 5), np.uint8)) > 0
        near = cv.dilate(cv.Canny(gray, 35, 90, L2gradient=True), np.ones((7, 7), np.uint8)) > 0
        if boundary.sum() > 25: coverage.append(float((near & boundary).sum() / boundary.sum()))
        if index in (0, 15, 30, 45, 60, 75, 90, 105, 119): selected.append(frame)
    cv.imwrite(str(out / "review.jpg"), np.vstack([np.hstack(selected[i:i + 3]) for i in range(0, 9, 3)]),
               [cv.IMWRITE_JPEG_QUALITY, 94])
    files = {p.name: {"bytes": p.stat().st_size, "sha256": hashlib.sha256(p.read_bytes()).hexdigest()} for p in out.glob("*.mp4")}
    (folder / "evidence.json").write_text(json.dumps({
        "frames": 120, "fps": 30, "duration_s": 4, "unique_decoded_frames": len(unique),
        "visible_boundary_edge_coverage_mean": round(float(np.mean(coverage)), 6),
        "visible_boundary_edge_coverage_min": round(float(np.min(coverage)), 6),
        "mean_adjacent_gray_change": round(float(np.mean(delta)), 6),
        "max_adjacent_gray_change": round(float(np.max(delta)), 6),
        "metric_limits": "Edge coverage does not prove identity, contact, damage, or photorealism.", "files": files,
    }, indent=2) + "\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
