#!/usr/bin/env python3
"""Frozen G49 signed-roll reviewer measurement protocol (pre-generation).

Image coordinates: x right, y down (1344x624 review crops).  The two rear
tail-lamp centres are tracked continuously as the car's left/right lamps as
seen from the rear at the start of the shot.  For each frame:

    alpha = atan2(y_right - y_left, x_right - x_left)

With y down, a visually clockwise roll increases alpha (unwrapped), and a
counterclockwise roll decreases alpha.  The reviewer supplies lamp centre
coordinates per frame from the decoded video; this tool computes the angle
evidence, consistency, direction decision, and confidence.  Low/insufficient
evidence returns ``uncertain`` (never pass).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
from pathlib import Path

import cv2
import numpy as np

G49 = Path(__file__).resolve().parents[1]
DEFAULT_OUT = G49 / "inspect"
FRAMES_MAIN = [14, 20, 24, 28, 32, 34, 36, 40, 41, 42, 44, 46, 47, 49, 50, 56, 60, 64, 72, 80, 84, 92]


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def unwrap_angles(deg: list[float]) -> list[float]:
    """Unwrap degrees continuously (step <= 180 deg)."""
    out: list[float] = []
    for i, a in enumerate(deg):
        if i == 0:
            out.append(a)
        else:
            prev = out[-1]
            x = a
            while x - prev > 180.0:
                x -= 360.0
            while x - prev < -180.0:
                x += 360.0
            out.append(x)
    return out


def measure(points: dict, fps: float = 24.0) -> dict:
    """points: {frame: {"left": [x,y], "right": [x,y], optional "confidence"}}."""
    rows = []
    for k in sorted(points, key=lambda x: int(x)):
        f = int(k)
        if not (18 <= f <= 64):
            continue
        rec = points[k]
        if rec.get("invalid") or rec.get("confidence") == "low":
            continue
        try:
            lx, ly = map(float, rec["left"])
            rx, ry = map(float, rec["right"])
        except Exception:
            continue
        ang = math.degrees(math.atan2(ry - ly, rx - lx))
        span = math.hypot(rx - lx, ry - ly)
        rows.append({"frame": f, "left": [lx, ly], "right": [rx, ry], "alpha_deg": ang, "lamp_distance_px": span})
    if len(rows) < 2:
        return {
            "direction": "uncertain",
            "confidence": "low",
            "reason": "fewer than two valid rear-lamp pairs",
            "signed_roll_visual": "uncertain",
            "rows": rows,
        }
    raw = [r["alpha_deg"] for r in rows]
    unw = unwrap_angles(raw)
    for r, a in zip(rows, unw):
        r["alpha_unwrapped_deg"] = a
    frames = np.array([r["frame"] for r in rows], dtype=np.float64)
    vals = np.array(unw, dtype=np.float64)
    delta = float(vals[-1] - vals[0])
    span_frames = float(frames[-1] - frames[0])
    diffs = np.diff(vals)
    npos = int((diffs > 0.5).sum())
    nneg = int((diffs < -0.5).sum())
    nact = npos + nneg
    consistency = max(npos, nneg) / max(1, nact)
    # linear slope for secondary evidence
    if span_frames > 0:
        slope = float(np.polyfit(frames, vals, 1)[0])
    else:
        slope = 0.0
    # minimum lamp separation sanity (avoid collapsed/duplicate lamps)
    min_dist = min(r["lamp_distance_px"] for r in rows)
    if span_frames >= 8 and abs(delta) >= 45.0 and nact >= 2 and consistency >= 0.70 and min_dist >= 12.0:
        direction = "clockwise" if delta > 0 else "counterclockwise"
        if len(rows) >= 4 and span_frames >= 10 and abs(delta) >= 60.0 and consistency >= 0.80:
            conf = "high"
        else:
            conf = "medium"
        reason = "unwrapped alpha change and consistency meet frozen threshold"
    else:
        direction = "uncertain"
        conf = "low"
        reason = (
            "insufficient angle/time evidence: "
            f"span_frames={span_frames:.0f}, delta_deg={delta:.1f}, "
            f"consistent_intervals={consistency:.2f}, n_frames={len(rows)}, min_lamp_px={min_dist:.1f}"
        )
    return {
        "direction": direction,
        "signed_roll_visual": direction,
        "alpha_delta_deg": round(delta, 2),
        "span_frames": int(span_frames),
        "linear_slope_deg_per_frame": round(slope, 3),
        "consistency": round(consistency, 3),
        "positive_intervals": npos,
        "negative_intervals": nneg,
        "confidence": conf,
        "reason": reason,
        "rows": rows,
        "frozen_protocol": {
            "tool_sha256": sha256(Path(__file__).resolve()),
            "alpha_definition": "atan2(y_right - y_left, x_right - x_left) in 1344x624 image coords (y down); clockwise positive",
            "minimum_abs_delta_deg": 45.0,
            "minimum_span_frames": 8,
            "minimum_consistency": 0.70,
            "window_frames": [18, 64],
            "low_confidence_policy": "reject / uncertain",
        },
    }


def red_candidates(frame_bgr: np.ndarray, topn: int = 6):
    h, w = frame_bgr.shape[:2]
    b, g, r = cv2.split(frame_bgr)
    R, G, B = r.astype(np.int16), g.astype(np.int16), b.astype(np.int16)
    mask = ((R > 115) & (R - G > 45) & (R - B > 45)).astype(np.uint8) * 255
    mask[: int(h * 0.10)] = 0
    mask[:, : int(w * 0.30)] = 0
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    n, lab, stats, cent = cv2.connectedComponentsWithStats(mask, 8)
    comps = []
    for i in range(1, n):
        a = int(stats[i, cv2.CC_STAT_AREA])
        x, y, ww, hh = map(int, stats[i, :4])
        if a >= 18 and ww <= 240 and hh <= 240:
            comps.append(
                {
                    "area": a,
                    "center": [round(float(cent[i, 0]), 1), round(float(cent[i, 1]), 1)],
                    "bbox": [x, y, ww, hh],
                }
            )
    return sorted(comps, key=lambda c: -c["area"])[:topn]


def make_sheet(video: str | Path, tag: str, out_jpg: str | Path, frames=FRAMES_MAIN, draw_candidates=False):
    cap = cv2.VideoCapture(str(video))
    if not cap.isOpened():
        raise SystemExit(f"cannot open {video}")
    w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    ims = []
    meta = []
    for f in frames:
        cap.set(cv2.CAP_PROP_POS_FRAMES, f)
        ok, im = cap.read()
        if not ok:
            continue
        if (w, h) != (1344, 624):
            im = im[72:696] if h == 768 else cv2.resize(im, (1344, 624))
        im = im.copy()
        if draw_candidates:
            cs = red_candidates(im)
            for idx, c in enumerate(cs):
                x, y, ww, hh = c["bbox"]
                cv2.rectangle(im, (x, y), (x + ww, y + hh), (0, 255, 0), 1)
                cv2.putText(im, f"{idx}:{c['area']}", (max(0, x - 2), max(12, y - 4)),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 255, 255), 2, cv2.LINE_AA)
            meta.append({"frame": f, "candidates": cs})
        cv2.putText(im, f"{tag} F{f}", (8, 28), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2, cv2.LINE_AA)
        ims.append(cv2.resize(im, (672, 312)))
    cap.release()
    while len(ims) % 2:
        ims.append(np.zeros_like(ims[0]))
    rows = [np.hstack(ims[i : i + 2]) for i in range(0, len(ims), 2)]
    Path(out_jpg).parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out_jpg), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 92])
    return {"video": str(video), "sha256": sha256(Path(video)), "tag": tag, "frames": frames, "candidates": meta}


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    p_meas = sub.add_parser("measure")
    p_meas.add_argument("--points", required=True)
    p_meas.add_argument("--out")
    p_sheet = sub.add_parser("sheet")
    p_sheet.add_argument("--video", required=True)
    p_sheet.add_argument("--tag", required=True)
    p_sheet.add_argument("--out", required=True)
    p_sheet.add_argument("--candidates", action="store_true")
    p_sheet.add_argument("--frames", default=",".join(map(str, FRAMES_MAIN)))
    a = ap.parse_args()
    if a.cmd == "measure":
        data = json.loads(Path(a.points).read_text())
        res = measure(data.get("points", data))
        txt = json.dumps(res, indent=2, ensure_ascii=False)
        if a.out:
            Path(a.out).write_text(txt + "\n")
        print(txt)
    elif a.cmd == "sheet":
        frames = [int(x) for x in a.frames.split(",") if x.strip()]
        meta = make_sheet(a.video, a.tag, a.out, frames, a.candidates)
        print(json.dumps(meta, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
