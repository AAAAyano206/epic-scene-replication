#!/usr/bin/env python3
"""Export G51 public silent raw takes (H.264 stream copy, 1344x768, 107 frames) to review media:
  media/<name>-96.mp4   first 96 frames, rows 72:696 -> 1344x624, 24 fps
  media/<name>-slow4x.mp4  exact per-frame 4x hold (384 frames, 16 s)
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import cv2

G51 = Path(__file__).resolve().parents[1]
TAKES = G51 / "takes"
MEDIA = G51 / "media"
EVID = G51 / "evidence"


def sha(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def probe(p: Path) -> dict:
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0",
         "-show_entries", "stream=width,height,r_frame_rate,nb_frames,duration,codec_name,pix_fmt",
         "-of", "json", str(p)], capture_output=True, text=True, check=True)
    s = json.loads(r.stdout)["streams"][0]
    return {
        "width": int(s["width"]), "height": int(s["height"]),
        "fps": s["r_frame_rate"], "frames": int(s["nb_frames"]),
        "duration": float(s["duration"]), "codec": s["codec_name"], "pix_fmt": s["pix_fmt"],
    }


def build_96(name: str) -> dict:
    src = TAKES / f"{name}.mp4"
    if not src.is_file():
        raise SystemExit(f"missing take {src}")
    cap = cv2.VideoCapture(str(src))
    frames = []
    for _ in range(96):
        ok, im = cap.read()
        if not ok:
            raise SystemExit(f"{name}: incomplete decode")
        if im.shape[:2] != (768, 1344):
            raise SystemExit(f"{name}: unexpected raw shape {im.shape}")
        frames.append(im[72:696].copy())
    cap.release()
    dst = MEDIA / f"{name}-96.mp4"
    tmp = dst.with_suffix(".tmp.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", "1344x624", "-r", "24", "-i", "-", "-an", "-c:v", "libx264",
           "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", str(tmp)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in frames:
        p.stdin.write(f.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit(f"ffmpeg failed {name}")
    tmp.replace(dst)
    meta = probe(dst)
    if (meta["width"], meta["height"], meta["frames"], meta["fps"]) != (1344, 624, 96, "24/1"):
        raise SystemExit(f"{name}: bad media metadata {meta}")
    return {"name": name, "raw_public_silent": f"takes/{name}.mp4", "raw_public_silent_sha256": sha(src),
            "media": f"media/{name}-96.mp4", "media_sha256": sha(dst), **meta}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("names", nargs="*")
    ap.add_argument("--skip-slow", action="store_true")
    a = ap.parse_args()
    MEDIA.mkdir(exist_ok=True)
    EVID.mkdir(exist_ok=True)
    names = a.names or sorted(p.name[:-4] for p in TAKES.glob("*.mp4"))
    out = []
    for n in names:
        rec = build_96(n)
        out.append(rec)
        print("96", n, rec["media_sha256"][:16], rec["frames"], rec["fps"])
    if not a.skip_slow:
        r = subprocess.run(
            [sys.executable, str(G51 / "tools/make_slow4x.py"), *names],
            capture_output=True, text=True, timeout=600,
        )
        print(r.stdout.strip())
        if r.returncode != 0:
            raise SystemExit(r.stderr)
        for rec in out:
            n = rec["name"]
            sp = MEDIA / f"{n}-slow4x.mp4"
            m = probe(sp)
            if (m["width"], m["height"], m["frames"], m["fps"]) != (1344, 624, 384, "24/1"):
                raise SystemExit(f"{n}: bad slow4x metadata {m}")
            rec["slow4x"] = f"media/{n}-slow4x.mp4"
            rec["slow4x_sha256"] = sha(sp)
            rec["slow4x_meta"] = m
    mp = EVID / "media.json"
    old = json.loads(mp.read_text()) if mp.is_file() else {"schema": "g51-public-media/1", "items": {}}
    for rec in out:
        old["items"][rec["name"]] = rec
    mp.write_text(json.dumps(old, indent=2, ensure_ascii=False) + "\n")
    print("wrote", mp)


if __name__ == "__main__":
    main()
