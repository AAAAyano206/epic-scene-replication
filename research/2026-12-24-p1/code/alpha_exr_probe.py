"""Probe how Blender reads the RGBA EXR alpha (premultiplied vs straight).

1) report img.alpha_mode of a real Cycles shadow EXR + statistics in the
   0.01<alpha<=0.1 band (premultiplied => RGB <= alpha + noise)
2) write a synthetic float image with uniform RGB=(0.8,0.4,0.2), alpha=0.25
   to EXR, reload it and see whether RGB survives or is divided by alpha.
"""
import sys

import bpy
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:]
path = argv[0]
img = bpy.data.images.load(path, check_existing=False)
w, h = img.size
buf = np.empty(w * h * 4, dtype=np.float32)
img.pixels.foreach_get(buf)
a = buf.reshape(h, w, 4)[:, :, 3]
rgb = buf.reshape(h, w, 4)[:, :, :3]
mx = rgb.max(2)
band = (a > 0.01) & (a <= 0.1)
print('ALPHA_MODE', img.alpha_mode, 'colorspace', img.colorspace_settings.name, 'size', (w, h), flush=True)
print('BAND', int(band.sum()), 'maxrgb>a+0.015', int((band & (mx > a + 0.015)).sum()),
      'mean_maxrgb', float(mx[band].mean()) if band.any() else None,
      'mean_alpha', float(a[band].mean()) if band.any() else None, flush=True)
print('A_MAX', float(a.max()), 'A_MEAN', float(a.mean()), flush=True)

# synthetic: uniform RGB, alpha=0.25
n = 16
arr = np.zeros((n, n, 4), dtype=np.float32)
arr[:, :, 0] = 0.8
arr[:, :, 1] = 0.4
arr[:, :, 2] = 0.2
arr[:, :, 3] = 0.25
im2 = bpy.data.images.new('alpha025', width=n, height=n, alpha=True, float_buffer=True)
im2.colorspace_settings.name = 'Linear Rec.709'
im2.pixels.foreach_set(arr.ravel())
im2.filepath_raw = '/tmp/alpha025_test.exr'
im2.file_format = 'OPEN_EXR'
im2.save()
im3 = bpy.data.images.load('/tmp/alpha025_test.exr', check_existing=False)
buf3 = np.empty(n * n * 4, dtype=np.float32)
im3.pixels.foreach_get(buf3)
b3 = buf3.reshape(n, n, 4)
print('SYNTH_ALPHA_MODE', im3.alpha_mode, 'rgb', b3[0, 0, :3].tolist(), 'alpha', float(b3[0, 0, 3]), flush=True)
print('SYNTH_EXPECT if premultiplied stored: rgb=(0.8,0.4,0.2) alpha=0.25 unchanged; '
      'if Blender divides on read: rgb/alpha', flush=True)
