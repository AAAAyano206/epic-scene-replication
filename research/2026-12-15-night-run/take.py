"""Sample the dynamic scene at per-exposure times with no cross-cut blends."""
import os,sys,json,math,struct
import numpy as np
from math import sin,cos,pi
from pathlib import Path
import motion,route,camera
O=Path(__file__).resolve().parent/'outputs'
desc=json.loads((O/'groups.json').read_text());parts=desc['parts'];lights=np.array(desc['lights'])
tags=['red','black','silver']
events=[e for e in motion.events if e['type']=='vehicle-impact']
def R(x=0,y=0,z=0):
    a,b,c,d,e,f=cos(z),sin(z),cos(y),sin(y),cos(x),sin(x)
    return np.array([[a*c, a*d*f-b*e,a*d*e+b*f],[b*c,b*d*f+a*e,b*d*e-a*f],[-d,c*f,c*e]])
# The analytic chassis boxes extend beyond the curved metal skins.
# Apply the clearance measured on the triangle meshes along the impact normal.
def correction(t,tag):
    if tag=='red':return np.zeros(3)
    i=int(tag=='silver');e=events[i]
    u=t-e['t0']
    if u<-.75 or u>.88:return np.zeros(3)
    def smooth(x):
        x=max(0,min(1,x));return x*x*(3-2*x)
    delta=(.1837+.0026*max(0,1-(u/.11)**2)**2 if i==0 else .1757)
    # Centre travels into the compressible bumper after first touch.
    close=(.381 if i==0 else .135)*smooth(u/(.109 if i==0 else .091))
    return R(z=route.frame(e['s'])[2])[:,i]*(delta*smooth((u+.75)/.75)+close)*(1-smooth((u-.109)/.77))
def deflection(t,tag):
    # Impact residuals in the plane of the road. A finite rise followed by
    # damped recoil. These displacements vanish before the next incident.
    def pulse(s,duration,peak):
        if s<=0 or s>duration:return 0.
        u=s/peak
        return u*u*math.exp(2*(1-u))*min(1.,((duration-s)/.35)**2)
    q=t-events[0]['t0']-.012
    u=t-events[1]['t0']-.012
    first=pulse(q,1.38,.275);second=pulse(u,1.48,.345)
    rock=pulse(u,1.10,.17)-.47*pulse(u-.22,1.07,.18)
    nod=pulse(q,1.04,.153)-.47*pulse(q-.19,1.02,.192)
    # Forward, left, yaw, heave, roll, pitch (angles in degrees).
    if tag=='red':return (.285*first,.082*first,-8.75*first,.012*nod,-1.72*nod,-1.25*nod)
    if tag=='black':return (-.205*first,.082*first+.411*second,3.6*first+7.8*second,-.014*nod+.013*rock,1.3*nod+3.18*rock,-1.35*nod)
    return (0,-.149*second,-6.65*second,.041*rock,-4.6*rock,.82*rock)
def point(e):
    if e['actors'][0]=='red':return np.array([-43.416,94.035,.547])
    if e['actors'][0]=='black':return np.array([-50.9,87.554,.36])
    return np.array([e['x'],e['y'],.58])
rng=np.random.default_rng(90121)
particles=[]
for ie,ev in enumerate(events):
    cc=motion.at(ev['t0'])[ev['actors'][1]]
    yaw=cc['yaw'];axis=R(z=yaw)
    for k in range(104):
        name='ember' if k<49 else rng.choice(['chip','chipglass','flake'],p=[.54,.34,.12])
        spark=name=='ember'
        launch=ev['t0']+rng.uniform(.003,.133)
        at=point(ev)+axis@np.array([cc['speed']*(launch-ev['t0']),rng.uniform(-.31,.31),rng.uniform(-.31,.27)])
        speed=axis@rng.uniform([-5,-8,.5],[7,8,6.8])*(1.31 if spark else .68)+axis[:,0]*cc['speed']*.62
        size=rng.uniform(.015,.117) if not spark else rng.uniform(.045,.195)
        dims=(size,.008,.008) if spark else(size,size*rng.uniform(.46,.96),size*rng.uniform(.15,.67))
        omega=rng.uniform(-22,22,3)
        particles.append((launch,at,speed,omega,np.diag(dims),desc['shards'][name],rng.uniform(.12,.45) if spark else 7,spark))
def sample(t,cut,track):
    q=motion.at(t);cam=camera.camera(t,q,cut);track[:4]=cam
    orig={};rot={};offsets={}
    for i,tag in enumerate(tags):
        st=q[tag];orig[tag]=np.array([st['x'],st['y'],0])+correction(t,tag)
        dx,dy,dyaw,dz,dr,dp=deflection(t,tag)
        offsets[tag]=(dx,dy,dyaw*pi/180,dz,dr*pi/180,dp*pi/180)
        orig[tag]+=R(z=route.frame(st['s'])[2])@np.array([dx,dy,0.])
        rot[tag]=R(z=st['yaw']+dyaw*pi/180)
        track[4+i*2]=(*orig[tag],st['brake'])
        track[5+i*2]=(*rot[tag][:,0],st['speed'])
    index=np.argsort(np.sum((lights[:,:3]-track[0,:3])**2,axis=1))[:10]
    track[10:30]=lights[index].reshape(-1,4)
    for i,ev in enumerate(events):
        dt=t-ev['t0']
        track[30+i]=(*point(ev),1.15*math.exp(-dt*12) if 0<dt<.55 else 0)
    ts=track[32:].reshape(-1,4,4)
    for ix,m in enumerate(parts):
        what=m['name'].split('.');tag=what[0];ids=m['groups'];sel=0
        if tag=='set':
            ts[ix,3,3]=ids[0];continue
        st=q[tag];rot0=rot[tag];location=orig[tag]
        dx,dy,dyaw,dz,dr,dp=offsets[tag]
        if what[1]=='body':
            d=R(st['roll']+dr,-st['pitch']-dp);r=rot0@d
            base=np.array([0,0,.42 if tag=='red' else .56])
            pos=location+base-r@base+[0,0,st['heave']+dz]
            delta=t-events[0 if tag!='silver' else 1]['t0']
            if len(ids)>1:
                def smooth(u):
                    u=max(0,min(1,u));return u*u*(3-2*u)
                sel=int(round(8*smooth(delta/.114)))
                if tag=='black' and t>events[1]['t0']:sel=8+int(round(6*smooth((t-events[1]['t0'])/.104)))
        else:
            end=what[2];wheel=st['wheels'][end]
            phase=wheel['spin']+(.63 if end[0]=='F' else .14)
            if tag!='red' and t>=51.4:phase+=np.dot(rot0[:,0],correction(t,tag))/motion.VEHICLES[tag]['radius']
            phase+=(dx-dyaw*m['offset'][1])/motion.VEHICLES[tag]['radius']
            if what[1]=='tyre':sel=int(round(phase*68*len(ids)/(2*pi)))%len(ids)
            angle=phase if what[1]=='spin' else 0
            r=rot0@R(y=angle,z=wheel['steer']);pos=location+rot0@m['offset']
            if tag=='red' and end[1]=='L':r[:,1]*=-1
        ts[ix,:3,:3]=r.T;ts[ix,3,:3]=pos;ts[ix,3,3]=ids[sel]
    if t<events[0]['t0']:return
    for ix,(launch,at,speed,omega,dims,idx,life,spark) in enumerate(particles,len(parts)):
        dt=t-launch
        if dt<0 or dt>=life:continue
        pos=at+speed*dt;pos[2]-=4.905*dt*dt
        flight=(speed[2]+math.sqrt(speed[2]**2+19.62*at[2]))/9.81
        if dt>flight:
            if spark:continue
            u=dt-flight
            pos=at+speed*(flight+.155*(1-math.exp(-u*4)));pos[2]=.019+.19*abs(math.sin(u*12))*math.exp(-u*5)
        rot1=R(0,-math.atan2(speed[2]-9.81*dt,np.linalg.norm(speed[:2])),math.atan2(speed[1],speed[0])) if spark else R(*(omega*min(flight+.37,dt)))
        ts[ix,:3,:3]=(rot1@dims).T;ts[ix,3,:3]=pos;ts[ix,3,3]=idx
def build(path,frames,spp):
    ni=len(parts)+len(particles)
    base=np.zeros((spp,32+ni*4,4),'f');z=base[:,32:].reshape(spp,ni,4,4);z[:]=np.eye(4);z[:,:,-1,-1]=-1
    # A masked particle must always point to a valid, tiny BLAS.
    with open(path,'wb')as f:
        f.write(struct.pack('4I',len(frames),ni,spp,32))
        for frame in frames:
            t=frame/96;cut=camera.shotid(t)
            shutter=.9 if 48<=t<56 else 2.03
            buf=base.copy()
            for j in range(spp):
                sample(t+shutter*((j+.5)/spp-.5)/96,cut,buf[j])
            f.write(struct.pack('I',frame));buf.tofile(f)
if __name__=='__main__':
    dest=sys.argv[1];spp=int(sys.argv[2]);args=sys.argv[3:]
    if args[0]=='film':frames=[i for i in range(0,5760,4) if not 4608<=i<5376]
    elif args[0]=='reaction':frames=list(range(4812,4956))+list(range(5011,5153))+list(range(5198,5347))
    elif args[0]=='repair':frames=list(range(4812,4956))+list(range(4996,5060))+list(range(5183,5255))
    elif args[0]=='turn':frames=list(range(4608,5376))
    elif args[0]=='survey':frames=[round(v[0]*96) for v in camera.shots]+[round((x[0]+y[0])*48)for x,y in zip(camera.shots,camera.shots[1:]+[(60,)])]+[round(t*96)-2 for t in [e[0]for e in camera.shots[1:]]+[60]]
    else:frames=[round(96*float(x)) for x in args]
    build(dest,sorted(set(frames)),spp)

