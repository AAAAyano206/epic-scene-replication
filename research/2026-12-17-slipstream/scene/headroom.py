"""Moving crown versus the actual cage binding and a second conservative outer panel proxy."""
import numpy as np,json
from pathlib import Path
from seating import sample,conform
from controls import register
from occupant import blend
base=Path(__file__).resolve().parents[1]
d={}
conform(dict(np.load(base/'physics/motion.npz')),d)
part,weights,mat=blend(base,register(np.load(base/'cabin/cabin.npz')['driver']))
ix=np.flatnonzero(part[:,2]>1.40)
ix=ix[np.linspace(0,len(ix)-1,1024,dtype=int)]
head=part[ix,:3].astype(float)
skin=weights[ix]
metal=np.load(base/'panels/metal-state.npz')['metal_a']
clearance=[];shell=[]
def smooth(t):
    t=np.clip(t,0.,1.)
    return t*t*(3.-2.*t)
for i,t in enumerate(mat):
    points=sum((head @ pose[:3,:3].T+pose[:3,3])*skin[:,j:j+1] for j,pose in enumerate(t))
    def gap(z):
        roof=points.copy();roof[:,2]=z
        idx,w=sample(roof)
        return float(np.min(z+np.sum(d['cage_displacement_local'][i,idx,2]*w,axis=1)-points[:,2]))
    clearance.append(gap(1.76))
    # Lowest rest plane of body_roof_single_shell. At the crown there are
    # no pillar hinges and the upper door / front masks are both zero.
    x,y=points[:,:2].T
    assert abs(x).max()<.7 and y.min()>-1.43 and y.max()<1.27
    bay=1.-smooth((abs(x)-.48)/.35)
    across=np.sin((x+.11)*23.)*.57+np.sin((y-.17)*15.)*.23
    bow=.5+.5*np.cos(9.72*(y-.14))
    shell.append(gap(1.82-metal[i,2]*bay*(.15+.48*bow+.29*across)))
assert min(clearance)>0 and min(shell)>0
result=dict(crown_samples=len(head),frames=len(mat),liner_rest_height=1.76,minimum_m=min(clearance),
            sample=int(np.argmin(clearance)),outer_lower_plane_min_m=min(shell),outer_sample=int(np.argmin(shell)),
            limitation='Vertical proxy only. No lateral inversion of the folded surface, soft tissue or injury prediction.')
print(result)
(base/'evidence/headroom.json').write_text(json.dumps(result,indent=2)+'\n')
