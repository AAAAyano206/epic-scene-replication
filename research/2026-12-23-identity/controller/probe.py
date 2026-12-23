#!/usr/bin/env python3
"""G47 real-video probe. Measures facts; does not judge aesthetics.

For a round directory <round>/outputs/<round>-{3,4,5}.mp4 it records sha256 of the
original files, decoded frame count, and two objective statistics:
  * late_orange_max_px: max count of saturated orange-highlight pixels in frames
    70..95 (ROI x>0.30W, y>0.18H, native 672x312), a candidate 'late glowing blob'.
  * vs_bare_mae / vs_ref_mae: mean absolute RGB error (0..255) on 336x156 frames
    against the zero-update H3 take with the same seed and against G44 geometry video.
Unknown/undecodable videos make the probe fail instead of guessing.
"""
import argparse, hashlib, json, subprocess, sys
from pathlib import Path
import numpy as np
HERE = Path(__file__).resolve().parent
IDENT = HERE.parent
ROOT = IDENT.parents[1]
REF = ROOT / ".runtime/g47/stage/clips/identity.mp4"
SEEDS = {3: 9653171, 4: 9653172, 5: 9653173}

def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""): h.update(b)
    return h.hexdigest()

def decode(p, vf, want_frames):
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(p), "-vf", vf, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    if r.returncode != 0: raise RuntimeError(f"ffmpeg failed for {p}: {r.stderr.decode()[:300]}")
    w, h = (336, 156) if "scale=336:156" in vf else (672, 312)
    a = np.frombuffer(r.stdout, np.uint8)
    if a.size % (w * h * 3): raise RuntimeError(f"partial frame decode for {p}")
    a = a.reshape(-1, h, w, 3)
    if a.shape[0] != want_frames: raise RuntimeError(f"{p}: expected {want_frames} frames, decoded {a.shape[0]}")
    return a

def raw_probe(p):
    g = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate,nb_frames", "-of", "json", str(p)], capture_output=True, check=True)
    return json.loads(g.stdout)["streams"][0]

def orange(a):
    mx, at = 0, None
    for f in range(70, min(96, a.shape[0])):
        im = a[f].astype(np.int16); R, G, B = im[..., 0], im[..., 1], im[..., 2]
        m = (R > 225) & (G > 110) & (B < 120) & ((R - G) > 30)
        m[:int(.18 * 312)] = False; m[:, :int(.30 * 672)] = False; m[:, int(.92 * 672):] = False
        c = int(m.sum())
        if c > mx: mx, at = c, f
    return mx, at

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--round", required=True, help="e.g. g001, g002, g003, bare")
    ap.add_argument("--bare-round", default="bare")
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    refp = decode(REF, "crop=1344:624:0:72,scale=336:156", 96)
    ref_mae = None
    result = {"round": a.round, "seeds": SEEDS, "reference": {"path": str(REF.relative_to(ROOT)), "sha256": sha(REF)}, "videos": [], "measurements": {}}
    for n in ("3", "4", "5"):
        p = IDENT / a.round / "outputs" / f"{a.round}-{n}.mp4"
        c = IDENT / a.round / "outputs" / f"{a.round}-{n}-96.mp4"
        b = IDENT / a.bare_round / "outputs" / f"{a.bare_round}-{n}-96.mp4"
        if not (p.exists() and c.exists() and b.exists()): raise SystemExit(f"missing evidence for seed {n}: {p} / {c} / {b}")
        meta = raw_probe(p)
        small = decode(c, "scale=336:156", 96)
        bare = decode(b, "scale=336:156", 96)
        big = decode(c, "scale=672:312", 96)
        mx, at = orange(big)
        refm = float(np.abs(small.astype(np.float32) - refp.astype(np.float32)).mean())
        barem = float(np.abs(small.astype(np.float32) - bare.astype(np.float32)).mean())
        if a.round == a.bare_round: refm_bare = refm
        else: refm_bare = float(np.abs(bare.astype(np.float32) - refp.astype(np.float32)).mean())
        gain = refm_bare - refm  # positive = candidate closer to G44 reference than zero-update control
        result["videos"].append({"suffix": n, "seed": SEEDS[int(n)], "path": str(p.relative_to(ROOT)), "sha256": sha(p), "bytes": p.stat().st_size, "frames": 96, "decoded": True, "decoded_frames": 96, "raw_frames": meta.get("nb_frames"), "width": int(meta["width"]), "height": int(meta["height"]), "fps": meta["r_frame_rate"]})
        result["measurements"][n] = {"decoded_frames": 96, "late_orange_max_px": mx, "late_orange_peak_frame": at, "vs_bare_mae": round(barem, 3), "vs_ref_mae": round(refm, 3), "bare_vs_ref_mae": round(refm_bare, 3), "gain_vs_bare_px": round(gain, 3)}
    Path(a.out).write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    print("probe", a.out, json.dumps(result["measurements"], ensure_ascii=False))

if __name__ == "__main__":
    main()
