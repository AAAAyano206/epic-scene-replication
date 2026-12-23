#!/usr/bin/env python3
"""Build explicit source-frame physics labels on the H3 latent spatial grid.

Inputs: rebar support RGBA renders (visible id/part/depth/visibility), the G47
g001 instance atlas, and the G44 pulse maps.  No RGB frame or generated pixel is
read.  Output is indexed by *source frame* 0..106; temporal mapping to the 32
latent cells is applied by train_encoder.py from the measured pulse mapping.
"""
from pathlib import Path
import os
import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
RAW_H, RAW_W = 624, 1344
MAP_H, MAP_W = 256, 448
TOP = 24
H, W = 24, 42
OUT_FRAMES = 107

def resize(arr):
    return cv2.resize(arr.astype(np.float32), (W, H), interpolation=cv2.INTER_AREA)

def main():
    # PRIVATE_INPUT_DIR / PRIVATE_PULSE_MAP: local G47 working inputs are not redistributed.
    sup = Path(os.environ.get("G48_SUPPORT_DIR", "data/rebar-support"))
    inst = np.load(ROOT / "research" / "2026-12-23-identity" / "g001" / "instance.npz")
    pulse = np.load(os.environ.get("G48_PULSE_MAP", str(ROOT / "research" / "2026-12-23-forge" / "g44-surface" / "identity.npz")))
    owner_src = inst["owner"]; dz = inst["depth_z"]
    part_cls = np.zeros((OUT_FRAMES, MAP_H, MAP_W), np.uint8)
    part_code_map = {0: 0, 64: 1, 128: 2, 191: 3}
    for i in range(96):
        bgra = cv2.imread(str(sup / f"support-{i:03d}.png"), cv2.IMREAD_UNCHANGED)
        idc, part, z, vis = cv2.split(bgra)
        fg = (vis == 255) & ((idc == 1) | (idc == 2))
        cls = np.full(part.shape, 4, np.uint8)
        for code, k in part_code_map.items():
            cls[fg & (part == code)] = k
        # majority part class per 3x3 block (foreground only)
        one = np.stack([(cls == k) for k in range(4)], 0).astype(np.uint8)
        s = one.reshape(4, RAW_H // 3, 3, RAW_W // 3, 3).sum(axis=(2, 4)).astype(np.uint8)
        win = s.argmax(axis=0).astype(np.uint8)
        winning = s.max(axis=0) > 1  # at least 2 of 9 pixels
        out = np.full((RAW_H // 3, RAW_W // 3), 4, np.uint8)
        out[winning] = win[winning]
        part_cls[i, TOP:TOP + RAW_H // 3] = out
    # pad held frames
    part_cls[96:] = part_cls[95]
    owner_p = np.zeros((OUT_FRAMES, H, W, 3), np.float32)
    part_t = np.full((OUT_FRAMES, H, W), 4, np.int64)
    depth_t = np.zeros((OUT_FRAMES, H, W), np.float32)
    events_t = np.zeros((OUT_FRAMES, H, W, 3), np.float32)
    for t in range(OUT_FRAMES):
        o = owner_src[t]
        probs = [resize((o == k)) for k in range(3)]
        owner_p[t] = np.stack(probs, -1)
        pcls = np.stack([resize((part_cls[t] == k)) for k in range(4)], 0)
        pwin = pcls.argmax(0).astype(np.int64)
        own_arg = (o > 0)
        # resized owner argmax
        oa = np.stack([resize((o == k)) for k in range(1, 3)], 0).argmax(0) + 1
        part_t[t] = np.where(oa > 0, pwin, 4)
        valid = resize(np.where(o > 0, 1.0, 0.0))
        dzm = resize(np.where(o > 0, dz[t].astype(np.float32) / 255.0, 0.0))
        depth_t[t] = np.divide(dzm, valid, out=np.zeros_like(dzm), where=valid > 1e-6)
        events_t[t] = np.stack([resize(pulse[k][t].astype(np.float32) / 255.0) for k in ("contact", "damage", "impulse")], -1)
    out = HERE / "atlas_24x42.npz"
    np.savez_compressed(out, owner_probs=owner_p.astype(np.float16),
                        owner=np.stack([np.stack([resize((owner_src[t] == k)) for k in range(3)], 0).argmax(0) for t in range(OUT_FRAMES)]).astype(np.int8),
                        part=part_t.astype(np.int8), depth=depth_t.astype(np.float16),
                        events=events_t.astype(np.float16))
    print("wrote", out, out.stat().st_size)
    a = np.load(out)
    print({k: (a[k].shape, str(a[k].dtype)) for k in a.files})
    for k in ("owner", "part"):
        print(k, np.bincount(a[k].ravel()).tolist())
    print("event means", a["events"].mean(axis=(0, 1, 2)).tolist())

if __name__ == "__main__":
    main()
