"""Reproduce R1 measurements quoted in the report (not a substitute for the verdict).

- seam: strongest horizontal discontinuity in the left/right 10.5% bands
  of the 8-bit luma (uint16 // 257), measured between adjacent rows.
  fraction = share of band columns with |delta luma| > 13 on the weaker side.
- dark: share of pixels with 8-bit luma < 8 (crushed black candidate)
- luma: mean / p1 / p50 / p99 (8-bit), computed over the whole frame.
"""
import argparse
import json
import os

import cv2
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('--pack', required=True, help='dir of 01.png..06.png')
ap.add_argument('--labels', required=True)
ap.add_argument('--out', required=True)
a = ap.parse_args()

labels = json.load(open(a.labels))
res = {'note': 'programmatic measurements only; visual verdict is director-r1.md', 'band_frac': 0.105, 'items': {}}
for name, it in labels['items'].items():
    im = cv2.imread(os.path.join(a.pack, name), cv2.IMREAD_UNCHANGED)
    g16 = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
    g = (g16 // 257).astype(np.int16)
    h, w = g.shape
    band = int(w * 0.105)
    d = np.abs(g[1:, :] - g[:-1, :]).astype(np.float32)
    strength = np.minimum(d[:, :band].mean(1), d[:, w - band:].mean(1))
    r = int(np.argmax(strength)) + 1  # lower row index (0-based) of the boundary
    dl = (np.abs(g[r, :band] - g[r - 1, :band]) > 13)
    dr = (np.abs(g[r, w - band:] - g[r - 1, w - band:]) > 13)
    fl, fr = float(dl.mean()), float(dr.mean())
    hist = g.ravel()
    res['items'][name] = {
        'angle': it['angle'],
        'seam_boundary_zero_based': r - 1,
        'seam_boundary_onebased': [r, r + 1],
        'seam_frac_left': round(fl, 4), 'seam_frac_right': round(fr, 4),
        'seam_frac_min': round(min(fl, fr), 4),
        'seam_mean_abs_luma': round(float(np.abs(g[r].astype(np.int32) - g[r - 1].astype(np.int32)).mean()), 2),
        'dark_lt8_frac': round(float((hist < 8).mean()), 4),
        'luma_mean': round(float(hist.mean()), 2),
        'luma_p1': int(np.percentile(hist, 1)), 'luma_p50': int(np.percentile(hist, 50)),
        'luma_p99': int(np.percentile(hist, 99)), 'luma_max': int(hist.max()),
        'clip_hi_frac': round(float((hist >= 250).mean()), 5),
    }
    print(name, it['angle'], res['items'][name])
with open(a.out, 'w', encoding='utf-8') as f:
    json.dump(res, f, ensure_ascii=False, indent=2)
print('wrote', a.out)
