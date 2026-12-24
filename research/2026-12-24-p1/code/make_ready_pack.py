"""Build the blind six-view PNG pack and its after-review labels.

Lossless: pixels are read with cv2 and written as 16-bit PNG with no text/eXIf
chunks, then compared to the source arrays with np.array_equal.
"""
import argparse
import hashlib
import json
import os

import cv2
import numpy as np

ap = argparse.ArgumentParser()
ap.add_argument('--src', required=True, help='dir of the six native angle PNGs (name = angle)')
ap.add_argument('--out', required=True, help='output dir for 01.png..06.png')
ap.add_argument('--order', default='front,f34,side,r34,rear,oside')
ap.add_argument('--labels', required=True, help='output labels json (publish only after verdict)')
ap.add_argument('--stage', default='R1')
a = ap.parse_args()

os.makedirs(a.out, exist_ok=True)
angles = a.order.split(',')
items = {}
for i, angle in enumerate(angles, 1):
    src = os.path.join(a.src, angle + '.png')
    im = cv2.imread(src, cv2.IMREAD_UNCHANGED)
    assert im is not None and im.dtype == np.uint16 and im.shape[2] == 3, (src, None if im is None else (im.dtype, im.shape))
    p = os.path.join(a.out, '%02d.png' % i)
    cv2.imwrite(p, im)  # cv2 writes IHDR + IDAT only; no eXIf/tEXt
    back = cv2.imread(p, cv2.IMREAD_UNCHANGED)
    assert np.array_equal(back, im), 'pixel mismatch after metadata strip: ' + p
    h = hashlib.sha256(open(p, 'rb').read()).hexdigest()
    items['%02d.png' % i] = {'angle': angle, 'sha256': h, 'bytes': os.path.getsize(p),
                             'width': int(im.shape[1]), 'height': int(im.shape[0]),
                             'format': 'PNG 16-bit RGB'}
    print(p, angle, h[:16], os.path.getsize(p))

with open(a.labels, 'w', encoding='utf-8') as f:
    json.dump({'stage': a.stage, 'note': 'Angle labels revealed only after the director verdict was written.',
               'items': items}, f, ensure_ascii=False, indent=2)
print('LABELS', a.labels)
