"""Motion fields on the unpatchified 16 px VAE grid. No RGB rendering."""
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parents[1]
K=D.parent/'2026-12-22-keelson'
R=D.parent/'2026-12-22-rsi'
def smooth(a,width=3):
    q=np.arange(-width,width+1)
    k=np.exp(-.5*(q/(width*.55))**2);k/=k.sum()
    return sum(w*a[np.clip(np.arange(len(a))+d,0,len(a)-1)] for d,w in zip(q,k))
def build():
    phase=np.genfromtxt(K/'evidence/phase.csv',delimiter=',',names=True)[:96]
    state=np.genfromtxt(R/'g1/inputs/load/control.csv',delimiter=',',names=True)[:96]
    z=np.load(D/'geometry/target.npz',allow_pickle=False)
    uv=z['uv'].astype(float)
    point=np.loadtxt(K/'inputs/marks.csv',delimiter=',',skiprows=1)
    marks=np.stack([np.interp(phase['light_guide_index'],point[:,0],x) for x in point.T[1:11]],1).reshape(96,5,2)*3.
    # Use marks only to align the CG camera to the photographic camera.
    src=np.stack([uv[:,4:8].mean(1),uv[:,0],uv[:,1]],1)
    dst=marks[:,[0,2,3]]
    c=src.mean(1);d=dst.mean(1)
    src-=c[:,None];dst=dst-d[:,None]
    # Slowly changing weak-perspective similarity, no free per-vertex registration.
    a=smooth((src*dst).sum((1,2))/(src*src).sum((1,2)),6).clip(.78,1.46)
    b=smooth((src[:,:,0]*dst[:,:,1]-src[:,:,1]*dst[:,:,0]).sum(1)/(src*src).sum((1,2)),6).clip(-.20,.20)
    m=np.array([[a,b],[-b,a]]).transpose(2,0,1)
    off=smooth(d-np.einsum('ti,tij->tj',c,m),5)
    target=uv@m+off[:,None]
    # For rigid controls use the temporal change of the registration residual.
    residual=src@m+np.einsum('ti,tij->tj',c,m)[:,None]+off[:,None]-marks[:,[0,2,3]]
    residual=(residual-smooth(residual,9)).clip(-17,17)
    yy,xx=np.mgrid[:48,:84]
    grid=np.stack([xx*16+7.5,yy*16+7.5-72],-1)
    keys='body roof rear axle wear confidence reveal motion contact history error decel'.split()
    result={k:[] for k in keys}
    count=np.arange(96)
    zmin=z['depth'].min(1)
    delta=np.gradient(target,axis=0)
    fr=np.clip(np.arange(32)*17/5,0,95)
    for idx,stamp in enumerate(fr):
        i=int(round(stamp))
        def kernel(p,rx,ry):
            e=(grid-p)/[rx,ry]
            return np.exp(-.5*(e*e).sum(-1))[...,None]
        def splat(inds,rx,ry):
            pts=[]
            for j in inds:
                vis=.22+.78*float(z['visible'][i,j])
                depth=np.exp(-.12*(z['depth'][i,j]-zmin[i]))
                pts.append(kernel(target[i,j],rx,ry)*vis*depth)
            return np.max(pts,0)
        u=target[i]; p=marks[i]; v=residual[i]
        roof=splat(range(8,22),74,42)
        rear=np.maximum(splat(range(4,8),71,37),kernel(p[0],79,41))
        left=splat(range(22,29),52,49)
        near=kernel(p[2],58,53);far=kernel(p[3],45,40)
        wheels=np.maximum(near,far)
        car=np.maximum.reduce([roof,rear,wheels,left,kernel(p[1],108,73)])
        gate=np.clip((i-22)/10,0,1)*np.clip((96-i)/8,0,1)
        contact=float(state['load_index'][i])
        crush=float(state['permanent_crush_index'][i])
        speed=float(phase['speed_m_s'][i])
        # Project local permanent dent and shell settlement separately.
        width=np.linalg.norm(u[0]-u[2])
        pxm=np.clip(width/1.65,76,170)
        dent=phase['roof_mm'][i]*.001*pxm
        settle=(np.exp(-.5*((i-43)/2.9)**2)-.18*np.exp(-.5*((i-49)/3.2)**2))*pxm*.119
        roll=phase['roll_deg'][i]*np.pi/180
        vertical=np.array([np.sin(roll),np.cos(roll)])
        body=car*np.array([0.,settle])
        # Roof moves inward relative to the shell, not the road. Attenuate any follow-through.
        rf=roof*(vertical*dent)
        rear_flow=rear*v[0]+kernel(p[1],58,42)*(.62*v[0])
        wheel_flow=near*v[1]+far*v[2]
        # Residual of the projection of the permanently frozen crease, in body coordinates.
        door=left*(u[22:].mean(0)-smooth(target[:,22:].mean(1),6)[i]).clip(-10,10)
        flow=np.zeros_like(grid)
        for j in [0,1,4,6,9,13,16,20,23,26]:
            flow+=kernel(u[j],52,49)*delta[i,j].clip(-15,15)/4
        vals=dict(body=body,roof=rf,rear=rear_flow,axle=wheel_flow,wear=door,
                  confidence=np.sqrt(car),reveal=1.-np.minimum(1.,roof+wheels),
                  motion=flow,contact=car*contact,history=car*crush,error=np.zeros_like(grid),
                  decel=car*max(0.,1.-speed/18.84))
        for key,val in vals.items():
            result[key].append((val*gate if val.shape[-1]==2 else val).astype('f'))
    return {k:np.stack(v) for k,v in result.items()},target,marks
if __name__=='__main__':
    data,target,marks=build()
    print({k:float(abs(v).max()) for k,v in data.items()})
