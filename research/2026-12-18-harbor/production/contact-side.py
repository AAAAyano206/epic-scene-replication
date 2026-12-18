"""Check full cable radius and tyre envelopes alongside the rendered rollovers."""
from pathlib import Path
import numpy as np,json
from guide import solve,rotate
from clearance import line
from pinch import bend,centers,push
changes={}
H=Path(__file__).resolve().parents[1];W=H.parents[1]/'.runtime/harbor'
r=np.load(W/'bend10/physics/state.npz');s=r['state']
results=[]
for j,start,end in [(11,6708,6940),(12,7000,7236)]:
    rows=[]
    for k in range(start,end):
        state=s[k];m=np.array([rotate(a) for a in state]);p=state[:,:3]
        raw=line(p,m,1,r['tension'][k],float(r['rope_rest']))
        nodes=solve(raw,state,[0,0,0])
        before=nodes
        nodes=bend(nodes,state)
        offsets=centers(j,k)
        lifts=[push(nodes,state[j],c) for c in offsets]
        if np.max(np.abs(nodes-before))>.00001 or max(lifts)>.0001:
            changes[str(k)]=dict(vehicle=j,lift=lifts,extra_m=float(np.linalg.norm(np.diff(nodes,axis=0),axis=1).sum()-np.linalg.norm(np.diff(before,axis=0),axis=1).sum()))
        t=np.arange(32)[None,:,None]/32
        u=(nodes[:-1,None,:]*(1-t)+nodes[1:,None,:]*t).reshape(-1,3)
        q=(u-p[j])@m[j]
        def rect(center,half):
            d=np.abs(q-center)-half
            return np.min(np.sqrt(np.square(np.maximum(0,d)).sum(1))+np.minimum(d.max(1),0))-.039
        shells=min(rect([0,0,.72],[.9306,2.3735,.3]),rect([0,.15,1.072],[.7722,1.5655,.4]))
        wheels=[]
        for (x,y,z),h in zip(offsets,lifts):
            dx=np.abs(q[:,0]-x)-.104
            dr=np.hypot(q[:,1]-y,q[:,2]-z-h)-.339
            wheels.append(float((np.hypot(np.maximum(dx,0),np.maximum(dr,0))+np.minimum(np.maximum(dx,dr),0)).min())-.039)
        rows.append([k,round(float(shells),4),round(min(wheels),4),round(float(np.max(raw[:,2]-nodes[:,2])),4)])
    vals=np.array(rows)
    summary={'patrol':j-3,'min_shell_gap_m':float(vals[:,1].min()),'min_wheel_gap_m':float(vals[:,2].min()),'max_guide_m':float(vals[:,3].max()),'negative_body_frames':int((vals[:,1]<0).sum()),'negative_wheel_frames':int((vals[:,2]<0).sum())}
    print(summary);print(vals[vals[:,2].argmin()])
    results.append(dict(summary=summary,frames=rows))
(H/'evidence/contact-side.json').write_text(json.dumps(dict(columns=['tick','shell_gap_m','tyre_gap_m','downward_deflection_m'],cable_radius_m=.039,subdivisions=32,results=results),indent=1)+'\n')

print(len(changes),max(max(r['lift'])for r in changes.values()),max(r['extra_m']for r in changes.values()))
(H/'evidence/pinch.json').write_text(json.dumps(changes,indent=1)+'\n')
