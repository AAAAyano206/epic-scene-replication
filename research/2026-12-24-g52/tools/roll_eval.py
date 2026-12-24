#!/usr/bin/env python3
"""G49 independent blind evaluator - roll direction + orientation timeline.

Usage:
    python3 roll_eval.py VIDEO [--json OUT.json] [--sheet OUT.jpg] [--max-frames 96]

Pixels are the only source of inference. The JSON never contains the input
basename: the subject is named by sha256 only, so downstream review is blind
to control labels / file names / container metadata.
"""
from __future__ import annotations
import argparse, json, math, os, statistics, sys
from collections import OrderedDict
import cv2
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lamp_tracker as lt

VERSION = "g49-roll-blind-eval-v1"
DIRECTION_MIN_DEG = 60.0
INVERTED_DEG = 144.0          # 0.8 * 180, frozen in README protocol
KEY_FRAMES = [14, 24, 28, 30, 32, 34, 40, 41, 42, 44, 46, 47, 48, 49, 50, 52, 56, 60, 64, 72, 84, 90, 95]
WINDOWS = OrderedDict([
    ("F0-13", (0, 13)), ("F14", (14, 14)), ("F24-34", (24, 34)),
    ("F40-50", (40, 50)), ("F56-84", (56, 84)),
])

def orientation_state(a: float) -> str:
    m = abs(a)
    if m < 30: return "upright"
    if m < 60: return "tilted"
    if m < 120: return "on_side"
    if m < INVERTED_DEG: return "past_side"
    return "inverted"

def crossing(rec, N, threshold):
    """First frame index where unwrapped alpha crosses |threshold| in the
    direction of its final sign. Returns None if never reached."""
    last = None
    for t in range(N):
        r = rec[t]
        if r is None: continue
        a = r["alpha_unwrapped"]
        if last is not None:
            if threshold > 0 and last < threshold <= a:
                return t
            if threshold < 0 and last > threshold >= a:
                return t
        last = a
    return None

def analyze(video_path: str, max_frames: int = 96) -> tuple[dict, list]:
    frames = lt.decode_cv2(video_path)
    N_total = len(frames)
    sha = lt.sha256_file(video_path)
    used = frames[:max_frames]
    res = lt.track(used)
    rec = res.get("rec", [None] * len(used))
    N = len(used)
    H, W = used[0].shape[:2]
    per_frame = []
    for t in range(N):
        r = rec[t]
        if r is None:
            per_frame.append({"frame": t, "alpha_raw": None, "alpha_unwrapped": None, "L": None, "R": None})
        else:
            per_frame.append({"frame": t, "alpha_raw": round(r["alpha_raw"], 2),
                              "alpha_unwrapped": round(r["alpha_unwrapped"], 2),
                              "L": [round(r["L"][0], 1), round(r["L"][1], 1)],
                              "R": [round(r["R"][0], 1), round(r["R"][1], 1)]})
    valid = [p for p in per_frame if p["alpha_unwrapped"] is not None]
    valid_idx = [p["frame"] for p in valid]
    window_counts = {k: sum(1 for t in valid_idx if lo <= t <= hi) for k, (lo, hi) in WINDOWS.items()}
    out = {
        "schema": VERSION,
        "subject_id": "sha256:" + sha,
        "video_sha256": sha,
        "decoded_frames_total": N_total,
        "frames_analyzed": N,
        "frame_size": [W, H],
        "note": "analysis uses native decoded frames; no filename/metadata/control label used for inference",
        "method": {
            "lamp_mask": f"HSV red/orange h<= {lt.RED_HSV_HI} or h>= {lt.RED_HSV_LO}, s>={lt.MIN_SAT}, v>={lt.MIN_VAL}, close {lt.MORPH_CLOSE}",
            "tracker": "two independent constant-velocity tracks seeded on first near-horizontal upright lamp pair; labels L(car-left)/R(car-right) never swap",
            "alpha_deg": "atan2(y_R - y_L, x_R - x_L), image coords x right, y down; unwrapped continuously; increasing = clockwise",
            "direction_min_deg": DIRECTION_MIN_DEG,
            "inverted_deg": INVERTED_DEG,
            "lamp_pair_gaps": sorted(set(range(N)) - set(valid_idx)),
        },
        "per_frame": per_frame,
    }
    if not valid:
        out["error"] = "no lamp pair tracked"
        out["roll_direction"] = {"label": "uncertain", "abstain": True, "confidence": "low", "reasons": ["no tail-lamp pair tracked"]}
        return out, used

    start_vals = [p["alpha_unwrapped"] for p in valid if p["frame"] <= 14]
    end_vals = [p["alpha_unwrapped"] for p in valid if p["frame"] >= 84]
    if not start_vals: start_vals = [valid[0]["alpha_unwrapped"]]
    if not end_vals: end_vals = [valid[-1]["alpha_unwrapped"]]
    start_med = statistics.median(start_vals)
    end_med = statistics.median(end_vals)
    delta = end_med - start_med
    # consecutive-frame consistency inside the roll window F24..min(84,N-1)
    hi = min(84, N - 1)
    step_deltas = []
    last = None
    for t in range(24, hi + 1):
        a = per_frame[t]["alpha_unwrapped"]
        if a is None: continue
        if last is not None:
            step_deltas.append(a - last)
        last = a
    sign = 0
    if delta >= DIRECTION_MIN_DEG: sign = 1
    elif delta <= -DIRECTION_MIN_DEG: sign = -1
    # trend consistency = net signed progress / total variation of unwrapped
    # alpha in the roll window; tiny sub-degree jitter on plateaus is not a
    # direction reversal, a sustained opposite sweep is.
    if sign != 0 and step_deltas and sum(abs(d) for d in step_deltas) > 0:
        consistency = max(0.0, sum(step_deltas) * sign) / sum(abs(d) for d in step_deltas)
    else:
        consistency = 0.0
    coverage = len(valid) / N
    # pre-registration measurable-eligibility: F24-34 >=3 and F40-56 >=3 valid pair frames
    c_24_34 = sum(1 for t in valid_idx if 24 <= t <= 34)
    c_40_56 = sum(1 for t in valid_idx if 40 <= t <= 56)
    reasons = []
    if sign == 0:
        reasons.append(f"|signed delta| {abs(delta):.1f} deg < {DIRECTION_MIN_DEG} deg")
    if c_24_34 < 3: reasons.append(f"only {c_24_34} measurable frames in F24-34 (<3)")
    if c_40_56 < 3: reasons.append(f"only {c_40_56} measurable frames in F40-56 (<3)")
    if coverage < 0.6: reasons.append(f"lamp-pair coverage {coverage:.2f} < 0.60")
    if sign != 0 and consistency < 0.50: reasons.append(f"trend consistency {consistency:.2f} < 0.50")
    uncertain = len(reasons) > 0
    if uncertain:
        label = "uncertain"; conf = "low"
    else:
        label = "clockwise" if sign > 0 else "counterclockwise"
        conf = "high" if (coverage >= 0.88 and consistency >= 0.85 and abs(delta) >= 120) else "medium"
    out["roll_direction"] = {
        "label": label,
        "abstain": uncertain,
        "confidence": conf,
        "signed_delta_deg": round(delta, 1),
        "start_median_deg": round(start_med, 1),
        "end_median_deg": round(end_med, 1),
        "start_frames_used": len(start_vals),
        "end_frames_used": len(end_vals),
        "valid_pair_frames": len(valid),
        "coverage": round(coverage, 3),
        "roll_trend_consistency_F24_to_end": round(consistency, 3),
        "measurable_F24_34": c_24_34,
        "measurable_F40_56": c_40_56,
        "reasons": reasons,
    }
    out["orientation"] = {
        "state_at_end": orientation_state(end_med),
        "abs_end_deg": round(abs(end_med), 1),
        "fully_inverted_at_end": bool(abs(end_med) >= INVERTED_DEG),
        "crossings": {
            "first_A30": crossing(rec, N, 30 * sign) if sign else None,
            "first_A60": crossing(rec, N, 60 * sign) if sign else None,
            "first_A90": crossing(rec, N, 90 * sign) if sign else None,
            "first_A120": crossing(rec, N, 120 * sign) if sign else None,
            "first_A144": crossing(rec, N, 144 * sign) if sign else None,
            "first_A150": crossing(rec, N, 150 * sign) if sign else None,
            "first_A170": crossing(rec, N, 170 * sign) if sign else None,
            "first_A180": crossing(rec, N, 180 * sign) if sign else None,
        },
        "keyframes": [{"frame": t, "alpha_unwrapped": per_frame[t]["alpha_unwrapped"],
                       "state": orientation_state(per_frame[t]["alpha_unwrapped"]) if per_frame[t]["alpha_unwrapped"] is not None else "unmeasurable"}
                      for t in KEY_FRAMES if t < N],
    }
    # ---------- counterexamples: why naive readings fail ----------
    alt = []
    flips = []
    for p in valid:
        if p["L"] is None: continue
        L, R = p["L"], p["R"]
        if L[0] > R[0]: L, R = R, L   # naive: re-label by screen x each frame
        ax = math.degrees(math.atan2(R[1] - L[1], R[0] - L[0]))
        alt.append({"frame": p["frame"], "alpha_screen_x_sorted": round(ax, 2)})
        true_raw = p["alpha_raw"]
        if abs(ax) > 10 and abs(true_raw) > 10 and (ax > 0) != (true_raw > 0):
            flips.append(p["frame"])
    out["counterexamples"] = {
        "naive_screen_x_relabel": {
            "definition": "same tracked lamps re-labelled screen-left/screen-right by x each frame (forgets physical lamp identity after 90 deg)",
            "frames_where_sign_differs_from_true": flips,
            "n_frames_sign_differs": len(flips),
            "sample": [a for a in alt if a["frame"] in KEY_FRAMES],
        },
        "unsigned_magnitude_only": {"abs_signed_delta_deg": round(abs(delta), 1),
                                    "would_pass_unsigned_threshold_120": bool(abs(delta) >= 120)},
        "end_state_inverted_only": {"abs_end_deg": round(abs(end_med), 1), "inverted": bool(abs(end_med) >= INVERTED_DEG)},
        "wrapped_atan2_sign_discontinuity_frames": [
            {"frame": per_frame[t]["frame"], "raw": per_frame[t]["alpha_raw"], "unwrapped": per_frame[t]["alpha_unwrapped"]}
            for t in range(1, N)
            if per_frame[t]["alpha_raw"] is not None and per_frame[t - 1]["alpha_raw"] is not None
            and (per_frame[t]["alpha_raw"] > 150 and per_frame[t - 1]["alpha_raw"] < -150
                 or per_frame[t]["alpha_raw"] < -150 and per_frame[t - 1]["alpha_raw"] > 150)
        ],
    }
    return out, used

def render_sheet(used, result, out_path: str, cols: int = 4, tile_w: int = 448):
    rec = result["per_frame"]
    H, W = used[0].shape[:2]
    tiles = []
    for t in KEY_FRAMES:
        if t >= len(used): continue
        im = used[t].copy()
        p = rec[t]
        if p["L"] is not None:
            L = (int(round(p["L"][0])), int(round(p["L"][1])))
            R = (int(round(p["R"][0])), int(round(p["R"][1])))
            cv2.line(im, L, R, (0, 255, 0), 3, cv2.LINE_AA)
            cv2.circle(im, L, 9, (255, 255, 0), 2)
            cv2.circle(im, R, 9, (0, 255, 255), 2)
            txt = f"F{t} a={p['alpha_unwrapped']:.1f}"
            cv2.putText(im, txt, (max(4, L[0] - 40), max(30, L[1] - 16)), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2, cv2.LINE_AA)
        else:
            cv2.putText(im, f"F{t} unmeasurable", (20, 40), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
        cv2.putText(im, f"F{t}", (10, 34), cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 255, 255), 2, cv2.LINE_AA)
        im = cv2.resize(im, (tile_w, int(im.shape[0] * tile_w / im.shape[1])))
        tiles.append(im)
    if not tiles: return
    while len(tiles) % cols: tiles.append(np.zeros_like(tiles[0]))
    sheet = np.vstack([np.hstack(tiles[i:i + cols]) for i in range(0, len(tiles), cols)])
    cv2.imwrite(out_path, sheet, [cv2.IMWRITE_JPEG_QUALITY, 88])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--json", default=None, help="write JSON here (default stdout)")
    ap.add_argument("--sheet", default=None, help="write annotated evidence contact sheet here")
    ap.add_argument("--max-frames", type=int, default=96)
    a = ap.parse_args()
    result, used = analyze(a.video, a.max_frames)
    if a.sheet:
        render_sheet(used, result, a.sheet)
        result["annotated_sheet"] = os.path.basename(a.sheet)
    text = json.dumps(result, ensure_ascii=False, indent=1)
    if a.json:
        with open(a.json, "w") as f: f.write(text + "\n")
    else:
        print(text)

if __name__ == "__main__":
    main()
