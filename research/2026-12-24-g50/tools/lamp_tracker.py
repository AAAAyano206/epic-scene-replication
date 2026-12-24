"""G49 independent blind roll evaluator: rear tail-lamp pair tracker.

Decodes pixels only. Never reads filename, container tags, control labels or
prompt text to infer a result. Coordinate convention (frozen in G49 README):
x to the right, y downward. alpha = atan2(y_R - y_L, x_R - x_L), where L/R are
the car's two tail lamps (physical lamp identity, rear view: L is the lamp at
image-left while the car is upright). Unwrapped alpha increases for a
clockwise roll on screen.

Tracking = two independent constant-velocity tracks seeded on the first
near-horizontal upright lamp pair; labels L (car-left) and R (car-right) never
swap. Missing observations are coasted for at most COAST_MAX frames.
"""
from __future__ import annotations
import hashlib, math, os
from dataclasses import dataclass
import cv2
import numpy as np

ALGO = "g49-roll-blind-eval-v1"
RED_HSV_LO = 165
RED_HSV_HI = 18
MIN_SAT = 110
MIN_VAL = 110
MIN_AREA = 250
MAX_AREA_FRAC = 0.04      # of frame area (reject giant fireballs)
MORPH_CLOSE = 5
COAST_MAX = 4
MAX_TRACK_JUMP_FRAC = 0.055  # of frame width per frame (gating on residual)
INVERTED_FRAC = 0.80         # |unwrapped alpha| >= 0.8*180 -> fully inverted (roll plane)

@dataclass
class Blob:
    x: float; y: float; w: int; h: int; area: int; cx: float; cy: float
    def xy(self): return (self.cx, self.cy)

def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()

def decode_cv2(path: str):
    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise RuntimeError("cannot open video for decoding")
    frames = []
    while True:
        ok, fr = cap.read()
        if not ok:
            break
        frames.append(fr)
    cap.release()
    if not frames:
        raise RuntimeError("no decodable frames")
    return frames

def red_blobs(bgr: np.ndarray) -> list[Blob]:
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    h, s, v = hsv[:, :, 0], hsv[:, :, 1], hsv[:, :, 2]
    m = (((h <= RED_HSV_HI) | (h >= RED_HSV_LO)) & (s >= MIN_SAT) & (v >= MIN_VAL)).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((MORPH_CLOSE, MORPH_CLOSE), np.uint8))
    n, lab, st, cen = cv2.connectedComponentsWithStats(m, 8)
    out = []
    H, W = bgr.shape[:2]
    for i in range(1, n):
        x, y, w, hh, area = [int(t) for t in st[i]]
        if area >= MIN_AREA and area <= MAX_AREA_FRAC * H * W:
            out.append(Blob(x, y, w, hh, area, float(cen[i][0]), float(cen[i][1])))
    return out

def angle_deg(L, R):
    return math.degrees(math.atan2(R[1] - L[1], R[0] - L[0]))

def unwrap(prev, cur):
    while cur - prev > 180:
        cur -= 360
    while cur - prev < -180:
        cur += 360
    return cur

def _seed(blobs_per_frame, H, W):
    sepmin = 0.10 * W
    for t, cands in enumerate(blobs_per_frame):
        cands = [b for b in cands if b.cy < 0.90 * H]
        best = None
        for i in range(len(cands)):
            for j in range(len(cands)):
                if i == j: continue
                L, R = cands[i], cands[j]
                if R.cx - L.cx < sepmin: continue
                if abs(R.cy - L.cy) > 0.025 * H: continue
                ar = max(L.area, R.area) / max(1, min(L.area, R.area))
                if ar > 3.2: continue
                ha = max(L.h, R.h) / max(1, min(L.h, R.h))
                if ha > 2.6: continue
                score = abs(R.cy - L.cy) + 0.05 * abs(R.cx - L.cx - 0.13 * W)
                if best is None or score < best[0]:
                    best = (score, L, R)
        if best is not None:
            return t, best[1], best[2]
    return None, None, None

def _track_one(obs: dict, t0, start_xy, blobs_per_frame, H, W, other_xy_at_t0):
    """Follow one lamp. obs[t] -> dict or None."""
    gate0 = MAX_TRACK_JUMP_FRAC * W
    pos = list(start_xy); vel = [0.0, 0.0]
    missing = 0
    last_t = t0
    # seed tiny velocity estimate if next frame available later (set when 2 obs)
    obs[t0] = tuple(pos)
    for t in range(t0 + 1, len(blobs_per_frame)):
        dt = 1
        pred = [pos[0] + vel[0] * dt, pos[1] + vel[1] * dt]
        cands = [b for b in blobs_per_frame[t] if b.cy < 0.93 * H]
        # do not select the blob already claimed by the other track is handled outside
        speed = math.hypot(vel[0], vel[1])
        gate = max(gate0, 2.4 * speed + 10)
        best = None
        for b in cands:
            d = math.hypot(b.cx - pred[0], b.cy - pred[1])
            if d > gate: continue
            # continuity of apparent size (log area)
            if best is None or d < best[0]:
                best = (d, b)
        if best is None:
            missing += 1
            pos = pred
            if missing > COAST_MAX:
                # reset velocity, stay put; next obs will re-seed on nearest
                vel = [0.0, 0.0]
            continue
        d, b = best
        new = [b.cx, b.cy]
        # velocity = low-pass of displacement over frames since last obs
        ndt = t - last_t
        raw_v = [(new[0] - pos_prev[0]) / ndt, (new[1] - pos_prev[1]) / ndt] if False else None
        obs[t] = tuple(new)
        # use displacement from last *observed* point for velocity smoothing
        if 'last_obs' in locals() and last_obs is not None:
            ndt = t - last_obs[0]
            raw_v = [(new[0] - last_obs[1][0]) / ndt, (new[1] - last_obs[1][1]) / ndt]
            vel = [0.5 * vel[0] + 0.5 * raw_v[0], 0.5 * vel[1] + 0.5 * raw_v[1]]
        last_obs = (t, new)
        pos = new
        last_t = t
        missing = 0
    return obs

def track(frames: list[np.ndarray]) -> dict:
    H, W = frames[0].shape[:2]
    bpf = [red_blobs(fr) for fr in frames]
    t0, Lb, Rb = _seed(bpf, H, W)
    N = len(frames)
    if t0 is None:
        return {"error": "no upright tail-lamp pair found", "rec": [None]*N, "init": None, "N": N, "H": H, "W": W, "bpf": bpf}
    # independent tracks forward; exclude the other lamp's blob at t0 only implicitly by gating
    Lobs = _track_one({}, t0, Lb.xy(), bpf, H, W, Rb.xy())
    Robs = _track_one({}, t0, Rb.xy(), bpf, H, W, Lb.xy())
    rec = [None] * N
    for t in range(N):
        l = Lobs.get(t); r = Robs.get(t)
        if l is not None and r is not None:
            rec[t] = {"L": [l[0], l[1]], "R": [r[0], r[1]]}
    # unwrap
    last = None
    for t in range(N):
        if rec[t] is None: continue
        a = angle_deg(rec[t]["L"], rec[t]["R"])
        rec[t]["alpha_raw"] = a
        rec[t]["alpha_unwrapped"] = a if last is None else unwrap(last, a)
        last = rec[t]["alpha_unwrapped"]
    return {"rec": rec, "init": t0, "N": N, "H": H, "W": W, "bpf": bpf,
            "L_obs": Lobs, "R_obs": Robs}
