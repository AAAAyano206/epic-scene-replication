#!/usr/bin/env python3
"""Build per-round original-speed + same-timeline 4x slow-mo 3-seed columns,
and an all-rounds grid (rows = rounds, columns = the three same seeds).
Only ffmpeg (no daemon). Rebuild is idempotent: outputs are overwritten.
"""
import argparse, subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
IDENTITY = HERE.parent
ROOT = HERE.parents[2]
SEEDS = (9653171, 9653172, 9653173)
CELL_W, CELL_H = 448, 208


def ff(cmd):
    p = subprocess.run(["ffmpeg", "-v", "error", "-y", *cmd], capture_output=True, text=True, cwd=str(ROOT))
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-1500:])


def src(round_name, seed):
    suffix = seed - 9653168  # 9653171/72/73 -> files -3/-4/-5
    return ROOT / f"research/2026-12-23-identity/{round_name}/outputs/{round_name}-{suffix}-96.mp4"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rounds", nargs="+", default=["bare", "g001", "g002", "g003", "g004", "g005", "g006", "g007"])
    ap.add_argument("--out", default="research/2026-12-23-identity/media")
    ap.add_argument("--no-grid", action="store_true")
    a = ap.parse_args()
    out = ROOT / a.out; (out / "rounds").mkdir(parents=True, exist_ok=True)
    for r in a.rounds:
        paths = [src(r, s) for s in SEEDS]
        for p in paths:
            if not p.exists():
                raise SystemExit(f"missing {p}")
        ins = []
        for p in paths: ins += ["-i", str(p)]
        w = str(CELL_W); h = str(CELL_H)
        fc = f"[0:v]scale={w}:{h}[a];[1:v]scale={w}:{h}[b];[2:v]scale={w}:{h}[c];[a][b][c]hstack=inputs=3,setsar=1[v]"
        orig = out / "rounds" / f"{r}-seed3cols-orig.mp4"
        ff([*ins, "-filter_complex", fc, "-map", "[v]", "-an", "-c:v", "libx264", "-crf", "23", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(orig)])
        slow = out / "rounds" / f"{r}-seed3cols-slow4x.mp4"
        ff([*ins, "-filter_complex", fc.replace(",setsar=1[v]", ",setsar=1,setpts=4*(PTS-STARTPTS)[v]"), "-map", "[v]", "-an", "-r", "24", "-c:v", "libx264", "-crf", "23", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(slow)])
        print("built", r, orig.stat().st_size, slow.stat().st_size, flush=True)
    if a.no_grid: return
    rows = [out / "rounds" / f"{r}-seed3cols-orig.mp4" for r in a.rounds]
    ins = []
    for p in rows: ins += ["-i", str(p)]
    n = len(rows)
    fc = "".join(f"[{i}:v]" for i in range(n)) + f"vstack=inputs={n},setsar=1[v]"
    grid = out / "all-rounds-seed3cols-orig.mp4"
    ff([*ins, "-filter_complex", fc, "-map", "[v]", "-an", "-c:v", "libx264", "-crf", "23", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(grid)])
    slowg = out / "all-rounds-seed3cols-slow4x.mp4"
    ff([*ins, "-filter_complex", fc.replace(",setsar=1[v]", ",setsar=1,setpts=4*(PTS-STARTPTS)[v]"), "-map", "[v]", "-an", "-r", "24", "-c:v", "libx264", "-crf", "23", "-preset", "veryfast", "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(slowg)])
    # same-moment stills at frames 0 / 48 / 84 for the grid
    for fr in (0, 48, 84):
        ff(["-i", str(grid), "-vf", f"select=eq(n\\,{fr})", "-frames:v", "1", "-q:v", "2", str(out / f"all-rounds-seed3cols-f{fr:02d}.jpg")])
    print("grid", grid.stat().st_size, slowg.stat().st_size, flush=True)


if __name__ == "__main__":
    main()
