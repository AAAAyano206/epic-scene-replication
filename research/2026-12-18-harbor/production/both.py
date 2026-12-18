"""Both rollovers, uninterrupted, at 120 Hz. The wider move keeps the first wreck in view."""
from rushes import film,h
from prints import w,branch
import json,sys,numpy as np
from bridge import hero
from sight import project
out=w/'together';out.mkdir(exist_ok=True)
pack=w/'bend10/physics'
state=np.load(pack/'state.npz')['state']
events=json.loads((pack/'events.json').read_text())
sample=[]
for k in range(6120,7680):
    src='north-slow' if k<6452 else 'landing-a' if k<6785 else 'bridge-a' if k<7120 else 'bridge-b' if k<7456 else 'gantry-b'
    file=w/src/f'{k}.jpg'
    assert file.exists() and file.stat().st_size>5000,file
    dest=out/file.name
    if dest.is_symlink():dest.unlink()
    dest.symlink_to(file.resolve())
    sample.append(project(state[k,[0,1,2,11,12],:3]+[0,0,1.05],*hero(state,k/120,events)))
d=branch(out,'hero-both',6120,7680)
proof={}
for j,(n,i) in enumerate(zip(['yellow','blue','vault','patrol8','patrol9'],[6120,6120,6120,6784,7069])):
    pts=np.array(sample)[i-6120:,j,:]
    proof[n]=dict(start=i,min_xy=pts.min(0).tolist(),max_xy=pts.max(0).tolist(),center_offscreen=int(((pts<0)|(pts>1)).any(axis=1).sum()))
print(proof,flush=True)
(h/'evidence/both-projection.json').write_text(json.dumps(proof,indent=1)+'\n')
film(d,'both-action',1224,1536,24,w/'editorial/conform/harbor-64.wav',51)
film(out,'both-slow',6120,7680,120)
film(out,'both-hit',6720,7510,120)
