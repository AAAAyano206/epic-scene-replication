"""Camera coverage and limits of the bumper-to-skin test. No subjective realism score."""
import numpy as np,json,hashlib
from pathlib import Path
from optic import track
from coachwork import accessories
from seating import conform,sample
from scipy.spatial import cKDTree
from itertools import product
home=Path(__file__).resolve().parents[1]
m=dict(np.load(home/'physics/motion.npz'))
d=dict(np.load(home/'structure/damage-120hz.npz'))
fold=conform(m,d)
def mesh(name):
    return np.load(home/'asset/outputs'/name/'render-mesh.npz')['position'].astype(float)
suv=mesh('black-suv')
yellow=mesh('yellow-supercar')
def corner(x):
    return np.unique(x[(x[:,0]>.56)&(x[:,1]>.33)&(x[:,2]<1.04)],axis=0)
yellow=yellow[(yellow[:,0]<-.5)&(yellow[:,1]<-.27)&(yellow[:,2]<1.08)]
a=corner(suv)
extras,idx=accessories()
# Subdivide the protector so that a broad polygon is sampled between its corners too.
tri=extras[idx].reshape(-1,3,10)[:,:,:3]
tri=tri[(tri[:,:,0].max(1)>.54)&(tri[:,:,1].max(1)>.23)]
add=corner(np.concatenate([np.einsum('v,ivj->ij',[u/16,v/16,(16-u-v)/16],tri) for u in range(17)for v in range(17-u)]))
points=np.vstack((a,add));k,w=sample(points)
target=cKDTree(yellow)
trace=[]
for i in range(108,205):
    p=points+np.einsum('ijk,ij->ik',d['cage_displacement_local'][i][k],w)
    x=((p @ m['rot'][i,0].T)+m['pos'][i,0]-m['pos'][i,1]) @ m['rot'][i,1]
    dist,_=target.query(x)
    trace.append([i,dist[:len(a)].min(),dist.min(),np.linalg.norm(m['contact_force'][i,0])])
z=np.array(trace)
np.savetxt(home/'evidence/clearance.csv',z,delimiter=',',header='sample,base_skin_m,with_wraparound_corner_m,contact_n',comments='',fmt='%d,%.6f,%.6f,%.3f')
views=track(m)
q=np.stack([x[3]for x in views])
def frame_box(j,bounds):
    pts=np.array(list(product(*bounds)))
    world=np.einsum('nij,kj->nki',m['rot'][:,j],pts)+m['pos'][:,j,None,:]
    clip=np.einsum('nij,nkj->nki',q[:,:,:3],world)+q[:,None,:,3]
    screen=clip[:,:,:2]/np.maximum(clip[:,:,3:],.0001)
    return np.concatenate([screen.min(axis=1),screen.max(axis=1)],axis=1)
black=frame_box(0,[(-1.04,1.04),(-2.2,2.34),(.0,1.92)])
y=frame_box(1,[(-.95,.95),(-2.12,2.18),(0.,1.2)])
blue=frame_box(2,[(-.95,.95),(-2.12,2.18),(0.,1.27)])
good=np.all(np.abs(black)<=1.,axis=1)
three=good & np.all(np.abs(y)<=1.,axis=1)&np.all(np.abs(blue)<=1.,axis=1)
data=dict(clock_hz=120,views=len(black),black_box_within_frame=int(good.sum()),black_centre_inside=int((np.abs(black[:,:2]+black[:,2:]).max(1)<2).sum()),three_boxes_inside_during_divergence=int(three[809:1112].sum()),
    black_bounds_violations=np.flatnonzero(~good).tolist(),read_as='Conservative uncrushed bounding boxes. No occlusion, no human rating. Mesh gap uses vertex samples, not exact penetration depth.',
    contact_frame=z[12].tolist(),primary_minimum_m=z[12:56,2].min(),secondary_minimum_m=z[71:83,2].min(),
    first_and_second_probe=z[[12,71]].tolist(),continuity_phase_789_791=m['wheel_phase'][789:792,0,0].tolist(),roof_residual_persistent_cap_m=.258,peak_render_fold_m=float(fold.max()))
(home/'evidence/camera.json').write_text(json.dumps(data,indent=2)+'\n')
print({k:v for k,v in data.items() if k not in ('black_bounds_violations','read_as')})
