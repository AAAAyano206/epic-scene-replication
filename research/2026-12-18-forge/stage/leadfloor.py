"""One-way lead clearance. Protect the solved hitch points and evaluate in world metres."""
import numpy as np
from fragments import basis
windows=((6762,6809,11),(7054,7095,12))
def weight(x):
    a=np.clip(x,0,1)
    return a*a*(3-2*a)
def sample(p,n=12):
    t=np.arange(n)[:,None]/n
    return np.vstack([(a+(b-a)*t) for a,b in zip(p,p[1:])]+[p[-1:]])
def test(p,car):
    x,y,z=((sample(p)-car[:3]) @ basis(car)).T
    return int(np.sum((np.abs(x)<.98)&(np.abs(y)<2.42)&(z>.14)&(z<1.32)))
def lower(p,car,i,lo,hi):
    # A longitudinally constrained cord lies against the lower envelope of a
    # moving floor. Project the upper obstacle and the road in alternating order.
    q=p.copy()
    t=weight((i-lo)/8.)*weight((hi-i)/8.)
    if t==0:return q
    speed=np.linalg.norm(np.diff(p[:,:2],axis=0),axis=1)
    # Evaluate the swept floor at shared cable points. Inflate its silhouette
    # by a little over half a sample to protect the intervening segments.
    R=basis(car)
    base=p.copy();base[:,2]=.05
    x,y,h=((base-car[:3]) @ R).T
    floor=.05+(.082-h)/max(R[2,2],.55)
    margin=np.maximum(abs(x)-1.12,abs(y)-2.56)
    cap=p[:,2].copy()
    ratio=weight((.49-margin)/.36)
    cap-=ratio*np.maximum(0,p[:,2]-np.maximum(.041,floor))
    cap[[0,-1]]=p[[0,-1],2]
    z=cap.copy()
    for _ in range(70):
        rhs=(z[:-2]*speed[1:]+z[2:]*speed[:-1])/np.maximum(1.e-6,speed[1:]+speed[:-1])
        z[1:-1]=np.minimum(cap[1:-1],rhs)
        z[1:-1]=np.maximum(.041,z[1:-1])
    q[:,2]+=t*(z-p[:,2])
    assert np.array_equal(q[[0,-1]],p[[0,-1]])
    return q
def apply(index,rows,rigs):
    from mathutils import Vector
    for lo,hi,j in windows:
        if not lo<=index<=hi:continue
        lead,ends=rigs.ob[1]
        pts=lead.data.splines[0].points
        data=np.empty(len(pts)*4,float)
        pts.foreach_get('co',data)
        co=data.reshape(-1,4)
        carrier=np.array(rigs.carrier.location)
        p=co[:,:3]+carrier
        q=lower(p,rows[j],index,lo,hi)
        co[:,:3]=q-carrier
        pts.foreach_set('co',co.astype('f').ravel())
        lead.data.update_tag()
        for end,(a,b) in zip(ends,((0,1),(-1,-2))):
            direction=Vector(q[b]-q[a])
            if a<0:direction.negate()
            end.rotation_euler=direction.to_track_quat('Z','X').to_euler()
        err=np.max(np.abs(p[[0,-1]]-q[[0,-1]]))
        print('CLEARANCE',index,test(p,rows[j]),test(q,rows[j]),round(float(q[:,2].min()),5),float(err),
              round(float(np.linalg.norm(np.diff(q,axis=0),axis=1).sum()-np.linalg.norm(np.diff(p,axis=0),axis=1).sum()),6),flush=True)

if __name__=='__main__':
    from pathlib import Path
    s=Path(__file__).resolve().parents[2]/'2026-12-18-grit/solve'
    line=np.load(s/'mechanics-cache.npz')['cable_nodes_world']
    states=np.load(s/'physics/state.npz')['state']
    for lo,hi,j in windows:
        hits=[]
        for i in range(lo,hi+1):
            p=line[i-6120,1].astype(float)
            a=states[i,j]
            q=lower(p,a,i,lo,hi)
            hits.append([test(p,a),test(q,a)])
            if hits[-1][1]:print(i,hits[-1],q[:,2].min())
        print(j,np.count_nonzero(hits,axis=0))
