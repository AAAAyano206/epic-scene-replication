#!/usr/bin/env python3
"""Probe an embedded GLB baseColor texture (grayscale statistics + normal-map presence).

Usage: python3 glb_probe.py huracan.glb Meshestyremichelind1_diff --out probe.json
"""
import argparse
import json
import struct

import cv2
import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('glb')
    ap.add_argument('material')
    ap.add_argument('--out')
    a = ap.parse_args()

    b = open(a.glb, 'rb').read()
    i = 12
    js = None
    binbuf = None
    while i < len(b):
        clen, ctype = struct.unpack('<II', b[i:i + 8])
        data = b[i + 8:i + 8 + clen]
        if ctype == 0x4E4F534A:
            js = json.loads(data)
        elif ctype == 0x004E4942:
            binbuf = data
        i += 8 + clen

    mats = {m['name']: m for m in js.get('materials', [])}
    if a.material not in mats:
        raise SystemExit('material not found: ' + a.material)
    m = mats[a.material]
    out = {'glb': a.glb, 'material': a.material,
           'has_normalTexture': 'normalTexture' in m,
           'roughnessFactor': m.get('pbrMetallicRoughness', {}).get('roughnessFactor'),
           'metallicFactor': m.get('pbrMetallicRoughness', {}).get('metallicFactor')}
    bct = m.get('pbrMetallicRoughness', {}).get('baseColorTexture')
    if bct:
        tex = js['textures'][bct['index']]
        im = js['images'][tex['source']]
        bv = js['bufferViews'][im['bufferView']]
        data = binbuf[bv.get('byteOffset', 0):bv.get('byteOffset', 0) + bv['byteLength']]
        arr = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_UNCHANGED)
        gray = cv2.cvtColor(arr, cv2.COLOR_BGR2GRAY) if arr.ndim == 3 else arr
        g = gray.astype(np.float64)
        out.update({
            'image_name': im.get('name'), 'mime': im.get('mimeType'),
            'shape': list(arr.shape), 'dtype': str(arr.dtype),
            'gray_min': float(g.min()), 'gray_median': float(np.median(g)),
            'gray_max': float(g.max()), 'gray_p90': float(np.percentile(g, 90)),
            'gray_p99': float(np.percentile(g, 99)), 'gray_mean': round(float(g.mean()), 3),
            'unique_levels': int(len(np.unique(g))),
            'note': 'baseColor is the decoded sRGB JPEG luma (0-255). No normal map on this material.'
        })
    print(json.dumps(out, ensure_ascii=False, indent=2))
    if a.out:
        json.dump(out, open(a.out, 'w'), ensure_ascii=False, indent=2)


if __name__ == '__main__':
    main()
