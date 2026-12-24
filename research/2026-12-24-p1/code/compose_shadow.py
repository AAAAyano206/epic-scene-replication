"""Combine R2 bg (RGB16) and shadow-catcher (RGBA16) passes.

out = fg_rgb + bg * (1 - alpha)     (display-referred 16-bit, clipped)
"""
import argparse
import os

import cv2
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('--dir', required=True)
ap.add_argument('--views', default='front,f34,side,r34,rear,oside')
ap.add_argument('--out', required=True)
ap.add_argument('--shadow-prefix', default='shadow_')
ap.add_argument('--bg-prefix', default='bg_')
a = ap.parse_args()

os.makedirs(a.out, exist_ok=True)
for v in a.views.split(','):
    bg = cv2.imread(os.path.join(a.dir, a.bg_prefix + v + '.png'), cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535.0
    sh = cv2.imread(os.path.join(a.dir, a.shadow_prefix + v + '.png'), cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535.0
    fg = sh[:, :, :3]
    al = sh[:, :, 3:4]
    out = np.clip(fg + bg * (1.0 - al), 0, 1)
    p = os.path.join(a.out, v + '.png')
    cv2.imwrite(p, (out * 65535.0 + 0.5).astype(np.uint16))
    print('COMPOSED', v, out.mean())
