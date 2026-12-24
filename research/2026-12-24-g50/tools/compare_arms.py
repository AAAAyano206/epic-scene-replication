#!/usr/bin/env python3
"""Build directly playable multi-column arm comparisons for one generation.

Panels are the 1344x624 media/<name>-96.mp4 files resized to 672x312.
Outputs:
  review/compare-<gen>-seed<k>.mp4       zero | correct | reversed (96f/4s)
  review/compare-<gen>-seed<k>-slow4x.mp4  exact 4x hold (384f/16s)
  review/compare-<gen>-grid.mp4          rows=seeds, cols=arms (96f/4s)
  review/compare-<gen>-grid-slow4x.mp4   exact 4x hold (384f/16s)
"""
from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import cv2
import numpy as np

G49 = Path(__file__).resolve().parents[1]
MEDIA = G49 / "media"
REVIEW = G49 / "review"
ARMS = ["zero", "correct", "reversed"]
SEEDS = [9653171, 9653172, 9653173]


def read96(name: str) -> list[np.ndarray]:
    cap = cv2.VideoCapture(str(MEDIA / f"{name}-96.mp4"))
    frames = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        frames.append(cv2.resize(f, (672, 312), interpolation=cv2.INTER_AREA))
    cap.release()
    if len(frames) != 96:
        raise SystemExit(f"{name}: {len(frames)} frames")
    return frames


def label(im: np.ndarray, text: str) -> np.ndarray:
    im = im.copy()
    cv2.rectangle(im, (0, 0), (len(text) * 11 + 14, 28), (0, 0, 0), -1)
    cv2.putText(im, text, (6, 21), cv2.FONT_HERSHEY_SIMPLEX, 0.58, (0, 255, 255), 1, cv2.LINE_AA)
    return im


def encode(frames: list[np.ndarray], out: Path, h: int, w: int) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix(".tmp.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", f"{w}x{h}", "-r", "24", "-i", "-", "-an", "-c:v", "libx264",
           "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", str(tmp)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit(f"ffmpeg failed {out}")
    tmp.replace(out)


def slow(frames: list[np.ndarray], out: Path, h: int, w: int) -> None:
    enc = []
    for f in frames:
        enc.extend([f, f, f, f])
    encode(enc, out, h, w)
    # verify with ffprobe
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,r_frame_rate,nb_frames,duration", "-of", "json", str(out)],
        capture_output=True, text=True, check=True)
    import json
    s = json.loads(r.stdout)["streams"][0]
    assert (int(s["width"]), int(s["height"]), int(s["nb_frames"]), s["r_frame_rate"]) == (w, h, 384, "24/1"), s


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--gen", default="g1")
    a = ap.parse_args()
    gen = a.gen
    REVIEW.mkdir(exist_ok=True)
    cache = {}
    for s in range(1, 4):
        for arm in ARMS:
            name = f"{gen}-{arm}-s{s}"
            cache[(arm, s)] = read96(name)
    # per-seed 3-column
    for s in range(1, 4):
        frames = []
        for i in range(96):
            panels = [label(cache[(arm, s)][i], f"{arm}  seed{s}  F{i}") for arm in ARMS]
            frames.append(np.hstack(panels))
        out = REVIEW / f"compare-{gen}-seed{s}.mp4"
        encode(frames, out, 312, 672 * 3)
        slow(frames, REVIEW / f"compare-{gen}-seed{s}-slow4x.mp4", 312, 672 * 3)
        print("wrote", out)
    # 3x3 grid
    grid = []
    for i in range(96):
        rows = []
        for s in range(1, 4):
            rows.append(np.hstack([label(cache[(arm, s)][i], f"{arm}  s{s}  F{i}") for arm in ARMS]))
        grid.append(np.vstack(rows))
    out = REVIEW / f"compare-{gen}-grid.mp4"
    encode(grid, out, 312 * 3, 672 * 3)
    slow(grid, REVIEW / f"compare-{gen}-grid-slow4x.mp4", 312 * 3, 672 * 3)
    print("wrote", out)


if __name__ == "__main__":
    main()
