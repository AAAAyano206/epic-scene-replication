#!/usr/bin/env python3
"""Pixel-level diagnostic measurements for matched-seed G53 takes.

Inputs are decoded 96-frame 1344x624 public-silent videos.  These measurements
are mechanistic diagnostics (where/when an intervention changed pixels), never a
substitute for the frozen director gates.  The noise reference is the same
preregistered baseline rendered earlier in G51 (if supplied).
"""
from __future__ import annotations
import argparse, hashlib, json, math
from pathlib import Path
import cv2
import numpy as np


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def decode(path):
    cap = cv2.VideoCapture(str(path)); out = []
    while len(out) < 96:
        ok, im = cap.read()
        if not ok: break
        out.append(im)
    cap.release()
    return out


def summarize(a, b):
    assert len(a) == len(b) == 96, (len(a), len(b))
    rows = []
    for i, (x, y) in enumerate(zip(a, b)):
        assert x.shape == y.shape and x.shape[1] == 1344 and x.shape[0] in (624, 768), (x.shape, y.shape)
        d = np.abs(x.astype(np.int16) - y.astype(np.int16)).max(axis=2)
        rows.append({'frame': i, 'mean_abs_channel_max': float(d.mean()),
                     'max_abs_channel_max': int(d.max()), 'px_gt12': int((d > 12).sum()),
                     'px_gt24': int((d > 24).sum())})
    def block(lo, hi):
        r = rows[lo:hi + 1]
        return {'frames': [lo, hi], 'mean_abs': float(np.mean([v['mean_abs_channel_max'] for v in r])),
                'peak_mean_abs': max(v['mean_abs_channel_max'] for v in r),
                'px_gt24_sum': sum(v['px_gt24'] for v in r),
                'changed_frames': sum(v['max_abs_channel_max'] > 0 for v in r)}
    return {'per_frame': rows, 'first_changed_frame': next((r['frame'] for r in rows if r['max_abs_channel_max'] > 0), None),
            'identical_frames': sum(r['max_abs_channel_max'] == 0 for r in rows),
            'blocks': {'F0_24': block(0, 24), 'F25_38_prefix': block(25, 38), 'F39_56_early': block(39, 56),
                       'F57_95_late': block(57, 95), 'all': block(0, 95)},
            'peak_mean_frame': max(rows, key=lambda r: r['mean_abs_channel_max'])['frame'],
            'peak_px_gt24_frame': max(rows, key=lambda r: r['px_gt24'])['frame']}


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--pairs', required=True); ap.add_argument('--out', required=True); ap.add_argument('--noise-control', action='append', default=[])
    a = ap.parse_args(); pairs = json.loads(Path(a.pairs).read_text()); result = {'schema': 'g53-pixel-pair-diagnostics-v1', 'pairs': []}
    for p in pairs:
        x, y = decode(p['base']), decode(p['exp']); s = summarize(x, y)
        s.update({'id': p['id'], 'base_sha256': sha(p['base']), 'exp_sha256': sha(p['exp'])}); result['pairs'].append(s)
    result['noise_controls'] = []
    for raw in a.noise_control:
        p = json.loads(raw) if isinstance(raw, str) else raw
        x, y = decode(p['base']), decode(p['exp']); s = summarize(x, y)
        s.update({'id': p['id'], 'base_sha256': sha(p['base']), 'exp_sha256': sha(p['exp'])}); result['noise_controls'].append(s)
    Path(a.out).parent.mkdir(parents=True, exist_ok=True); Path(a.out).write_text(json.dumps(result, indent=1) + '\n')
    print(json.dumps([{k: v for k, v in p.items() if k != 'per_frame'} for p in result['pairs'] + result['noise_controls']], indent=1))


if __name__ == '__main__': main()
