"""Repeat head clearance against the final skinned liner at each translated crown location."""
import numpy as np,json
from pathlib import Path
from seating import sample,conform
from controls import register
base=Path(__file__).resolve().parents[1]
d={};m=dict(np.load(base/'physics/motion.npz'))
conform(m,d)
c=np.load(base/'cabin/cabin.npz')
part=register(c['driver'])
xyz=np.unique(part[part[:,2]>1.40,:3],axis=0)
head=xyz[np.linspace(0,len(xyz)-1,1024,dtype=int)].astype(float)
tf=c['driver_transforms']
assert len(tf)==2150
clearances=[]
for i,t in enumerate(tf):
    points=head @ t[:3,:3].T+t[:3,3]
    roof=points.copy();roof[:,2]=1.76
    idx,w=sample(roof)
    z=1.76+np.sum(d['cage_displacement_local'][i,idx,2]*w,axis=1)
    clearances.append(float(np.min(z-points[:,2])))
assert min(clearances)>0
measures=dict(crown_samples=len(head),frames=len(clearances),liner_rest_height=1.76,minimum_m=min(clearances),
              sample=int(np.argmin(clearances)),limitation='Moving crown against the deformed liner proxy. No injury model or face and hand contact.')
print(measures)
(base/'evidence/headroom.json').write_text(json.dumps(measures,indent=2)+'\n')
