"""Picture cars on the live road grid. Keep out of every solve body and cable."""
from pathlib import Path
import numpy as np
import json, math
ROOT=Path(__file__).resolve().parents[1]
TABLE=ROOT/'evidence/traffic.json'
TC=np.arange(7681)/120
# Axis means the direction of motion: 0 east, 1 north. Drive on the right.
def course(c,t):
    v=c['v']; d=c['direction']; t0=c['t']
    delta=t-t0
    if c['stop']:
        # A braking arc at 4.6 m/s^2, then wait short of the intersection.
        r=v/4.6
        s=np.where(delta<-r,v*(delta+r*.5),-2.3*np.minimum(delta,0)**2)
    else:s=v*delta
    s=c['origin']+d*s
    x=c['road']+(1 if c['axis'] else -1)*d*c['lane']+np.zeros_like(t)
    return np.stack((x,s) if c['axis'] else (s,x),axis=-1)

def generate():
    S=np.load(ROOT/'physics/state.npz')['state']
    # Compass swept half extents plus safety distance. Include the long boot,
    # nose and bumpers, even if the simulated shell uses smaller collision boxes.
    a=S[:,:,3];c=np.abs(np.cos(a));s=np.abs(np.sin(a))
    w=np.array([1.13,1.13,1.69]+[1.11]*10)
    l=np.array([2.73,2.73,1.62]+[2.67]*10)
    half=np.stack([c*w+s*l,s*w+c*l],axis=-1)
    lo=S[:,:,:2]-half;hi=S[:,:,:2]+half
    # Both rig leads are inside the rig's axis-aligned swept bounds.
    lo=np.concatenate([lo,np.min(lo[:,:3],axis=1,keepdims=True)],axis=1)
    hi=np.concatenate([hi,np.max(hi[:,:3],axis=1,keepdims=True)],axis=1)
    from sys import path
    path.insert(0,str(ROOT))
    from camera.path import camera
    from camera.insert import camera as bcam,mode
    events=json.loads((ROOT/'physics/events.json').read_text())
    CO=[]
    for i in range(1536):
        eye,*_=camera(S,i/24,events,False)
        CO.append([eye,bcam(S,i/24)[0] if mode(i)[0] else eye])
    cam=np.asarray(CO);camlow=cam[:,:,2]<2.1
    rng=np.random.default_rng(44012)
    allcars=[]; tracks=[]; boxes=[]
    # Key conflict points along both main and crossing approaches.
    junctions=[(0,0),(0,150),(0,300),(170,300),(340,300),(340,470),(340,640),(510,640),(680,640)]
    candidates=[]
    for x,y in junctions:
        t=TC[np.argmin(np.sum((S[:,2,:2]-[x,y])**2,axis=-1))]
        for axis in [0,1]:
            road=(x,y)[1-axis];origin=(x,y)[axis]
            for d in [-1,1]:
                for off in (-2.15,-3.55,2.66,4.13,-5.,5.7,-.68,1.22):
                    candidates.append(dict(axis=axis,road=road,origin=origin,direction=d,t=round(float(t+off+rng.uniform(-.25,.25)),4),v=round(rng.uniform(9.,15.5),2),lane=float(rng.choice([8.45,9.10,5.7],p=[.45,.39,.16])),stop=False))
                candidates.append(dict(axis=axis,road=road,origin=origin-d*rng.uniform(22.9,34.2),direction=d,t=round(float(t-.8),4),v=round(rng.uniform(10.,16.),2),lane=8.6,stop=True))
    # Stop-line traffic is incidental. Choose crossings and passes preferentially.
    for c in candidates:
        pos=course(c,TC);h=np.array((1.04,2.57) if c['axis'] else (2.57,1.04))
        if sum(z['road']==c['road'] and z['axis']==c['axis'] and z['direction']==c['direction'] for z in allcars)>=4:continue
        # Coarse reject for speed followed by an exact full-clock check.
        def clashes(step):
            p=pos[::step,None]
            return np.any((np.maximum(lo[::step]-p,p-hi[::step])<h+.5).all(axis=-1))
        if clashes(10):continue
        if np.any(camlow & (np.abs(pos[:-1:5,None]-cam[:,:,:2])<h+.53).all(axis=-1)): continue
        if any(np.any((np.abs(pos-q)<h+e+.68).all(axis=-1))for q,e in zip(tracks,boxes)):continue
        if clashes(1):continue
        # Braking background cars should not indefinitely congest unrelated streets.
        d=np.linalg.norm(pos-S[:,2,:2],axis=-1)
        if d.min()>52: continue
        c.update(colour=(30+len(allcars))%8,near_s=round(float(TC[np.argmin(d)]),3),nearest_m=round(float(d.min()),3))
        allcars.append(c); tracks.append(pos);boxes.append(h)
    TABLE.write_text(json.dumps(allcars,indent=1)+'\n')
    print(len(allcars),'picture cars, at stop',sum(c['stop'] for c in allcars))
    print('within 30m',sum(c['nearest_m']<30 for c in allcars))
def install(track,frames,step):
    if not TABLE.is_file():return
    import bpy
    from street.street import parked_car_placements
    from vehicles import fleet
    poses=parked_car_placements()
    from os import getenv
    if getenv('TRAFFIC')=='0':return
    slots={};templates=[]
    for entry in poses:
        x,y,_=entry['location']
        if min(abs(x),abs(y-300) if x<460 else 999,abs(y-640) if x>244 else 999,abs(x-340) if y>220 else 999)>118: continue
        if x>570 or y>755:continue
        if abs(x-340)<16 and 435<y<646:continue
        key=(entry['paint_index']+int(x+y))%6
        if key not in slots:
            car=fleet.make('town',200+key,False)
            car.motion.location.z=car.ride_height
            container=bpy.data.collections.new('Parked %d'%key)
            for obj in list(car.root.children_recursive)+[car.root]:
                container.objects.link(obj)
                for col in list(obj.users_collection):
                    if col!=container:col.objects.unlink(obj)
            slots[key]=container
            templates.append(car)
        inst=bpy.data.objects.new(entry['name'],None)
        inst.instance_type='COLLECTION';inst.instance_collection=slots[key]
        bpy.context.scene.collection.objects.link(inst)
        inst.location=(x,y,0.0);inst.rotation_euler.z=entry['yaw']
    print('PARKING',len(slots),flush=True)
    from vehicles import fleet
    vault=np.load(ROOT/'physics/state.npz')['state'][frames*step,2,:2]
    built=0
    for j,c in enumerate(json.loads(TABLE.read_text())):
        # Reuse the real mesh data. Only wheel and body transforms vary.
        x=course(c,frames*step/120)
        distance=np.min(np.linalg.norm(x-vault,axis=1))
        if distance>175:continue
        built+=1
        yaw=(0. if c['axis'] else -math.pi/2)+(math.pi if c['direction']<0 else 0)
        car=templates[j%len(templates)]
        if distance>32:
            inst=bpy.data.objects.new('Traffic %d'%j,None)
            inst.instance_type='COLLECTION';inst.instance_collection=list(slots.values())[j%len(templates)]
            bpy.context.scene.collection.objects.link(inst)
            inst.rotation_euler.z=yaw
            track(inst,'location',np.c_[x,np.zeros(len(x))],frames)
            continue
        sources=list(car.root.children_recursive)+[car.root]
        clones={node:node.copy() for node in sources}
        for node,new in clones.items():
            new.parent=clones.get(node.parent)
            bpy.context.scene.collection.objects.link(new)
        root=clones[car.root];root.rotation_euler.z=yaw
        track(root,'location',np.c_[x,np.zeros(len(x))],frames)
        run=x[:,c['axis']]*c['direction']
        for wheel in car.wheels:
            track(clones[wheel],'rotation_euler',wheel['travel_sign']*run/car.wheel_radius,frames,0)
    print('PICTURE CARS',built,flush=True)
if __name__=='__main__':generate()
