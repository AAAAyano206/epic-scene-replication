"""Compile linear EXR bg + shadow passes, then AgX->PNG16.

Probed on the real Cycles EXR: img.alpha_mode == PREMUL and in the
0.01<alpha<=0.1 band maxRGB>alpha+0.015 count = 0 -> the EXR RGB is PREMULTIPLIED.
So the linear over expression is
    out = fg.rgb + bg.rgb * (1 - a)
NOT fg.rgb*a + ... (that was the straight-alpha PNG formula and would blacken edges).
PNG written by Blender is straight; EXR is premultiplied. Same view transform:
AgX, look AgX - Medium High Contrast, exposure.
"""
import argparse
import os
import sys

import bpy
import numpy as np

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--dir', required=True)
ap.add_argument('--views', default='front,f34,side,r34,rear,oside')
ap.add_argument('--out', required=True)
ap.add_argument('--exposure', type=float, default=0.0)
ap.add_argument('--bg-prefix', default='bg_')
ap.add_argument('--shadow-prefix', default='shadow_')
a = ap.parse_args(argv)

scene = bpy.context.scene
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = a.exposure
scene.view_settings.gamma = 1.0
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_mode = 'RGB'
scene.render.image_settings.color_depth = '16'
os.makedirs(a.out, exist_ok=True)


def load_pixels(path):
    im = bpy.data.images.load(path, check_existing=False)
    im.colorspace_settings.name = 'Linear Rec.709'
    w, h = im.size
    buf = np.empty(w * h * 4, dtype=np.float32)
    im.pixels.foreach_get(buf)
    arr = buf.reshape(h, w, 4).copy()
    bpy.data.images.remove(im)
    return arr


for v in a.views.split(','):
    bg = load_pixels(os.path.join(a.dir, a.bg_prefix + v + '.exr'))
    sh = load_pixels(os.path.join(a.dir, a.shadow_prefix + v + '.exr'))
    assert bg.shape[:2] == sh.shape[:2], (bg.shape, sh.shape)
    al = sh[:, :, 3:4]
    # EXR alpha is PREMULTIPLIED (img.alpha_mode == PREMUL): do NOT multiply fg by alpha again
    comp = sh[:, :, :3] + bg[:, :, :3] * (1.0 - al)
    h, w = comp.shape[:2]
    img = bpy.data.images.new('comp_' + v, width=w, height=h, alpha=False, float_buffer=True)
    img.colorspace_settings.name = 'Linear Rec.709'
    rgba = np.ones((h, w, 4), dtype=np.float32)
    rgba[:, :, :3] = comp
    img.pixels.foreach_set(rgba.ravel())
    img.update()
    out = os.path.join(a.out, v + '.png')
    img.save_render(out, scene=scene)
    print('COMPOSED', v, out, float(comp.mean()), flush=True)
    bpy.data.images.remove(img)
print('DONE')
