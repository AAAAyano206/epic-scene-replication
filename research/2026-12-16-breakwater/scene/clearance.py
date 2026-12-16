"""Evaluate actual released trim vs conservative wheel cylinders and the finite wet nose."""
from stage import ROOT,wheel,load,np,json
from coachwork import TRIM
from support import deck
from pathlib import Path
import sys

def evaluate(package):
    m=load(ROOT/'physics/motion.npz')
    with np.load(package) as d:
        v=d['component_vertices_world'][:,3]
        a=int(d['component_release_frame'][3])
    b=a+86
    # Barycentric samples cover interior as well as corners and rims.
    bary=np.array([(k/12,j/12,1-(k+j)/12)for k in range(13)for j in range(13-k)])
    q=np.unique(np.round((bary @ TRIM[3]).reshape(-1,3),6),axis=0)
    rows=[]
    for i in range(a,b):
        z=v[i]
        basis=.5*(z[[4,2,1]]-z[0])
        pts=z.mean(axis=0)+q @ basis
        limits=[]
        for k in (0,2):
            matrix,normal=wheel(m,i,0,k)
            p=(pts-matrix[:3,3]) @ matrix[:3,:3]
            # Include the outboard hub and sidewall bulge with margin.
            ax=np.abs(p[:,0])-.166
            rad=np.linalg.norm(p[:,1:],axis=1)-.385
            limits.append(float(np.max([ax,rad],axis=0).min()))
        clearance=min(x[2]-deck(x[0],x[1])[0] for x in pts)
        rows.append([i,*limits,clearance])
    t=np.array(rows)
    return dict(samples=[a,b-1],per_frame=len(q),first_five_min_m=float(t[:5,1:3].min()),
        wheel_bounds_min_m=t[:,1:3].min(axis=0).tolist(),nose_min_m=float(t[:,3].min()),
        wheel_negative_samples=np.sum(t[:,1:3]<0,axis=0).tolist(),nose_negative_samples=int(np.sum(t[:,3]<-.002)))

if __name__=='__main__':
    out=ROOT/'evidence'
    record=dict(second=evaluate(out/'pass2/screen/glass-input.npz'),third=evaluate(ROOT/'structure/glass-120hz.npz'))
    print(record)
    (out/'sill.json').write_text(json.dumps(record,indent=2)+'\n')
    assert record['third']['first_five_min_m']>0 and record['third']['wheel_negative_samples']==[0,0]
