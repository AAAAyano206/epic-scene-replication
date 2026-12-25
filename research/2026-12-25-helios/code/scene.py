"""Helios: scene-linear sky, single car, registered six-camera rig and hold-outs."""
import bpy, sys, os, math, argparse
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--out', required=True); ap.add_argument('--w', type=int, default=1024); ap.add_argument('--h', type=int, default=576)
ap.add_argument('--views',default='123456')
ap.add_argument('--samples',type=int,default=8)
ap.add_argument("--yaw",type=float,default=-18)
ap.add_argument("--env",default="assets/sky.hdr")
ap.add_argument("--edition",type=int,default=0)
ap.add_argument("--exposure",type=float,default=.45)
a = ap.parse_args(argv)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(a.root, 'huracan.glb'))
meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
pts = [o.matrix_world @ __import__('mathutils').Vector(b) for o in meshes for b in o.bound_box]
scale = 4.520 / (max(p.y for p in pts) - min(p.y for p in pts))
rig = bpy.data.objects.new('VehicleRig', None); bpy.context.scene.collection.objects.link(rig); rig.rotation_euler[2] = math.radians(-90)
for o in meshes:
    mw = o.matrix_world.copy(); o.parent = rig; o.matrix_parent_inverse = rig.matrix_world.inverted() @ mw
rig.scale = (scale,) * 3; bpy.context.view_layer.update()
p2 = [o.matrix_world @ __import__('mathutils').Vector(b) for o in meshes for b in o.bound_box]
rig.location.x -= (min(p.x for p in p2) + max(p.x for p in p2)) / 2
rig.location.y -= (min(p.y for p in p2) + max(p.y for p in p2)) / 2
rig.location.z -= min(p.z for p in p2); bpy.context.view_layer.update()
from pathlib import Path
import numpy as np,json,time
from math import pi,cos,sin,radians
sc=bpy.context.scene
dest=Path(a.out);dest.mkdir(parents=True,exist_ok=True)
if a.edition==-1:
    info=[]
    for m in meshes:
        co=np.array([list(m.matrix_world@v.co) for v in m.data.vertices])
        slots={s.material.name:i for i,s in enumerate(m.material_slots)}
        for name,i in slots.items():
            ix=list({v for f in m.data.polygons if f.material_index==i for v in f.vertices})
            if ix:info.append([m.name,name,len(ix),co[ix].min(0).round(4).tolist(),co[ix].max(0).round(4).tolist()])
    (dest/'bounds.json').write_text(json.dumps(info))
    raise SystemExit(0)
def principled(m):
    m.use_nodes=True
    return next((n for n in m.node_tree.nodes if n.type=='BSDF_PRINCIPLED'),None)
def setp(m,col,rough,metal=0,coat=0,alpha=1):
    p=principled(m)
    if not p:return
    for k,v in [('Base Color',(*col,1)),('Roughness',rough),('Metallic',metal),('Alpha',alpha),('Coat Weight',coat),('Coat Roughness',.038),('IOR',1.49)]:
        for l in list(p.inputs[k].links):m.node_tree.links.remove(l)
        p.inputs[k].default_value=v
    return p
def material(name,col,r,met=0,coat=0,index=9):
    m=bpy.data.materials.new(name);setp(m,col,r,met,coat);m.pass_index=index
    return m
for m in list(bpy.data.materials):
    n=m.name
    m.pass_index=1
    if n=='Huracan_EVO_Paint':setp(m,(.0031,.0035,.0043),.225,.36,.68);m.pass_index=2
    if n=='Glass_Parts':setp(m,(.022,.03,.04),.067,.24,.18,.32);m.pass_index=3
    if n=='Caliper_Color':setp(m,(.61,.005,.004),.28,.25,.28);m.pass_index=6
    if n=='Chrome_0':setp(m,(.58,.6,.61),.24,.91);m.pass_index=5
    if n=='Gloss_Black':setp(m,(.009,.011,.014),.235,.37);m.pass_index=4
    if 'tyremichelin' in n:setp(m,(.021,.022,.024),.61);m.pass_index=7
    if n.startswith('Meshesleatherdark20011') or n.startswith('Meshesleatherwht'):setp(m,(.038,.033,.032),.45);m.pass_index=10
    if n in ('Meshesalcnt0011_diff','Meshesleatherdark21_diff','Meshesleatherdarkdif1_diff','Meshesrgb80011_diff','Metal'):
        m.pass_index=11
    if n=='MeshesstitchingCust1_diff':setp(m,(.45,.018,.01),.47);m.pass_index=10
    if n=='Red_Glass' or n=='0021_DarkRed_2':
        p=setp(m,(.27,.001,.002),.2,.2,.55)
        if p:
            p.inputs['Emission Color'].default_value=(.9,.0009,.0006,1)
            p.inputs['Emission Strength'].default_value=.32
        m.pass_index=8
for i,o in enumerate(meshes,1):
    o.pass_index=i
    if o.name in ['Object_259001','Object_261','Object_183','Object_185']:
        o.matrix_world.translation.z-=.017
    if o.name in ['Object_183','Object_185','Object_255','Object_257002']:
        for s in o.material_slots:
            if s.material and s.material.name=='Meshestyremichelind1_diff':
                s.link='OBJECT';s.material=material('C-SiC',(.082,.085,.089),.38,.62,index=12)
    if o.name in ['Object_273','Object_277']:
        o.pass_index=60
        for s in o.material_slots:
            if s.material and s.material.name=='Glass_Parts':
                m=s.material.copy();m.name='window';s.link='OBJECT';s.material=m
                t=m.node_tree; t.nodes.clear()
                fres=t.nodes.new('ShaderNodeFresnel');fres.inputs[0].default_value=1.51
                glass=t.nodes.new('ShaderNodeBsdfTransparent');glass.inputs['Color'].default_value=(.73,.78,.76,1)
                glossy=t.nodes.new('ShaderNodeBsdfAnisotropic');glossy.inputs['Roughness'].default_value=.026
                mix=t.nodes.new('ShaderNodeMixShader');out=t.nodes.new('ShaderNodeOutputMaterial')
                for u,v in [(fres.outputs[0],mix.inputs[0]),(glass.outputs[0],mix.inputs[1]),(glossy.outputs[0],mix.inputs[2]),(mix.outputs[0],out.inputs[0])]:t.links.new(u,v)
if a.edition==-2:
    exec(compile(Path(__file__).with_name('measure.py').read_text(),'measure.py','exec'))
if a.edition>0:
    exec(compile(Path(__file__).with_name('parts.py').read_text(),'parts.py','exec'))
if a.edition>=2:
    exec(compile(Path(__file__).with_name('finish.py').read_text(),'finish.py','exec'))
world=sc.world=bpy.data.worlds.new('Airfield')
world.use_nodes=True
tex=bpy.data.images.load(os.path.abspath(a.env))
def sky(nodes,links,vector):
    mapping=nodes.new('ShaderNodeMapping');mapping.inputs['Rotation'].default_value=(0,0,radians(a.yaw))
    links.new(vector,mapping.inputs['Vector'])
    env=nodes.new('ShaderNodeTexEnvironment');env.image=tex
    links.new(mapping.outputs[0],env.inputs[0])
    return env.outputs[0]
t=world.node_tree;coord=t.nodes.new('ShaderNodeTexCoord')
t.links.new(sky(t.nodes,t.links,coord.outputs['Generated']),t.nodes['Background'].inputs['Color'])
world.cycles.sampling_method='MANUAL';world.cycles.sample_map_resolution=512
bpy.ops.mesh.primitive_plane_add(size=420,location=(0,0,0))
floor=bpy.context.object;floor.name='Measured pavement';floor.pass_index=0
m=material('Surveyed ground',(.18,)*3,.86,index=0);floor.data.materials.append(m)
t=m.node_tree;ns=t.nodes;link=t.links.new
p=principled(m);p.inputs['Specular IOR Level'].default_value=.075
v=ns.new('ShaderNodeNewGeometry').outputs['Position']
sub=ns.new('ShaderNodeVectorMath');sub.operation='SUBTRACT';link(v,sub.inputs[0]);sub.inputs[1].default_value=(0,0,1.58)
albedo=sky(ns,t.links,sub.outputs[0])
mul=ns.new('ShaderNodeVectorMath');mul.operation='SCALE';link(albedo,mul.inputs[0]);mul.inputs['Scale'].default_value=.74
link(mul.outputs[0],p.inputs['Base Color'])
noise=ns.new('ShaderNodeTexNoise');link(v,noise.inputs['Vector']);noise.inputs['Scale'].default_value=165
bump=ns.new('ShaderNodeBump');bump.inputs['Distance'].default_value=.0016;bump.inputs['Strength'].default_value=.33
link(noise.outputs['Fac'],bump.inputs['Height']);link(bump.outputs[0],p.inputs['Normal'])
if a.edition>0:
    exec(compile(Path(__file__).with_name('surround.py').read_text(),'surround.py','exec'))
sc.render.engine='CYCLES';prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='CUDA';prefs.get_devices()
for dev in prefs.devices:dev.use=dev.type=='CUDA'
sc.cycles.device='GPU';sc.cycles.samples=a.samples;sc.cycles.use_denoising=True
sc.cycles.max_bounces=5;sc.cycles.transparent_max_bounces=10;sc.cycles.seed=42
sc.render.resolution_x=a.w;sc.render.resolution_y=a.h;sc.render.resolution_percentage=100
sc.render.image_settings.file_format='PNG';sc.render.image_settings.color_depth='8';sc.render.image_settings.color_mode='RGB'
sc.view_settings.view_transform='AgX';sc.view_settings.look='AgX - Medium High Contrast';sc.view_settings.exposure=a.exposure
layer=sc.view_layers[0];layer.pass_alpha_threshold=.6
for k in ['z','material_index','object_index','normal','position']:setattr(layer,'use_pass_'+k,True)
sc.use_nodes=True;t=sc.node_tree;t.nodes.clear();rl=t.nodes.new('CompositorNodeRLayers')
comp=t.nodes.new('CompositorNodeComposite'); t.links.new(rl.outputs['Image'],comp.inputs[0])
fo=t.nodes.new('CompositorNodeOutputFile');fo.base_path=str(dest.resolve())
fo.format.file_format='OPEN_EXR';fo.format.color_depth='32';fo.format.color_mode='RGB'
for j,typ in enumerate(['IndexMA','IndexOB','Depth','Normal','Position']):
    if j:fo.file_slots.new(typ)
    fo.file_slots[j].path=typ+'-';t.links.new(rl.outputs[typ],fo.inputs[j])
camd=bpy.data.cameras.new('Cam');cam=bpy.data.objects.new('Cam',camd);sc.collection.objects.link(cam);sc.camera=cam
camd.lens=50;camd.sensor_width=36;camd.clip_start=.05;camd.clip_end=600
views=[(0,7,.82,1.045),(38,7.2,.86,1.055),(90,8.6,.82,1.035),(142,7.3,.88,1.05),(180,7,.80,1.035),(270,8.6,.84,1.035),(318,7.4,.91,1.06),(221,7.5,.86,1.04)]
for i in map(int,a.views):
    ang,dist,h,tz=views[i-1];rad=radians(ang)
    cam.location=(dist*cos(rad),dist*sin(rad),h);cam.rotation_euler=(Vector((0,0,tz))-cam.location).to_track_quat('-Z','Y').to_euler()
    if a.edition>=2:
        camd.dof.use_dof=True;camd.dof.aperture_fstop=8;camd.dof.aperture_blades=9
        camd.dof.focus_distance=dist-(1.05*abs(cos(rad))+.5)
    sc.frame_set(i);sc.render.filepath=str(dest/f'{i:02}.png')
    start=time.monotonic();bpy.ops.render.render(write_still=True)
    meta=dict(view=i,angle=ang,distance=dist,camera_height=h,target=tz,world_yaw=a.yaw,sky=Path(a.env).name,edition=a.edition,
              width=a.w,height=a.h,samples=a.samples,exposure=a.exposure,cam_to_world=[list(row) for row in cam.matrix_world],triangles=sum(len(o.data.loop_triangles) for o in sc.objects if o.type=='MESH' and not o.hide_render),seconds=round(time.monotonic()-start,2))
    (dest/f'{i:02}.json').write_text(json.dumps(meta,indent=1)+'\n')
    print('COMPLETED',dest,i,meta['seconds'],flush=True)
