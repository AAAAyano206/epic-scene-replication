"""Replay the 21-node render leads and test samples against moving police body proxies."""
import sys,json,math
from pathlib import Path
import numpy as np
from scipy.spatial.transform import Rotation
def line(p,m,j,force,slack):
    side=1-2*j
    a=p[j]+m[j]@[-.67*side,-2.88,.55]
    b=p[2]+m[2]@[side*1.22,1.53,.55]
    tx,ty=m[j].T[:2];vx,vy=m[2].T[:2]
    c=a.copy();d=b.copy()
    if (b-a)@ty>0:c+=tx*((1.12 if (b-a)@tx>0 else -1.12)+.67*side)
    if (c-b)@vy<0 and side*((c-b)@vx)>0:d+=vx*(side*.38)
    dist=np.linalg.norm(d-c);rest=slack-np.linalg.norm(a-c)-np.linalg.norm(d-b)
    drop=min(.49,math.sqrt(max(0.,.375*dist*(rest-dist)))+.032/(1+float(force[j])/12000))
    count=20-int(np.any(c!=a))-int(np.any(d!=b))
    u=np.linspace(0,1,count+1)[:,None]
    span=c+(d-c)*u
    span[:,2]=np.maximum(.04,span[:,2]-4*u[:,0]*(1-u[:,0])*drop)
    if rest>dist+.05:
        delta=d-c
        bow=np.sin(np.pi*u)*np.array([-delta[1],delta[0],0])*side/max(.01,dist)
        lo,hi=0.,1.8
        for _ in range(13):
            mid=(lo+hi)/2
            if np.linalg.norm(np.diff(span+mid*bow,axis=0),axis=1).sum()<rest:lo=mid
            else:hi=mid
        span+=bow*lo
    if np.any(c!=a):span=np.vstack([a,span])
    if np.any(d!=b):span=np.vstack([span,b])
    return span

def report(src,out,mode=None):
    from guide import solve
    changed=[];elongation=[]
    raw=np.load(src);s=raw['state'];mats=Rotation.from_euler("yxz",s[:,:,[5,4,3]].reshape(-1,3)).as_matrix().reshape(len(s),13,3,3)
    hits={};depth={};ids=list(raw['names'])
    for k in range(6120,7680):
        p=s[k,:,:3];m=mats[k]
        for j in range(2):
            nodes=line(p,m,j,raw['tension'][k],float(raw['rope_rest']))
            if mode:
                prev=nodes
                nodes=solve(nodes,s[k],np.zeros(3))
                assert np.all(nodes[[0,-1]]==prev[[0,-1]])
                if np.max(np.abs(nodes-prev))>.0001:
                    changed.append(k)
                    elongation.append(np.linalg.norm(np.diff(nodes,axis=0),axis=1).sum()-np.linalg.norm(np.diff(prev,axis=0),axis=1).sum())
            u=np.arange(8)[None,:,None]/8
            xyz=(nodes[:-1,None,:]*(1-u)+nodes[1:,None,:]*u).reshape(-1,3)
            for i in range(3,13):
                if np.linalg.norm(p[i]-p[2])>16:continue
                rel=(xyz-p[i])@m[i]
                for name,centre,half in [('lower',[0,0,.72],[1.98*.47,5.05*.47,.30]),('upper',[0,.15,1.6*.67],[1.98*.39,5.05*.31,.4])]:
                    d=float(np.min(np.max(np.abs(rel-centre)-half,axis=1)))
                    if d<0:
                        key=f'{ids[j]}-{ids[i]}-{name}'
                        hits.setdefault(key,[]).append(k)
                        depth[key]=max(depth.get(key,0),-d)
    result={k:dict(first_frame=v[0],last_frame=v[-1],frame_count=len(v),max_depth_m=round(depth[k],4)) for k,v in hits.items()}
    print(result,sorted(set(changed))[:4],len(set(changed)),max(elongation,default=0))
    Path(out).write_text(json.dumps(dict(changed_frames=sorted(set(changed)),extra_arc_m=max(elongation,default=0),start=6120,end_exclusive=7680,rate=120,cable_centre_inside_police_proxies=result),indent=2)+'\n')
if __name__=='__main__':report(*sys.argv[1:])
