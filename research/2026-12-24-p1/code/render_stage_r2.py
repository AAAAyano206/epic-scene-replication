"""P1 R2 -- ground root-cause attempt: no opaque 500 m plane.

World HDRI only through the camera (background pass) + Cycles shadow-catcher
pass (car RGB + car/shadow alpha) combined offline with
    out = fg_rgb + bg * (1 - alpha)
The visible ground and background are then the real HDRI street/lot all the
way to its own horizon -- there is no opaque plane cutting it.

Run:
  blender -b -P render_stage_r2.py -- --root <assets> --out out/r2 \
      --hdri abandoned_parking_8k.hdr --passes bg,shadow --views front,f34,side,r34,rear,oside \
      --yaw 0 --exposure 0.0 --samples 128 --gpu 0
"""
import argparse
import math
import os
import sys
import time

import bpy
import mathutils
from mathutils import Vector

argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser()
ap.add_argument('--root', required=True)
ap.add_argument('--out', default='out/r2')
ap.add_argument('--hdri', default='abandoned_parking_8k.hdr')
ap.add_argument('--width', type=int, default=1920)
ap.add_argument('--height', type=int, default=1080)
ap.add_argument('--samples', type=int, default=128)
ap.add_argument('--gpu', type=int, default=0)
ap.add_argument('--views', default='front,f34,side,r34,rear,oside')
ap.add_argument('--yaw', type=float, default=0.0)
ap.add_argument('--exposure', type=float, default=0.0)
ap.add_argument('--lens', type=float, default=50.0)
ap.add_argument('--passes', default='bg,shadow')
ap.add_argument('--world-strength', type=float, default=1.0)
ap.add_argument('--camera-strength', type=float, default=1.0)
ap.add_argument('--format', default='png', choices=['png','exr'])
a = ap.parse_args(argv)

t0 = time.time()
root = a.root
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(root, 'huracan.glb'))

meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
pts = [o.matrix_world @ mathutils.Vector(b) for o in meshes for b in o.bound_box]
minz = min(p.z for p in pts)
maxy = max(p.y for p in pts)
miny = min(p.y for p in pts)
length = maxy - miny
scale = 4.520 / length

rig = bpy.data.objects.new('VehicleRig', None)
bpy.context.scene.collection.objects.link(rig)
rig.rotation_euler[2] = math.radians(-90)
for o in meshes:
    mw = o.matrix_world.copy()
    o.parent = rig
    o.matrix_parent_inverse = rig.matrix_world.inverted() @ mw
rig.scale = (scale,) * 3
bpy.context.view_layer.update()
pts2 = [o.matrix_world @ mathutils.Vector(b) for o in meshes for b in o.bound_box]
minw = [min(p[i] for p in pts2) for i in range(3)]
maxw = [max(p[i] for p in pts2) for i in range(3)]
rig.location.x -= (minw[0] + maxw[0]) / 2
rig.location.y -= (minw[1] + maxw[1]) / 2
rig.location.z -= minw[2]
bpy.context.view_layer.update()

# --- materials: identical to R1 (frozen car appearance) ---
for m in bpy.data.materials:
    if not m.use_nodes:
        continue
    p = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
    if not p:
        continue
    if m.name == 'Huracan_EVO_Paint':
        p.inputs['Base Color'].default_value = (0.0015, 0.0018, 0.0024, 1)
        p.inputs['Metallic'].default_value = 0.38
        p.inputs['Roughness'].default_value = 0.18
        for k, v in [('Coat Weight', 1.0), ('Coat Roughness', 0.028), ('Coat IOR', 1.50)]:
            if k in p.inputs:
                p.inputs[k].default_value = v
    if m.name == 'Glass_Parts':
        p.inputs['Base Color'].default_value = (0.018, 0.024, 0.028, 1)
        p.inputs['Metallic'].default_value = 0.0
        p.inputs['Roughness'].default_value = 0.04
        p.inputs['Alpha'].default_value = 0.24
        for k, v in [('Transmission Weight', 0.0), ('IOR', 1.45), ('Coat Weight', 0.65), ('Coat Roughness', 0.025)]:
            if k in p.inputs:
                p.inputs[k].default_value = v

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.samples = a.samples
scene.cycles.use_adaptive_sampling = True
scene.cycles.adaptive_threshold = 0.025
scene.cycles.use_denoising = True
scene.cycles.max_bounces = 8
scene.cycles.diffuse_bounces = 4
scene.cycles.glossy_bounces = 5
scene.cycles.transmission_bounces = 6
scene.cycles.transparent_max_bounces = 8
prefs = bpy.context.preferences.addons['cycles'].preferences
try:
    prefs.compute_device_type = 'CUDA'
    prefs.get_devices()
except Exception as e:
    print('GPU_ERR', e)
for i, d in enumerate(prefs.devices):
    d.use = (i == a.gpu)
print('DEVICES_ACTIVE', [(i, d.name, d.use) for i, d in enumerate(prefs.devices)], flush=True)
scene.cycles.device = 'GPU'
scene.render.resolution_x = a.width
scene.render.resolution_y = a.height
scene.render.resolution_percentage = 100
scene.render.image_settings.file_format = 'PNG'
scene.render.image_settings.color_depth = '16'
scene.render.threads_mode = 'AUTO'
scene.render.use_persistent_data = True
scene.view_settings.view_transform = 'AgX'
scene.view_settings.look = 'AgX - Medium High Contrast'
scene.view_settings.exposure = a.exposure
scene.view_settings.gamma = 1.0

# --- world ---
w = bpy.data.worlds.new('LotWorld')
scene.world = w
w.use_nodes = True
nt = w.node_tree
nt.nodes.clear()
out = nt.nodes.new('ShaderNodeOutputWorld')
bg = nt.nodes.new('ShaderNodeBackground')
env = nt.nodes.new('ShaderNodeTexEnvironment')
mp = nt.nodes.new('ShaderNodeMapping')
tc = nt.nodes.new('ShaderNodeTexCoord')
env.image = bpy.data.images.load(os.path.join(root, a.hdri))
env.interpolation = 'Linear'
try:
    w.cycles.sampling_method = 'MANUAL'
    w.cycles.sample_map_resolution = 256
    w.cycles.use_fast_gi = True
except Exception as ex:
    print('WORLDOPT', ex)
mp.inputs['Rotation'].default_value = (0, 0, math.radians(a.yaw))
nt.links.new(tc.outputs['Generated'], mp.inputs['Vector'])
nt.links.new(mp.outputs['Vector'], env.inputs['Vector'])
nt.links.new(env.outputs['Color'], bg.inputs['Color'])
bg.inputs['Strength'].default_value = a.world_strength
lp = nt.nodes.new('ShaderNodeLightPath')
bgcam = nt.nodes.new('ShaderNodeBackground')
bgcam.inputs['Strength'].default_value = a.camera_strength
nt.links.new(env.outputs['Color'], bgcam.inputs['Color'])
wmix = nt.nodes.new('ShaderNodeMixShader')
nt.links.new(lp.outputs['Is Camera Ray'], wmix.inputs[0])
nt.links.new(bg.outputs[0], wmix.inputs[1])
nt.links.new(bgcam.outputs[0], wmix.inputs[2])
nt.links.new(wmix.outputs[0], out.inputs['Surface'])

# --- shadow catcher ground: never visible to camera, catches only the shadow ---
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0.0))
ground = bpy.context.object
ground.name = 'ShadowCatcher'
ground.is_shadow_catcher = True

# --- camera (same rig as R1) ---
camd = bpy.data.cameras.new('CinemaCam')
cam = bpy.data.objects.new('CinemaCam', camd)
scene.collection.objects.link(cam)
scene.camera = cam
camd.lens = a.lens
camd.sensor_width = 36
camd.clip_start = 0.05
camd.clip_end = 600
camd.dof.use_dof = False
views = {
    'front': (0, 7.0, 0.82, 1.045),
    'f34': (38, 7.2, 0.86, 1.055),
    'side': (90, 8.6, 0.82, 1.035),
    'r34': (142, 7.3, 0.88, 1.05),
    'rear': (180, 7.0, 0.80, 1.035),
    'oside': (270, 8.6, 0.84, 1.035),
}
os.makedirs(a.out, exist_ok=True)
passes = a.passes.split(',')
for mode in passes:
    if mode == 'bg':
        for o in meshes:
            o.hide_render = True
        ground.hide_render = True
        scene.render.film_transparent = False
        scene.render.image_settings.color_mode = 'RGB'
    elif mode == 'shadow':
        for o in meshes:
            o.hide_render = False
        ground.hide_render = False
        scene.render.film_transparent = True
        scene.render.image_settings.color_mode = 'RGBA'
    else:
        raise SystemExit('unknown pass ' + mode)
    if a.format == 'exr':
        scene.render.image_settings.file_format = 'OPEN_EXR'
        scene.render.image_settings.color_depth = '16'
    for name in a.views.split(','):
        ang, dist, height, tz = views[name]
        th = math.radians(ang)
        pos = Vector((dist * math.cos(th), dist * math.sin(th), height))
        target = Vector((0, 0, tz))
        cam.location = pos
        cam.rotation_euler = (target - pos).to_track_quat('-Z', 'Y').to_euler()
        scene.render.filepath = os.path.join(a.out, mode + '_' + name + ('.exr' if a.format == 'exr' else '.png'))
        t = time.time()
        bpy.ops.render.render(write_still=True)
        print('VIEW_DONE', mode, name, round(time.time() - t, 2), flush=True)
print('TOTAL_SECONDS', round(time.time() - t0, 2), flush=True)
