"""Supplemental ground spray and dirty water driven by solved contact and roof skid."""
import numpy as np,json,cv2 as cv
def entrain(plume,source):
    s=np.load(source/'physics/state.npz')['state']
    v=np.gradient(s[:,:,:3],axis=0)*120.
    rng=np.random.default_rng(361716)
    layers=[]
    def release(k,x,vel,n,rise,weight,linger):
        r=rng.uniform
        for _ in range(n):
            o=x+rng.normal(0,[.31,.29,.095])
            o[2]=max(.065,o[2])
            w=rng.normal(0,[1.68,1.52,.25])+vel*r(.13,.55)
            w[2]=r(.17,rise)
            layers.append([k+int(r(0,5)),*o,*w,r(linger*.52,linger),r(.05,.26),r(.48,1.44),weight*r(.91,2.16),1])
    for e in json.loads((source/'physics/events.json').read_text()):
        if 'vault' not in (e.get('a'),e.get('b')) or e['t']<56:continue
        k=round(e['t']*120)
        j=11 if k<7000 else 12
        release(k,np.array(e['point']),v[k-4,j],140,2.83,.077,1.54)
    for e in json.loads((source/'impact/events.json').read_text()):
        if e['name']=='sweep_kiosk' and e['count']>50:
            k=round(e['t']*120)
            x=np.array(e['point']);x[2]=.25
            release(k,x,v[k-3,11],235,3.1,.085,2.57)
    for j in (11,12):
        for k in range(6785 if j==11 else 7066,7600,3):
            speed=np.linalg.norm(v[k,j,:2])
            if speed<3.:continue
            # Acceleration gates possible landing impulses, suppress the ballistic arc.
            angle=s[k,j,5];tilt=s[k,j,4]
            lift=v[k+2,j,2]-v[k-2,j,2]+4*9.81/120
            sliding=np.cos(angle)<-.89 and s[k,j,2]<1.6
            if not sliding and lift<.28:continue
            x=s[k,j,:3].copy();x[2]=.105
            release(k,x,v[k,j],18 if lift>.62 else 5,1.7,.078*min(1.,speed*.1),1.78)
    plume.a=np.vstack([plume.a,np.array(layers,dtype='f')])
