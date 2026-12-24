#!/usr/bin/env python3
"""Convert the Blender Cycles Depth EXRs to 8-bit inverse-depth PNGs for Krea2 control.

Method actually used (2026-12-24): cv2 reads the EXR (float32). z<=0 becomes 600
(camera far), z is clipped to [4, 600] m, inv = 1/z, then 1..99 percentile
normalised to 0..1 and rounded to 8-bit. Near is bright (255), far is dark (0).
"""
import os
os.environ.setdefault('OPENCV_IO_ENABLE_OPENEXR', '1')
import cv2
import numpy as np

SRC = 'out/k1_depth'          # Blender File Output depth_0001..0006.exr (front..oside)
OUT = 'k1-depth'              # depth_01..06.png (same order)
os.makedirs(OUT, exist_ok=True)
for i in range(1, 7):
    im = cv2.imread(os.path.join(SRC, 'depth_%04d.exr' % i), cv2.IMREAD_UNCHANGED)
    z = im[:, :, 0].astype(np.float32) if im.ndim == 3 else im.astype(np.float32)
    zz = np.where(z <= 0, 600.0, z)
    zz = np.clip(zz, 4.0, 600.0)
    inv = 1.0 / zz
    lo, hi = np.percentile(inv, [1, 99])
    v = np.clip((inv - lo) / (hi - lo), 0, 1)
    cv2.imwrite(os.path.join(OUT, 'depth_%02d.png' % i), (v * 255).round().astype(np.uint8))
print('wrote', OUT)
