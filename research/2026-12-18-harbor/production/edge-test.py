"""Check the whole pickup and vault footprints against every marker, in metres."""
from pathlib import Path
import numpy as np,json
from islands import path
H=Path(__file__).resolve().parents[1]
s=np.load(H.parents[1]/'.runtime/harbor/sroad/physics/state.npz')['state'][2220:3060,:3]
# Use the circumradius of the base as a conservative disc.
x=np.arange(23.,97.,2.6);y=300.+path(x)
m=np.c_[np.tile(x,2),np.r_[y-6.55,y+6.55]]
report={}
for j,name in enumerate(['yellow','blue','vault']):
    q=s[:,j];d=m[None,:,:]-q[:,None,:2];a=q[:,3,None]
    z=np.stack([d[:,:,0]*np.cos(a)+d[:,:,1]*np.sin(a),d[:,:,1]*np.cos(a)-d[:,:,0]*np.sin(a)],axis=-1)
    gap=np.linalg.norm(np.maximum(np.abs(z)-([1.085,2.85] if j!=2 else [1.59,1.65]),0),axis=-1)-.466/np.sqrt(2)
    i,k=np.unravel_index(gap.argmin(),gap.shape)
    report[name]=dict(clearance=float(gap[i,k]),frame=int(i+2220),marker=m[k].tolist(),min_yaw=float(np.rad2deg(a).min()),max_yaw=float(np.rad2deg(a).max()),overlap_frames=int(np.sum(gap.min(1)<0)))
print(json.dumps(report))
(H/'evidence/linked-edge.json').write_text(json.dumps(report,indent=2)+'\n')
