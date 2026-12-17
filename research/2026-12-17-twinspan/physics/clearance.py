"""Check the routed free span plus both end sections against every interceptor.
Use oriented body boxes and continuous segment clipping, at each 120 Hz sample.
"""
from pathlib import Path
import numpy as np
import json
HERE=Path(__file__).resolve().parent

def rotate(a):
    yaw,pitch,roll=a[...,3],a[...,4],a[...,5]
    c=np.cos(yaw);s=np.sin(yaw);b=np.cos(roll);q=np.sin(roll);d=np.cos(pitch);f=np.sin(pitch)
    return np.stack([c*b,c*q*f-s*d,c*q*d+s*f,s*b,s*q*f+c*d,s*q*d-c*f,-q,b*f,b*d],axis=-1).reshape(a.shape[:-1]+(3,3))

def route(s,rot,j,load,rest):
    side=2*j-1
    a=s[:,j,:3]+rot[:,j] @ np.array([0.,-2.64,.54])
    b=s[:,2,:3]+rot[:,2] @ np.array([side*1.22,1.53,.55])
    x=rot[:,j,:,0];y=rot[:,j,:,1]
    vx=rot[:,2,:,0];vy=rot[:,2,:,1]
    dot=lambda a,b:np.sum(a*b,axis=-1)
    elbow=dot(b-a,y)>0
    c=a+elbow[:,None]*np.sign(dot(b-a,x))[:,None]*1.09*x
    lug=(dot(c-b,vy)<0)&(side*dot(c-b,vx)>0)
    d=b+lug[:,None]*side*.38*vx
    dist=np.linalg.norm(d-c,axis=1)
    stub=elbow*1.09+lug*.38
    free=rest-stub
    drop=np.minimum(.49,np.sqrt(np.maximum(0.,.375*dist*(free-dist)))+.032/(1+load/12000))
    ns=20-elbow.astype(int)-lug.astype(int)
    u=np.clip((np.arange(21)[None,:]-elbow[:,None])/ns[:,None],0,1)[...,None]
    path=c[:,None,:]+(d-c)[:,None,:]*u
    path[:,:,2]=np.maximum(.04,path[:,:,2]-4*u[:,:,0]*(1-u[:,:,0])*drop[:,None])
    direction=(d-c)/dist[:,None]
    bow=np.sin(np.pi*u)*np.c_[-direction[:,1],direction[:,0],np.zeros(len(s))][:,None]*side
    slack=np.flatnonzero(free>dist+.05)
    lo=np.zeros((len(slack),1,1));hi=lo+1.8
    for _ in range(13):
        mid=(lo+hi)/2
        arc=np.linalg.norm(np.diff(path[slack]+mid*bow[slack],axis=1),axis=2).sum(axis=1)
        flag=(arc<free[slack])[:,None,None]
        lo=np.where(flag,mid,lo);hi=np.where(flag,hi,mid)
    path[slack]+=bow[slack]*lo
    path[:,0]=a;path[:,-1]=b
    return path,dist+stub,elbow,lug

def test(path,s,rot,k):
    # Restrict the expensive tests to cars within the moving tow envelope.
    frames=np.flatnonzero(np.linalg.norm(s[:,k,:2]-s[:,2,:2],axis=1)<15)
    if not len(frames):return None,[]
    q=np.einsum('nij,nki->nkj',rot[frames,k],path[frames]-s[frames,k,None,:3])
    x=q[:,:-1];v=np.diff(q,axis=1)
    den=np.where(np.abs(v)<1e-10,1e-10,v)
    def violation(margin):
        h=np.array([.99,2.525,.80])+margin
        low=([0.,0.,.80]-h-x)/den
        high=([0.,0.,.80]+h-x)/den
        t0=np.maximum(0,np.minimum(low,high).max(2))
        t1=np.minimum(1,np.maximum(low,high).min(2))
        return (t0<=t1).any(axis=1)
    l=0.;r=10.
    for _ in range(16):
        m=(l+r)*.5
        if violation(m).any():r=m
        else:l=m
    return round(float(l),4),frames[violation(.057)].tolist()

def audit(folder=HERE):
    f=np.load(folder/'state.npz');s=f['state'].astype('d');rot=rotate(s)
    out=[]
    for j in range(2):
        path,total,elbow,lug=route(s,rot,j,f['tension'][:,j],float(f['rope_rest']))
        margins={};hits={}
        for k in range(3,s.shape[1]):
            m,t=test(path,s,rot,k)
            if m is not None:margins[str(f['names'][k])]=m
            if t:hits[str(f['names'][k])]=t
        expected=np.maximum(float(f['rope_rest']),total)
        lengths=np.linalg.norm(np.diff(path,axis=1),axis=-1).sum(axis=-1)
        out.append(dict(tractor=str(f['names'][j]),bumper_guide_samples=int(elbow.sum()),vault_guide_samples=int(lug.sum()),
                   nearest_police_box_linf_m=margins,intersections_at_57mm=hits,
                   min_z_m=round(float(path[:,:,2].min()),4),max_arc_error_m=round(float(abs(expected-lengths).max()),4)))
    return out
if __name__=='__main__':
    data=audit()
    (HERE/'clearance.json').write_text(json.dumps(data,indent=2)+'\n')
    print(data)
