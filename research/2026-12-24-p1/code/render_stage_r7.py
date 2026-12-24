"""P1 R4 -- R2 baseline (same ground/site) + LOCAL material operator only.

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
ap.add_argument('--rework', type=int, default=1)
ap.add_argument('--r6parts', type=int, default=1)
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


# ---------------- R4 local operator: R2 geometry baseline, tyre/rim/glass only ----------------
if a.rework:
    # R3 regression reverted: NO subsurf, NO global smoothing -> R2 body hard edges preserved.
    # (1) tyre: per-object material copy; Generated recentred on the wheel axis (bbox centre),
    #     ring bump masked to the outer band (r > 0.335) so spokes/rim do not receive it.
    tyre = bpy.data.materials.get('Meshestyremichelind1_diff')
    if tyre and tyre.use_nodes:
        src = next((n for n in tyre.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        made = {}
        for o in meshes:
            hit = False
            for slot in o.material_slots:
                if slot.material and slot.material.name == 'Meshestyremichelind1_diff':
                    hit = True
            if not hit:
                continue
            if o.name not in made:
                cm = tyre.copy(); cm.name = 'Tyre_R4_' + o.name
                made[o.name] = cm
                tn = cm.node_tree
                tp = next(n for n in tn.nodes if n.type == 'BSDF_PRINCIPLED')
                # disconnect the linked Image_60 base color (image 0..9/255 -> uniform black)
                for lk in list(tp.inputs['Base Color'].links):
                    tn.links.remove(lk)
                tp.inputs['Base Color'].default_value = (0.026, 0.026, 0.027, 1)
                tp.inputs['Roughness'].default_value = 0.52
                tp.inputs['Metallic'].default_value = 0.0
                tc = tn.nodes.new('ShaderNodeTexCoord')
                sub = tn.nodes.new('ShaderNodeVectorMath'); sub.operation = 'SUBTRACT'
                sub.inputs[1].default_value = (0.5, 0.5, 0.5)
                tn.links.new(tc.outputs['Generated'], sub.inputs[0])
                flt = tn.nodes.new('ShaderNodeVectorMath'); flt.operation = 'MULTIPLY'
                flt.inputs[1].default_value = (1.0, 0.0, 1.0)
                tn.links.new(sub.outputs['Vector'], flt.inputs[0])
                lg = tn.nodes.new('ShaderNodeVectorMath'); lg.operation = 'LENGTH'
                tn.links.new(flt.outputs['Vector'], lg.inputs[0])
                gtm = tn.nodes.new('ShaderNodeMath'); gtm.operation = 'GREATER_THAN'
                gtm.inputs[1].default_value = 0.335
                tn.links.new(lg.outputs['Value'], gtm.inputs[0])
                wv = tn.nodes.new('ShaderNodeTexWave')
                wv.wave_type = 'RINGS'; wv.rings_direction = 'Y'; wv.wave_profile = 'SIN'
                wv.inputs['Scale'].default_value = 15.0
                wv.inputs['Distortion'].default_value = 0.08
                wv.inputs['Detail'].default_value = 2.0
                tn.links.new(sub.outputs['Vector'], wv.inputs['Vector'])
                mm = tn.nodes.new('ShaderNodeMath'); mm.operation = 'MULTIPLY'
                tn.links.new(wv.outputs['Color'], mm.inputs[0])
                tn.links.new(gtm.outputs[0], mm.inputs[1])
                b1 = tn.nodes.new('ShaderNodeBump')
                b1.inputs['Strength'].default_value = 0.5
                b1.inputs['Distance'].default_value = 0.008
                tn.links.new(mm.outputs[0], b1.inputs['Height'])
                ns = tn.nodes.new('ShaderNodeTexNoise')
                ns.inputs['Scale'].default_value = 250.0
                tn.links.new(tc.outputs['Generated'], ns.inputs['Vector'])
                nm = tn.nodes.new('ShaderNodeMath'); nm.operation = 'MULTIPLY'
                tn.links.new(ns.outputs['Fac'], nm.inputs[0]); tn.links.new(gtm.outputs[0], nm.inputs[1])
                b2 = tn.nodes.new('ShaderNodeBump')
                b2.inputs['Strength'].default_value = 0.15
                b2.inputs['Distance'].default_value = 0.002
                tn.links.new(nm.outputs[0], b2.inputs['Height'])
                tn.links.new(b1.outputs['Normal'], b2.inputs['Normal'])
                tn.links.new(b2.outputs['Normal'], tp.inputs['Normal'])
            for slot in o.material_slots:
                if slot.material and slot.material.name == 'Meshestyremichelind1_diff':
                    slot.material = made[o.name]
    # (2) glass split: window objects get clear transmission glass; the shared lamp-cover object
    #     Object_245 keeps the R2 Glass_Parts values (no one-size-fits-all).
    wm = bpy.data.materials.get('Glass_Parts')
    if wm and wm.use_nodes:
        win = wm.copy(); win.name = 'Glass_Window_R4'
        wp = next(n for n in win.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
        wp.inputs['Base Color'].default_value = (0.020, 0.025, 0.028, 1)
        wp.inputs['Metallic'].default_value = 0.0
        wp.inputs['Roughness'].default_value = 0.025
        wp.inputs['Alpha'].default_value = 0.30
        wp.inputs['Transmission Weight'].default_value = 0.0
        wp.inputs['Coat Weight'].default_value = 0.25
        wp.inputs['Coat Roughness'].default_value = 0.02
        for o in meshes:
            if o.name in ('Object_115', 'Object_273', 'Object_277'):
                for slot in o.material_slots:
                    if slot.material and slot.material.name == 'Glass_Parts':
                        slot.material = win
    # (3) rim metal: softer chrome reflection (RIM_FLAT attempt); no body/geometry change
    for mn in ['Chrome', 'Chrome_0']:
        mm2 = bpy.data.materials.get(mn)
        if mm2 and mm2.use_nodes:
            pp = next((n for n in mm2.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
            if pp:
                pp.inputs['Roughness'].default_value = 0.12
                pp.inputs['Base Color'].default_value = (0.82, 0.82, 0.82, 1)
    # (4) local black lift only for very dark non-metal materials (same as R3; NOT global exposure)
    for m in bpy.data.materials:
        if not m.use_nodes: continue
        p2 = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)
        if not p2: continue
        try:
            bc = p2.inputs['Base Color'].default_value
            if not p2.inputs['Base Color'].is_linked and max(bc[0], bc[1], bc[2]) < 0.02 \
               and p2.inputs['Metallic'].default_value == 0:
                if max(bc[0], bc[1], bc[2]) > 0:
                    p2.inputs['Base Color'].default_value = (bc[0]*2.5, bc[1]*2.5, bc[2]*2.5, 1)
                else:
                    p2.inputs['Base Color'].default_value = (0.006, 0.007, 0.008, 1)
        except Exception:
            pass



# ---------------- R6: real-size wheel parts from measured centres/axes ----------------
if a.r6parts:
    import math as _m
    wheels = [('frontL', 1.179, -0.82, 0.340, 0.170), ('frontR', 1.179, 0.82, 0.340, 0.170),
              ('rearL', -1.454, -0.82, 0.357, 0.190), ('rearR', -1.454, 0.82, 0.357, 0.190)]
    steel = bpy.data.materials.new('R6_RotorSteel'); steel.use_nodes = True
    sp = next(n for n in steel.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    sp.inputs['Base Color'].default_value = (0.30, 0.30, 0.31, 1)
    sp.inputs['Metallic'].default_value = 1.0
    sp.inputs['Roughness'].default_value = 0.36
    stn = steel.node_tree
    stc = stn.nodes.new('ShaderNodeTexCoord')
    stm = stn.nodes.new('ShaderNodeMapping'); stm.inputs['Rotation'].default_value = (0, _m.pi/2, 0)
    stn.links.new(stc.outputs['Object'], stm.inputs['Vector'])
    stw = stn.nodes.new('ShaderNodeTexWave'); stw.wave_type = 'RINGS'; stw.rings_direction = 'Y'
    stw.inputs['Scale'].default_value = 80.0; stw.inputs['Distortion'].default_value = 0.3
    stn.links.new(stm.outputs['Vector'], stw.inputs['Vector'])
    stb = stn.nodes.new('ShaderNodeBump'); stb.inputs['Strength'].default_value = 0.12; stb.inputs['Distance'].default_value = 0.001
    stn.links.new(stw.outputs['Color'], stb.inputs['Height']); stn.links.new(stb.outputs['Normal'], sp.inputs['Normal'])
    stnz = stn.nodes.new('ShaderNodeTexNoise'); stnz.inputs['Scale'].default_value = 180.0
    stn.links.new(stc.outputs['Object'], stnz.inputs['Vector'])
    stmr = stn.nodes.new('ShaderNodeMapRange'); stmr.inputs['To Min'].default_value = 0.26; stmr.inputs['To Max'].default_value = 0.48
    stn.links.new(stnz.outputs['Fac'], stmr.inputs['Value']); stn.links.new(stmr.outputs['Result'], sp.inputs['Roughness'])
    capm = bpy.data.materials.new('R6_CenterCap'); capm.use_nodes = True
    cp = next(n for n in capm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    cp.inputs['Base Color'].default_value = (0.045, 0.047, 0.050, 1); cp.inputs['Metallic'].default_value = 0.85; cp.inputs['Roughness'].default_value = 0.28
    boltm = bpy.data.materials.new('R6_Bolt'); boltm.use_nodes = True
    bp = next(n for n in boltm.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    bp.inputs['Base Color'].default_value = (0.35, 0.35, 0.36, 1); bp.inputs['Metallic'].default_value = 1.0; bp.inputs['Roughness'].default_value = 0.3
    for (nm, cx, cy, r_out, r_rotor) in wheels:
        sgn = 1 if cy > 0 else -1
        # rotor: thickness 28 mm, radius from the measured outer tyre diameter (rotor ~ outer/2*0.50)
        bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=r_rotor, depth=0.028,
            location=(cx, cy + sgn*0.055, 0.357), rotation=(_m.pi/2, 0, 0))
        disc = bpy.context.object; disc.name = 'R6_Rotor_' + nm
        # drilled holes (two rings), through the whole 28 mm thickness
        hobjs = []
        for ri, rad in enumerate((r_rotor*0.62, r_rotor*0.83)):
            for k in range(12):
                th = 2*_m.pi*k/12 + (0.26 if ri else 0)
                hx = cx + rad*_m.cos(th); hz = 0.357 + rad*_m.sin(th)
                bpy.ops.mesh.primitive_cylinder_add(vertices=10, radius=0.0055, depth=0.05,
                    location=(hx, cy + sgn*0.055, hz), rotation=(_m.pi/2, 0, 0))
                hobjs.append(bpy.context.object)
        bpy.ops.object.select_all(action='DESELECT')
        for h in hobjs: h.select_set(True)
        bpy.context.view_layer.objects.active = hobjs[0]
        bpy.ops.object.join(); holes = bpy.context.object
        bpy.context.view_layer.objects.active = disc
        mod = disc.modifiers.new('R6_holes', 'BOOLEAN'); mod.operation = 'DIFFERENCE'; mod.object = holes
        bpy.ops.object.modifier_apply(modifier='R6_holes')
        bpy.data.objects.remove(holes, do_unlink=True)
        disc.data.materials.append(steel)
        meshes.append(disc)
        # hub centre cap (original part) at the outer face
        yface = cy + sgn*0.118
        bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=0.043, depth=0.016,
            location=(cx, yface, 0.357), rotation=(_m.pi/2, 0, 0))
        cap = bpy.context.object; cap.name = 'R6_CentreCap_' + nm
        cap.data.materials.append(capm)
        meshes.append(cap)
        bev = cap.modifiers.new('R6_cap_bevel', 'BEVEL'); bev.width = 0.003; bev.segments = 2
        # 5 lug bolts around the hub
        for k in range(5):
            th = 2*_m.pi*k/5
            bx = cx + 0.065*_m.cos(th); bz = 0.357 + 0.065*_m.sin(th)
            bpy.ops.mesh.primitive_cylinder_add(vertices=6, radius=0.0085, depth=0.018,
                location=(bx, yface, bz), rotation=(_m.pi/2, 0, 0))
            bolt = bpy.context.object; bolt.name = 'R6_Bolt_%s_%d' % (nm, k)
            bolt.data.materials.append(boltm)
            meshes.append(bolt)



if a.r6parts:
    import bmesh
    for o in list(meshes):
        if not any(sl.material and (sl.material.name == 'Meshestyremichelind1_diff' or sl.material.name.startswith('Tyre_R4_')) for sl in o.material_slots):
            continue
        vs = [o.matrix_world @ v.co for v in o.data.vertices]
        mn = [min(p[i] for p in vs) for i in range(3)]; mx = [max(p[i] for p in vs) for i in range(3)]
        ccx = (mn[0] + mx[0]) / 2; ccy = (mn[1] + mx[1]) / 2; ccz = (mn[2] + mx[2]) / 2
        rr0 = 0.170 if ccx > 0 else 0.190
        bm = bmesh.new(); bm.from_mesh(o.data)
        dead = []
        for f in bm.faces:
            wc = o.matrix_world @ f.calc_center_median()
            rr = ((wc.x - ccx) ** 2 + (wc.z - ccz) ** 2) ** 0.5
            dy = abs(wc.y - ccy)
            if rr < rr0 * 1.03 and dy < 0.058:
                dead.append(f)
        if dead:
            bmesh.ops.delete(bm, geom=dead, context='FACES')
            bm.to_mesh(o.data); o.data.update()
        bm.free()
        print('R7_REMOVED', o.name, len(dead), flush=True)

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
