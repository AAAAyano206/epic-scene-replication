#!/usr/bin/env python3
"""Rebuild review/compare-bare-vs-*-slow4x.mp4 by holding every composited frame exactly 4 times.
Input: original-speed 96-frame comparison mp4 (already side-by-side with labels).
Output: 384 frames, 24 fps, 16.000 s; no interpolation, no fps-filter rounding.
"""
import json, subprocess, sys
from pathlib import Path
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
REVIEW = ROOT / "review"


def read_frames(path, expected=96):
    cap = cv2.VideoCapture(str(path)); out = []
    while True:
        ok, f = cap.read()
        if not ok:
            break
        out.append(f)
    cap.release()
    if len(out) != expected:
        raise SystemExit(f"{path}: expected {expected} frames, got {len(out)}")
    return out


def hold4x(src, dst):
    frames = read_frames(src, 96)
    h, w = frames[0].shape[:2]
    tmp = dst.with_name(dst.stem + ".tmp.mp4")
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24",
           "-s", f"{w}x{h}", "-r", "24", "-i", "-", "-frames:v", "384", "-an",
           "-c:v", "libx264", "-crf", "18", "-preset", "veryfast", "-pix_fmt", "yuv420p",
           "-movflags", "+faststart", str(tmp)]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for f in frames:
        buf = f.tobytes()
        for _ in range(4):
            p.stdin.write(buf)
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit(f"ffmpeg failed for {dst}")
    tmp.replace(dst)


def verify(src, dst):
    a = read_frames(src, 96); b = read_frames(dst, 384)
    maes = []; excess = []
    for i in range(96):
        for k in range(4):
            mae = float(np.abs(b[4 * i + k].astype(np.float32) - a[i]).mean())
            maes.append(mae)
            excess.append(mae - float(np.abs(b[4 * i].astype(np.float32) - a[i]).mean()))
    cap = cv2.VideoCapture(str(dst)); fps = cap.get(cv2.CAP_PROP_FPS); cap.release()
    return {"frames": len(b), "fps": fps, "duration_s": len(b) / fps, "max_mae": round(max(maes), 4),
            "mean_mae": round(float(np.mean(maes)), 4), "max_excess_vs_first": round(max(excess), 4)}


def main():
    report = {}
    for src in sorted(REVIEW.glob("compare-bare-vs-*.mp4")):
        if src.name.endswith("-slow4x.mp4"):
            continue
        dst = src.with_name(src.stem + "-slow4x.mp4")
        hold4x(src, dst)
        q = verify(src, dst)
        q["pass"] = (q["frames"] == 384 and abs(q["fps"] - 24.0) < 1e-6 and abs(q["duration_s"] - 16.0) < 1e-6 and q["max_mae"] < 3.0 and q["max_excess_vs_first"] < 1.5)
        report[src.name] = q
        print(src.name, q, flush=True)
    out = ROOT / "evidence" / "compare-slow4x-qa.json"
    out.write_text(json.dumps({"note": "each composited original-speed frame held 4 consecutive times; compared after H.264 re-encode", "files": report, "all_pass": all(v["pass"] for v in report.values())}, ensure_ascii=False, indent=2) + "\n")
    print("all_pass", all(v["pass"] for v in report.values()))
    if not all(v["pass"] for v in report.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
