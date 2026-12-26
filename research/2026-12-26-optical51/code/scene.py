"""Headless Blender 4.5 Cycles. Coordinates in metres: nose +X, left +Y, up +Z."""
import bpy,sys,time,json,numpy as np
from mathutils import Vector,Matrix
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent))
from palette import classify
from tyre import deform,load_curve
start=time.time()
args=sys.argv[sys.argv.index('--')+1:]
dest,mode,ids,spp=args[:4];dst=Path(dest);dst.mkdir(parents=True,exist_ok=True)
spp=int(spp)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene=bpy.context.scene
scene.render.engine='CYCLES';scene.cycles.samples=spp;scene.cycles.use_denoising=True
scene.cycles.max_bounces=10;scene.cycles.transmission_bounces=8;scene.cycles.glossy_bounces=4
scene.cycles.diffuse_bounces=3;scene.cycles.seed=510
prefs=bpy.context.preferences.addons['cycles'].preferences
prefs.compute_device_type='OPTIX';prefs.get_devices()
for device in prefs.devices:device.use=False
cards=[d for d in prefs.devices if d.type=='OPTIX']
if len(cards)!=1:raise RuntimeError('Require exactly one isolated OptiX GPU, found '+str(len(cards)))
cards[0].use=True;scene.cycles.device='GPU'
print('Device',cards[0].name,len(cards),flush=True)
scene.render.resolution_percentage=100
scene.render.image_settings.file_format='PNG'
scene.render.image_settings.color_mode='RGBA'
scene.view_settings.view_transform='Standard'
scene.world=bpy.data.worlds.new('Lab')
world=scene.world;world.use_nodes=True
nodes=world.node_tree.nodes;links=world.node_tree.links;sky=nodes.get('Background')
sky.inputs[0].default_value=(.21,.255,.32,1);sky.inputs[1].default_value=.6
def mount(dat,name):
    ob=bpy.data.objects.new(name,dat)
    scene.collection.objects.link(ob);return ob
cam=mount(bpy.data.cameras.new('unit'),'camera');scene.camera=cam
cam.data.clip_start=.025;cam.data.clip_end=300;cam.data.sensor_width=36
def face(o,z):o.rotation_euler=(Vector(z)-o.location).to_track_quat('-Z','Y').to_euler()
def look(eye,z,lens):
    cam.location=eye;face(cam,z);cam.data.lens=lens
def light(position,target,size,power,tint):
    dat=bpy.data.lights.new('soft','AREA');dat.energy=power;dat.shape='DISK';dat.size=size;dat.color=tint
    ob=mount(dat,'soft');ob.location=position;face(ob,target)
def bsdf(key,color,rough=.4,metal=.0,coat=.0,glass=.0,ior=1.5):
    m=bpy.data.materials.new(key);m.use_nodes=True
    p=m.node_tree.nodes.get('Principled BSDF')
    for k,v in [('Base Color',(*color,1.)),('Roughness',rough),('Metallic',metal),('Coat Weight',coat),('Coat Roughness',.086),('Transmission Weight',glass),('IOR',ior)]:
        p.inputs[k].default_value=v
    return m
def materials():
    z={}
    for k,rgb,r,met in [
        ('metal',(.072,.082,.098),.35,.62),('underbody',(.106,.12,.136),.52,.53),
        ('steering',(.021,.018,.014),.39,.03),('alloy',(.38,.412,.43),.21,.85),
        ('seat',(.13,.112,.091),.53,0),('dashboard',(.037,.032,.03),.53,.04),
        ('black',(.015,.014,.013),.44,0),('interior',(.056,.05,.043),.49,0),
        ('seal',(.008,.008,.01),.57,0),('rotor',(.24,.223,.207),.4,.8),
        ('chrome',(.53,.58,.6),.12,.96),('tire',(.021,.022,.024),.65,0),
        ('grille',(.014,.016,.018),.35,.3),('mirror',(.58,.58,.58),.08,.99)]:
        z[k]=bsdf(k,rgb,r,met)
    z['paint']=bsdf('paint',(.063,.091,.132),.25,.64,.86)
    z['headlight']=bsdf('headlight',(.38,.405,.47),.2,.73,.5)
    z['taillight']=bsdf('taillight',(.325,.007,.004),.215,.38,.8)
    for k in ('windshield','glass'):z[k]=bsdf(k,(.895,.95,.935),.032,0,0.,1.,1.52)
    return z
def obj(name,x,f,m,smooth=True):
    mesh=bpy.data.meshes.new(name)
    mesh.vertices.add(len(x));mesh.vertices.foreach_set('co',np.ascontiguousarray(x,dtype='f').ravel())
    mesh.loops.add(f.size);mesh.loops.foreach_set('vertex_index',np.ascontiguousarray(f,dtype='i').ravel())
    mesh.polygons.add(len(f));mesh.polygons.foreach_set('loop_start',np.arange(0,f.size,3,dtype='i'))
    if smooth:mesh.polygons.foreach_set('use_smooth',np.ones(len(f),bool))
    mesh.update(calc_edges=True);mesh.materials.append(m);return mount(mesh,name)
def wheel_regions(x,f,parts,loaded):
    lookup={s['id']:s for s in parts}
    rows=[]
    for k in [2000424,2000483,2000487,2000491]:
        def pts(pid):
            s=lookup[pid];return np.unique(f[s['start']:s['start']+s['faces']])
        ix=pts(k);outer=x[ix];ctr=(outer.max(0)+outer.min(0))/2
        w=float(np.ptp(outer[:,1]));r=float(np.ptp(outer[:,2])*.5);rr=.217
        force=(4260 if ctr[0]>0 else 3015) if loaded else 0.
        measured=mode in ('rigid','finish','lane','testlight','retake','second','rubber','noload','zoom','zoomzero','final','wet','fit')
        if measured:
            kg={2000424:449.6,2000491:440.5,2000487:286.7,2000483:282.2}[k]
            force=kg*9.80665 if loaded else 0.
        sol=load_curve(r,w,240. if measured else 230.,force,rim=rr)
        rows.append((k,ix,ctr,sol,r,w))
    # Chassis heave & pitch through the two axle heights.
    a,b=rows[:2];level=lambda v:v[2][2]-v[4]+v[3]['sink']
    corr=level(b)+(x[:,0]-b[2][0])/(a[2][0]-b[2][0])*(level(a)-level(b))
    y=x.copy();y[:,2]-=corr
    log=[]
    for k,ix,ctr,sol,r,w in rows:
        p=deform(x[ix][:,[1,2,0]],ctr[[1,2,0]],r,w,.217,sol)[:,[2,0,1]]
        p[:,2]-=ctr[2]-r;y[ix]=p
        log.append(dict(id=k,center=ctr.tolist(),measured_radius=r,measured_width=w,bottom=float(p[:,2].min()),points_on_road=int((abs(p[:,2])<.0001).sum()),**sol))
    return y,log
def build(mats,loaded):
    data=np.load('car/shell.npz');x=data['x'];f=data['f'];x[:,0]+=2.40354
    parts=json.load(open('car/stats.json'))['areas']
    revised=mode in ('safezonearc','safezonelane','safezonecab','lensarc','lenslane','lenscab','balanced','free','macro','macrofree','finish','retake','second','final','wet','fit','cab','chassis','repeat','reproject','relane','recab','retread','basecab','gsarc','gslane','gscab')
    if revised:
        from casing import wheel_regions as solve
    else:solve=wheel_regions
    rest=x
    x,wheels=solve(x,f,parts,loaded)
    if revised:
        # Keep the body's fitted pitch, but use the actual height of each
        # wheel for the two steel rim meshes. The solver returns tyre vertices.
        lookup={p['id']:p for p in parts}
        def indices(k):
            p=lookup[k];return np.unique(f[p['start']:p['start']+p['faces']])
        body=np.ones(len(x),dtype=bool)
        for w in wheels:
            k=w['id']
            for p in (k,k+1):body[indices(p)]=False
            for p in (k+2,k+3):
                ix=indices(p);ix=ix[body[ix]]
                x[ix,2]=rest[ix,2]-w['body_drop_m'];body[ix]=False
        intercept=wheels[0]['body_drop_at_origin_m'];slope=wheels[0]['body_drop_slope_m_per_m']
        x[body,2]=rest[body,2]-intercept-slope*rest[body,0]
    sets={}
    for p in parts:
        k=classify(p['id'],p['name'])
        if k=='ignore' or (not revised and p['id'] in [2000425,2000484,2000488,2000492]):continue
        i=p['start'];sets.setdefault(k,[]).append(f[i:i+p['faces']])
    allob={};remap=np.empty(len(x),dtype='i')
    for k,fs in sets.items():
        faces=np.concatenate(fs);indices=np.unique(faces)
        remap[indices]=np.arange(len(indices));ob=obj(k,x[indices],remap[faces],mats[k])
        if k in ['glass','windshield']:
            mod=ob.modifiers.new('pane','SOLIDIFY');mod.thickness=.005 if k=='windshield' else .004
            mod.offset=0;mod.use_rim=True
        allob[k]=ob
    print('built',len(allob),time.time()-start,flush=True)
    return allob,wheels
def studio():
    scene.render.resolution_x=1200;scene.render.resolution_y=720
    light((3,3,5),(0,0,.7),5,520,(1,.91,.79))
    light((-2,-2.6,4),(0,0,.6),4,580,(.72,.85,1))
    light((-4,1,2),(0,0,.7),3,240,(.8,.89,1.))
    light((2,1,-3),(0,0,0),4,450,(1,.93,.85))
    light((0,-.35,1.18),(-.85,.1,.5),.65,8,(1,.855,.72))
def diagnostic(i,ob):
    for k,o in ob.items():o.hide_render=False
    if i==1:look((5.8,4.2,2.38),(0,0,.72),53)
    if i==2:
        look((.65,3.98,1.78),(-.32,0,.73),57)
        for k,o in ob.items():o.hide_render=k not in ('seat','steering','dashboard','interior','underbody','rotor','alloy','tire')
    if i==3:look((.02,.02,-6.3),(0,0,.3),45)
    if i==4:
        look((-1.59,-.38,1.12),(.74,.13,.811),25)
        ob['glass'].hide_render=True;ob['windshield'].hide_render=True
    if i==5:look((2.63,2.26,.62),(1.45,.8,.37),63)
    if i==6:look((-5.4,-4.4,2.12),(0,0,.67),51)
def shot(i,ob,mats,mode):
    if mode in ('audit','verify'):
        diagnostic(i,ob)
        if mode=='verify':
            if i==1:look((6.3,4.7,2.55),(0,0,.68),48)
            if i==2:
                for k,o in ob.items():o.hide_render=k not in ('seat','steering','dashboard')
                look((-.58,4.1,2.09),(-.36,0,.83),48)
            if i==3:
                cam.location=(0,0,-7.8);cam.rotation_euler=(np.pi,0.,0.);cam.data.lens=51
            if i==4:look((-.58,-.02,1.223),(.65,.078,.93),20)
            if i==5:look((2.39,2.8,.51),(1.45,.8,.332),54)
            if i==6:look((-5.6,-4.5,2.15),(0,0,.66),46)
            scene.view_settings.view_transform='AgX'
            scene.view_settings.exposure=-1.1
    else:
        from optics import street
        street(i,scene,cam,world,ob,mats,mode,dst)
    scene.render.filepath=str((dst/f'{i:02}.png').resolve())
    bpy.ops.render.render(write_still=True)
if mode in ['audit','verify']:studio()
mats=materials();ob,wheels=build(mats,mode not in ('rigid','noload','zoomzero','free','macrofree'))
mats['wheel_log']=wheels
times=[]
for i in map(int,ids.split(',')):
    before=time.time();shot(i,ob,mats,mode);times.append([i,round(time.time()-before,3)])
    (dst/('render-'+ids+'.json')).write_text(json.dumps(dict(wheels=wheels,seconds=times,mode=mode,spp=spp,version=bpy.app.version_string,device=cards[0].name,seed=510),default=float,indent=1)+'\n')
    print('done',times[-1],flush=True)
