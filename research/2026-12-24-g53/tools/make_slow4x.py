#!/usr/bin/env python3
"""Build exact 4x per-frame-hold slow-motion cuts from media/<name>-96.mp4.

No interpolation and no retiming rounding: input frame n (0..95) is piped to
ffmpeg as four consecutive identical RGB/BGR frames.  The output is 96*4 = 384
frames at 24 fps = 16.000 s; the final input frame fills all four trailing
frames.  Raw takes and original-speed cuts are read-only inputs.
"""
import argparse, subprocess, sys
from pathlib import Path
import cv2

ROOT = Path(__file__).resolve().parents[1]
MEDIA = ROOT / "media"


def slow_name(name: str) -> tuple[Path, Path]:
    src = MEDIA / f"{name}-96.mp4"
    # takes/b1-s* is published as bare-s* in media/
    if not src.exists() and name.startswith("b1-"):
        src = MEDIA / f"bare-{name[3:]}-96.mp4"
    dst = MEDIA / f"{name}-slow4x.mp4"
    if name.startswith("b1-"):
        dst = MEDIA / f"bare-{name[3:]}-slow4x.mp4"
    return src, dst


def build(name: str) -> None:
    src, dst = slow_name(name)
    cap = cv2.VideoCapture(str(src))
    frames = []
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        frames.append(frame)
    cap.release()
    if len(frames) != 96:
        raise SystemExit(f"{src.name}: expected 96 frames, got {len(frames)}")
    h, w = frames[0].shape[:2]
    tmp = dst.with_suffix(".tmp.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", f"{w}x{h}", "-r", "24", "-i", "-", "-an", "-c:v", "libx264",
           "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", str(tmp)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in frames:
        for _ in range(4):
            p.stdin.write(f.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit(f"ffmpeg failed for {name}")
    tmp.replace(dst)
    print(f"{name}: {len(frames)}x4 -> 384 frames @24fps -> {dst.name}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*", help="take names, e.g. c1-s1 p4-tr-zero-s2 (default: all 24)")
    a = ap.parse_args()
    names = a.names
    if not names:
        names = sorted(p.name[:-len("-96.mp4")] for p in MEDIA.glob("*-96.mp4"))
    for n in names:
        build(n)
    print(f"built {len(names)} slow4x cuts")


if __name__ == "__main__":
    main()
