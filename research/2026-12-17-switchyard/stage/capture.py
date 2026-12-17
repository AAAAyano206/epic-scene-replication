"""Render a contiguous portion, or exact samples from the same 64 s negative."""
from pathlib import Path
import sys,os,math,json,time
import bpy
import numpy as np
from mathutils import Vector,Quaternion
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
hz=int(os.environ.get('HZ',24))
assert hz in (24,30,40,60,120)
step=120//hz
os.environ.setdefault('TWINSPAN_G63_SOURCE',str(ROOT/'vehicles/assets/g63.glb'))
os.environ.setdefault('TWINSPAN_SEDAN_SOURCE',str(ROOT/'vehicles/assets/sedan.glb'))
from camera.path import camera
from stage import load,crush
import inspect
from vehicles import fleet
from street import street

def configure(scene):
    scene.render.engine='CYCLES';c=scene.cycles
    if os.environ.get('CPU')!='1':
        pref=bpy.context.preferences.addons['cycles'].preferences
        pref.compute_device_type='OPTIX';pref.refresh_devices()
        for d in pref.devices:d.use=d.type=='OPTIX'
        assert any(d.use for d in pref.devices)
        c.device='GPU'
    scene.render.resolution_x=int(os.environ.get('WIDTH',1280))
    scene.render.resolution_y=int(os.environ.get('HEIGHT',560))
    scene.render.resolution_percentage=100
    scene.render.image_settings.file_format='JPEG';scene.render.image_settings.quality=97
    scene.render.use_persistent_data=True
    scene.render.fps=hz;scene.frame_start=0;scene.frame_end=64*hz-1
    c.samples=int(os.environ.get('SPP',12));c.use_adaptive_sampling=False
    c.use_denoising=True;c.denoiser='OPENIMAGEDENOISE';c.denoising_use_gpu=True
    c.max_bounces=5;c.diffuse_bounces=2;c.glossy_bounces=3
    c.transmission_bounces=4;c.transparent_max_bounces=int(os.environ.get('ALPHA_LIMIT',96))
    c.caustics_reflective=False;c.caustics_refractive=False
    c.sample_clamp_indirect=5.;c.sample_clamp_direct=50.
    c.use_animated_seed=True;c.use_light_tree=False
    c.blur_glossy=1.65
    scene.render.use_motion_blur=os.getenv('MB','1')=='1'
    scene.render.motion_blur_shutter=float(os.environ.get('SHUTTER','.50'))
    scene.view_settings.view_transform='AgX'
    scene.view_settings.look='AgX - Medium High Contrast'
    scene.view_settings.exposure=float(os.getenv('EV','.78'))
    world=bpy.data.worlds.new('Harbour daylight');scene.world=world;world.use_nodes=True
    N=world.node_tree.nodes;L=world.node_tree.links.new
    env=N.new('ShaderNodeTexEnvironment');env.image=bpy.data.images.load(str(ROOT/'stage'/'sky.hdr'))
    bg=N.get('Background');L(env.outputs[0],bg.inputs[0]);bg.inputs[1].default_value=float(os.getenv('SKY','1.06'))
    sun=bpy.data.lights.new('Late afternoon','SUN');sun.energy=float(os.getenv('SUN','5.28'))
    sun.color=(1,.848,.675);sun.angle=.053
    light=load.link('Sun',sun);light.rotation_euler=Vector((.48,-.62,-1.24)).to_track_quat('-Z','Y').to_euler()
    scene.use_nodes=True;scene.view_layers[0].use_pass_mist=True
    world.cycles.sampling_method='MANUAL'; world.cycles.sample_map_resolution=256
    world.mist_settings.start=32;world.mist_settings.depth=float(os.getenv('FAR','635'))
    world.mist_settings.falloff='LINEAR'
    tree=scene.node_tree;N=tree.nodes;N.clear();L=tree.links.new
    layers=N.new('CompositorNodeRLayers');out=N.new('CompositorNodeComposite')
    blend=N.new('CompositorNodeMixRGB');blend.blend_type='MIX'
    m=N.new('CompositorNodeMath');m.operation='MULTIPLY';m.inputs[1].default_value=.345
    L(layers.outputs['Mist'],m.inputs[0]);L(m.outputs[0],blend.inputs[0])
    L(layers.outputs['Image'],blend.inputs[1]);blend.inputs[2].default_value=(.61,.692,.77,1)
    L(blend.outputs[0],out.inputs[0])
    if os.getenv('RAW'): scene.use_nodes=False
    scene.render.compositor_device='CPU'

def track(obj,attr,values,frames,ix=None):
    act=obj.animation_data_create().action
    if act is None:
        act=bpy.data.actions.new('Track / '+obj.name);slot=act.slots.new(id_type=obj.id_type,name=obj.name);obj.animation_data.action=act;obj.animation_data.action_slot=slot
    if ix is not None:values=np.asarray(values)[:,None]
    for j,channel in enumerate(np.asarray(values).T):
        f=act.fcurves.new(attr,index=ix if ix is not None else j)
        f.keyframe_points.add(len(frames))
        f.keyframe_points.foreach_set('co',np.column_stack([frames,channel]).astype('f').ravel())
        for k in f.keyframe_points:k.interpolation='LINEAR'
        f.update()

def at(frames,state,objs,cars,cam,impact,proof):
    indices=np.clip(frames*step,0,len(state)-1)
    rows=state[indices];t=frames/hz
    for j,root in enumerate(objs):
        a=rows[:,j]
        root.rotation_mode='YXZ'
        track(root,'location',a[:,:3],frames)
        track(root,'rotation_euler',np.unwrap(a[:,[4,5,3]],axis=0),frames)
        if j!=2:
            car=cars[j]
            for wheel in car.wheels:track(wheel,'rotation_euler',wheel['travel_sign']*a[:,6]/car.wheel_radius,frames,0)
            for steer in car.steering:track(steer,'rotation_euler',a[:,7],frames,steer['vertical'])
    pts=[];rots=[];foc=[];lens=[]
    for tm in t:
        if proof=='second':
            from camera.insert import camera as secondary,mode
            if mode(round(tm*24))[0]:pos,aim,mm,roll=secondary(state,tm)
            else:pos,aim,mm,roll=camera(state,tm,impact,False)
        else:pos,aim,mm,roll=camera(state,tm,impact,proof)
        q=(Vector(aim)-Vector(pos)).to_track_quat('-Z','Y') @ Quaternion((0,0,1),math.radians(roll))
        if rots and q.dot(rots[-1])<0:q.negate()
        pts.append(pos);rots.append(q);foc.append(float(np.linalg.norm(pos-aim)));lens.append(mm)
    cam.rotation_mode='QUATERNION'
    track(cam,'location',pts,frames);track(cam,'rotation_quaternion',rots,frames)
    track(cam.data,'lens',lens,frames,0)
    cam.data.dof.use_dof=True;cam.data.dof.aperture_fstop=4.8
    track(cam.data,'dof.focus_distance',foc,frames,0)

def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s=bpy.context.scene;configure(s)
    dest=Path(os.environ['DEST']).resolve();dest.mkdir(parents=True,exist_ok=True)
    if os.getenv("ZOUT"):
        s.view_layers[0].use_pass_z=True
        node=s.node_tree.nodes;wire=s.node_tree.links.new
        depth=node.new('CompositorNodeOutputFile');depth.base_path=str(dest/'depth')
        depth.format.file_format='PNG';depth.format.color_mode='BW';depth.format.color_depth='16'
        depth.file_slots[0].path='z####'
        z=node.new('CompositorNodeMath');z.operation='DIVIDE';z.inputs[1].default_value=650.
        wire(next(n for n in node if n.type=='R_LAYERS').outputs['Depth'],z.inputs[0])
        wire(z.outputs[0],depth.inputs[0])
    pack=Path(os.environ.get('PACK',ROOT/'physics'))
    data=np.load(pack/'state.npz');state=data['state'];tension=data['tension']
    events=json.loads((pack/'events.json').read_text())
    if isinstance(events,dict):events=events['events']
    impacts=list(events)
    useproof=os.getenv('PROOF') or False
    impacts.extend([(e['t'],10500.) for e in json.loads((ROOT/'impact/events.json').read_text()) if e['count']>=8 or e['name']=='gate' and e['count']>10])
    camera_data=bpy.data.cameras.new('36 mm negative');camera_data.clip_end=1200
    cam=load.link('Camera',camera_data);s.camera=cam
    kwargs={'with_damage':False} if 'with_damage' in inspect.signature(fleet.make).parameters else {}
    cars={j:fleet.make(('gold','blue')[j] if j<2 else 'police',j,**kwargs) for j in range(state.shape[1]) if j!=2}
    from stage import chassis
    lights=chassis.install(cars)
    vault=load.make()
    rigs=load.Leads(cars[0].root,cars[1].root,float(data.get('rope_rest',4.55)))
    objects=[cars[j].root if j!=2 else vault for j in range(state.shape[1])]
    outframes=[int(x) for x in os.environ.get('FRAMES','').split(',') if x] or list(range(int(os.getenv('START',0)),int(os.getenv('END',64*hz)),int(os.getenv('STRIDE',1))))
    frames=np.unique(np.clip(np.add.outer(outframes,[-1,0,1]),0,64*hz))
    bpy.context.view_layer.update()
    body=None
    bodypath=Path(os.getenv('BODY',ROOT/'structure/structure-cache.npz'))
    if bodypath.exists():
        from structure.blender import StructureSystem
        body=StructureSystem(cars,state,data['names'],bodypath)
    dents=[] if body or not events else crush.hits(cars,state,list(map(str,data["names"])),events)
    print("PLASTIC",len(dents),flush=True)
    at(frames,state,objects,cars,cam,impacts,useproof)
    if useproof=='second':
        s.render.motion_blur_shutter=.43
    track(rigs.carrier,"location",state[frames*step,2,:3]*[1,1,0],frames)
    street.build()
    from stage import traffic
    traffic.install(track,frames,step)
    from stage import kerb
    kerb.dress()
    from impact import stage as debris
    debris.build(track,frames,step)
    from stage import powder
    powder.install(s,cam,os.environ.get("POWDER",ROOT/"powder"),frames,hz)
    gs_plate=None
    if os.getenv('DISTRICT'):
        from gaussian.blender_plane import install_background_plane, update_background_plane
        gs_plate=install_background_plane(s,cam,os.environ['DISTRICT'],first_frame=0,frame_count=1536)

    fx=None
    if os.getenv('FX','1')=='1':
        from stage.effects import Wake
        fx=Wake(state,events)
    ngx=os.getenv('NGX')=='1';metadata=[]
    if ngx:
        from dlss import blender_setup
        s.use_nodes=False
        blender_setup.configure(s)
    print('READY',len(outframes),len(bpy.data.objects),flush=True)
    for fr in outframes:
        target=dest/(f'{fr:06d}.exr' if ngx else f'{fr:04d}.jpg')
        if target.exists() and target.stat().st_size>5000 and not os.getenv('OVERWRITE'):continue
        start=time.time();index=fr*step;a=state[index];s.frame_set(fr)
        if gs_plate:update_background_plane(gs_plate,cam,s)
        if ngx:metadata.append(blender_setup.apply_frame(s,fr,int(os.getenv('RESET',outframes[0]))))
        for j,car in cars.items():
            fleet.pose(car,*a[j,6:8],fr/hz,0,0)
        if body:body.apply(index)
        else:crush.set_crush(dents,fr/hz)
        chassis.apply(cars,lights,a,index)
        rigs.update(a,tension[index])
        if fx:fx.update(index)
        bpy.context.view_layer.update()
        print('OBJECT',cam.location[:],cam.rotation_quaternion[:],cam.data.lens,vault.location[:],cam.animation_data.action_slot,flush=True)
        s.render.filepath=str(target.with_suffix('.tmp'+target.suffix))
        bpy.ops.render.render(write_still=True)
        Path(s.render.filepath).replace(target)
        print('SHOT',fr,round(time.time()-start,3),flush=True)
    if ngx:blender_setup.write_metadata(dest/'frames.json',fps=hz,frames=metadata)
    print('COMPLETE',len(outframes),flush=True)
if __name__=='__main__':main()
