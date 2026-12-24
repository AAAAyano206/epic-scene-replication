#!/usr/bin/env python3
"""Author post-unblinding pixel diagnostic for G52 (NOT blind, NOT a gate).

Compares the decoded 1344x624 96-frame evaluation media of each matched pair
(G51 G2 rebound control vs G52 new norebound), and the decoded source reference
pair. Writes only JSON to the requested path. Run from any directory.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
G51 = ROOT / "research/2026-12-24-g51"
G52 = ROOT / "research/2026-12-24-g52"


def frames(path: Path):
    cap = cv2.VideoCapture(str(path))
    out = []
    while True:
        ok, im = cap.read()
        if not ok:
            break
        out.append(im)
    cap.release()
    return out


def diff_stats(a, b):
    d = np.abs(a.astype(np.int16) - b.astype(np.int16))
    mx = d.max(axis=2)
    red_a = (a[:, :, 2].astype(int) > 190) & (a[:, :, 1].astype(int) < 130) & (a[:, :, 0].astype(int) < 120)
    red_b = (b[:, :, 2].astype(int) > 190) & (b[:, :, 1].astype(int) < 130) & (b[:, :, 0].astype(int) < 120)
    for r in (red_a, red_b):
        r[:2] = False
        r[:, :400] = False
        r[480:, :] = False
    return {
        "mae": float(d.mean()),
        "px_gt8": int((mx > 8).sum()),
        "px_gt24": int((mx > 24).sum()),
        "px_gt40": int((mx > 40).sum()),
        "max": int(mx.max()),
        "top_mae": float(mx[:120].mean()),
        "top_px_gt24": int((mx[:120] > 24).sum()),
        "red_iou": float((red_a & red_b).sum() / max(1, (red_a | red_b).sum())),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    a = ap.parse_args()
    src_reb = frames(G51 / "inputs/support-rebound/support.mp4")
    src_no = frames(G51 / "inputs/support-norebound/support.mp4")
    assert len(src_reb) == len(src_no) == 96
    source = []
    for f, (x, y) in enumerate(zip(src_reb, src_no)):
        d = np.abs(x.astype(np.int16) - y.astype(np.int16))
        mx = d.max(axis=2)
        source.append({"f": f, "any_pixels": int((mx > 0).sum()), "mae": float(d.mean()), "max": int(mx.max())})
    out = {
        "schema": "g52-postunblind-author-diagnostic-recompute/1",
        "role": "NON-BLIND author diagnostic only; not reviewer evidence, not a gate",
        "source": {
            "frames_compared": 96,
            "frames_with_any_diff": [r["f"] for r in source if r["any_pixels"]],
            "any_pixels_total_F0_36": sum(r["any_pixels"] for r in source[:37]),
            "first_diff_F37": source[37],
        },
        "pairs": {},
    }
    for seed in (1, 2, 3):
        old = frames(G51 / f"media/g2-rebound-s{seed}-96.mp4")
        new = frames(G52 / f"media/g52-norebound-s{seed}-96.mp4")
        assert len(old) == len(new) == 96
        rows = [{"f": i, **diff_stats(x, y)} for i, (x, y) in enumerate(zip(old, new))]
        out["pairs"][f"seed{seed}"] = {
            "old_control": f"G51 media/g2-rebound-s{seed}-96.mp4",
            "new_take": f"G52 media/g52-norebound-s{seed}-96.mp4",
            "preF0_36": {
                "mean_per_frame": {k: float(np.mean([r[k] for r in rows[:37]])) for k in ("mae", "px_gt24", "top_mae", "top_px_gt24", "red_iou")},
                "frames_with_px_gt8": sum(r["px_gt8"] > 0 for r in rows[:37]),
            },
            "postF37_95": {
                "mean_per_frame": {k: float(np.mean([r[k] for r in rows[37:]])) for k in ("mae", "px_gt24", "top_mae", "top_px_gt24", "red_iou")},
            },
            "rows": rows,
        }
    Path(a.out).write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")
    print(str(a.out))


if __name__ == "__main__":
    main()
