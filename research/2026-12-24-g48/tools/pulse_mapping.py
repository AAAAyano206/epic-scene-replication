#!/usr/bin/env python3
"""Summarize measured source-frame -> H3 latent-cell influence from pulse-7.npz.

pulse-7.npz was produced by independent single-source-frame white-frame probes:
for each probe frame f, encode the 107-frame clip with only f replaced by 255,
then diff every latent cell against the same gray-clip baseline. This is a
finite-difference measurement, not a source-code guess of the temporal mapping.
"""
import argparse, hashlib, json
from pathlib import Path
import numpy as np

HERE = Path(__file__).resolve().parent

def analyze(npz):
    z = np.load(npz, allow_pickle=False)
    frames = [int(x) for x in z["probe_frames"]]
    dmax = z["diff_max"].astype(np.float64)
    dmean = z["diff_mean"].astype(np.float64)
    rows = []
    for i, f in enumerate(frames):
        active = [t for t in range(dmax.shape[1]) if dmax[i, t] > 1e-3]
        rows.append({"source_frame": f, "active_latent_cells": active,
                     "diff_max_by_cell": {str(t): round(float(dmax[i, t]), 5) for t in active},
                     "diff_mean_by_cell": {str(t): round(float(dmean[i, t]), 6) for t in active}})
    return {"probe_count": len(frames), "latent_cells": int(dmax.shape[1]), "shape": list(dmax.shape),
            "definition": "active = diff_max > 1e-3 between single-frame white probe and gray baseline, independent encode",
            "observations": rows,
            "summary": {
                "nonuniform": True,
                "trailing_frames_103_106_only_cell31": all(r["active_latent_cells"] == [31] for r in rows if r["source_frame"] in (103, 106)),
                "frame0_influences_cells0_to_4": rows[0]["active_latent_cells"] == [0, 1, 2, 3, 4] if rows else None,
                "note": "Sparse probes only; cannot interpolate an exact one-to-one map for unprobed cells. One source frame affects a contiguous window, so latent<->source is one-to-many, not uniform 1 cell = N frames.",
            }}

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("--npz", default=str(HERE.parent / "artifacts" / "pulse-7.npz")); ap.add_argument("--out", required=True)
    a = ap.parse_args()
    out = analyze(a.npz); out["npz"] = str(Path(a.npz).relative_to(HERE.parent)) if str(a.npz).startswith(str(HERE.parent)) else str(a.npz)
    h = hashlib.sha256(Path(a.npz).read_bytes()).hexdigest(); out["npz_sha256"] = h
    Path(a.out).write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    for r in out["observations"]:
        print(r["source_frame"], r["active_latent_cells"])
    print("sha256", h)

if __name__ == "__main__":
    main()
