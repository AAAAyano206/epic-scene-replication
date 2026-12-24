"""K1: true camera-Z depth for the six R7 cameras (not colour)."""
import bpy, sys, os, math, argparse
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
ap = argparse.ArgumentParser(); ap.add_argument('--root', required=True); ap.add_argument('--out', required=True); ap.add_argument('--w', type=int, default=1024); ap.add_argument('--h', type=int, default=576)
a = ap.parse_args(argv)
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=os.path.join(a.root, 'huracan.glb'))
meshes = [o for o in bpy.context.scene.objects if o.type == 'MESH']
pts = [o.matrix_world @ v for o in meshes for v in [v for v in []]] if False else [o.matrix_world @ __import__('mathutils').Vector(b) for o in meshes for b in o.bound_box]
scale = 4.520 / (max(p.y for p in pts) - min(p.y for p in pts))
rig = bpy.data.objects.new('VehicleRig', None); bpy.context.scene.collection.objects.link(rig); rig.rotation_euler[2] = math.radians(-90)
for o in meshes:
    mw = o.matrix_world.copy(); o.parent = rig; o.matrix_parent_inverse = rig.matrix_world.inverted() @ mw
rig.scale = (scale,) * 3; bpy.context.view_layer.update()
p2 = [o.matrix_world @ __import__('mathutils').Vector(b) for o in meshes for b in o.bound_box]
rig.location.x -= (min(p.x for p in p2) + max(p.x for p in p2)) / 2
rig.location.y -= (min(p.y for p in p2) + max(p.y for p in p2)) / 2
rig.location.z -= min(p.z for p in p2); bpy.context.view_layer.update()
bpy.ops.mesh.primitive_plane_add(size=200, location=(0, 0, 0.0))

# K3: static asymmetric 3D scene reference objects (same world coords, same six cameras)
def cbox(name, cx, cy, cz, sx, sy, sz):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(cx, cy, cz))
    o = bpy.context.object; o.name = name; o.scale = (sx, sy, sz)
    return o
# colonnade on -Y side: 3 columns + long roof beam
for i, x in enumerate((-5.0, 0.0, 5.0)):
    cbox('K3_Column_%d' % i, x, -12.0, 2.25, 0.8, 0.8, 4.5)
cbox('K3_ColonnadeRoof', 0.0, -12.0, 4.8, 16.0, 1.4, 0.6)
cbox('K3_ColonnadeBase', 0.0, -12.0, 0.1, 16.0, 2.6, 0.2)
# bleachers on +X side: low section A (y -7..-1) and high section B (y 1..7)
cbox('K3_BleacherA_1', 12.2, -4.0, 0.8, 3.4, 6.0, 1.6)
cbox('K3_BleacherA_2', 13.3, -4.0, 2.2, 1.8, 6.0, 1.2)
cbox('K3_BleacherB_1', 12.2, 4.0, 1.2, 3.4, 6.0, 2.4)
cbox('K3_BleacherB_2', 13.4, 4.0, 3.0, 2.0, 6.0, 1.2)
cbox('K3_BleacherB_3', 14.3, 4.0, 4.0, 1.0, 6.0, 0.8)
# entrance between the two bleacher sections (y -1..1)
cbox('K3_EntrancePostL', 10.4, -1.05, 1.5, 0.5, 0.3, 3.0)
cbox('K3_EntrancePostR', 10.4, 1.05, 1.5, 0.5, 0.3, 3.0)
cbox('K3_EntranceLintel', 10.4, 0.0, 3.05, 0.5, 2.5, 0.4)
scene = bpy.context.scene
scene.render.engine = 'CYCLES'; scene.cycles.samples = 1; scene.cycles.use_denoising = False
scene.render.resolution_x = a.w; scene.render.resolution_y = a.h; scene.render.resolution_percentage = 100
scene.view_layers[0].use_pass_z = True
scene.use_nodes = True
nt = scene.node_tree; nt.nodes.clear()
rl = nt.nodes.new('CompositorNodeRLayers'); fo = nt.nodes.new('CompositorNodeOutputFile')
fo.base_path = a.out; fo.format.file_format = 'OPEN_EXR'; fo.format.color_depth = '32'; fo.format.color_mode = 'RGB'
fo.file_slots[0].path = 'depth_'
nt.links.new(rl.outputs['Depth'], fo.inputs[0])
camd = bpy.data.cameras.new('Cam'); cam = bpy.data.objects.new('Cam', camd); scene.collection.objects.link(cam); scene.camera = cam
camd.lens = 50.0; camd.sensor_width = 36; camd.clip_start = 0.05; camd.clip_end = 600
views = {'front': (0, 7.0, 0.82, 1.045), 'f34': (38, 7.2, 0.86, 1.055), 'side': (90, 8.6, 0.82, 1.035),
         'r34': (142, 7.3, 0.88, 1.05), 'rear': (180, 7.0, 0.80, 1.035), 'oside': (270, 8.6, 0.84, 1.035)}
os.makedirs(a.out, exist_ok=True)
for i, name in enumerate(['front', 'f34', 'side', 'r34', 'rear', 'oside']):
    ang, dist, height, tz = views[name]; th = math.radians(ang)
    pos = Vector((dist * math.cos(th), dist * math.sin(th), height)); target = Vector((0, 0, tz))
    cam.location = pos; cam.rotation_euler = (target - pos).to_track_quat('-Z', 'Y').to_euler()
    scene.frame_set(i + 1); scene.render.filepath = os.path.join(a.out, 'dummy')
    bpy.ops.render.render(write_still=False)
    print('DEPTH_DONE', name, i + 1, flush=True)
