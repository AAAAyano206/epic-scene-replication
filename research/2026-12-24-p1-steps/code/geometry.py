"""Render ID, position, irradiance proxy and depth with the frozen P1 cameras."""
import bpy, sys, os, math, argparse
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--out', required=True); ap.add_argument('--w', type=int, default=1024); ap.add_argument('--h', type=int, default=576)
ap.add_argument('--views',default='123456')
ap.add_argument('--samples',type=int,default=8)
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

# Single fixed world for every view. Ground ID = 0. Materials are flat white
# for a diffuse lighting measurement independent of glass or original albedo.
import json
from pathlib import Path
Path(a.out).mkdir(parents=True,exist_ok=True)
def gray(title,code):
    mat=bpy.data.materials.new('proxy'+title)
    mat.pass_index=code
    mat.use_nodes=True
    node=mat.node_tree.nodes.get('Principled BSDF')
    node.inputs['Base Color'].default_value=(.54,.54,.54,1)
    node.inputs['Roughness'].default_value=1.0
    node.inputs['Specular IOR Level'].default_value=0.0
    return mat
parts={'other':1,'paint':2,'glass':3,'tire':4,'metal':5,'caliper':6,'lamp':7}
matset={name:gray(name,i) for name,i in parts.items()}
records={}
for j,o in enumerate(meshes,1):
    o.pass_index=j
    center=sum((o.matrix_world@Vector(b) for b in o.bound_box),Vector((0,0,0)))/8
    records[j]=dict(name=o.name,center=list(center),materials=[])
    for slot in o.material_slots:
        m=slot.material.name if slot.material else 'none'
        n=m.lower()
        typ='other'
        if m=='Huracan_EVO_Paint':typ='paint'
        elif m=='Glass_Parts':typ='glass'
        elif 'tyre' in n:typ='tire'
        elif 'chrome' in n:typ='metal'
        elif 'caliper' in n:typ='caliper'
        elif any(k in n for k in ('glass','light','led')):typ='lamp'
        records[j]['materials'].append([m,typ])
        slot.link='OBJECT'
        slot.material=matset[typ]
bpy.ops.mesh.primitive_plane_add(size=200)
bpy.context.object.data.materials.append(gray('floor',0))
scene=bpy.context.scene
scene.world=bpy.data.worlds.new('fixed-sky')
scene.world.use_nodes=True
scene.world.node_tree.nodes.get('Background').inputs['Color'].default_value=(.6,.68,.78,1)
sun=bpy.data.lights.new('key','SUN')
sun.energy=3.8
sun.angle=math.radians(9)
key=bpy.data.objects.new('key',sun)
scene.collection.objects.link(key)
key.rotation_euler=Vector((-.75,-.62,-1.08)).to_track_quat('-Z','Y').to_euler()
scene.render.engine='CYCLES'
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='CUDA'
prefs.get_devices()
for dev in prefs.devices: dev.use=dev.type=='CUDA'
scene.cycles.device='GPU'
scene.cycles.samples=a.samples
scene.cycles.max_bounces=2
scene.cycles.use_denoising=False
scene.render.resolution_x=a.w
scene.render.resolution_y=a.h
scene.render.resolution_percentage=100
layer=scene.view_layers[0]
for p in ['z','normal','object_index','material_index','position']:
    setattr(layer,'use_pass_'+p,True)
scene.use_nodes=True
tree=scene.node_tree
tree.nodes.clear()
rl=tree.nodes.new('CompositorNodeRLayers')
fo=tree.nodes.new('CompositorNodeOutputFile')
fo.base_path=os.path.abspath(a.out)
fo.format.file_format='OPEN_EXR'
fo.format.color_depth='32'
fo.format.color_mode='RGB'
for j,typ in enumerate(['IndexOB','IndexMA','Position','Normal','Depth','Image']):
    if j: fo.file_slots.new(typ)
    fo.file_slots[j].path=typ+'-'
    tree.links.new(rl.outputs[typ],fo.inputs[j])
if '1' in a.views:
    (Path(a.out)/'mesh.json').write_text(json.dumps(dict(parts=parts,records=records),indent=1))

camd = bpy.data.cameras.new('Cam'); cam = bpy.data.objects.new('Cam', camd); scene.collection.objects.link(cam); scene.camera = cam
camd.lens = 50.0; camd.sensor_width = 36; camd.clip_start = 0.05; camd.clip_end = 600
views = {'front': (0, 7.0, 0.82, 1.045), 'f34': (38, 7.2, 0.86, 1.055), 'side': (90, 8.6, 0.82, 1.035),
         'r34': (142, 7.3, 0.88, 1.05), 'rear': (180, 7.0, 0.80, 1.035), 'oside': (270, 8.6, 0.84, 1.035)}
os.makedirs(a.out, exist_ok=True)
for i, name in enumerate(['front', 'f34', 'side', 'r34', 'rear', 'oside']):
    if str(i+1) not in a.views: continue
    ang, dist, height, tz = views[name]; th = math.radians(ang)
    pos = Vector((dist * math.cos(th), dist * math.sin(th), height)); target = Vector((0, 0, tz))
    cam.location = pos; cam.rotation_euler = (target - pos).to_track_quat('-Z', 'Y').to_euler()
    scene.frame_set(i + 1); scene.render.filepath = os.path.join(a.out, 'dummy')
    bpy.ops.render.render(write_still=False)
    print('DEPTH_DONE', name, i + 1, flush=True)
