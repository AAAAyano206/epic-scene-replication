"""Separating-axis distances for the four oriented footprints before first contact."""
from route import *
from itertools import combinations
def check():
 z=np.load(Q/'path.npz')
 p,r=z['pos'],z['rot']
 dim=np.load(Q/'world.npz')['dimensions']*.5
 records=[]
 for j,k in combinations(range(4),2):
  sl=slice(HIT-24960 if k==3 else 0,HIT)
  a=p[sl,j,:2]-p[sl,k,:2]
  m=r[sl,j,:2,:2];n=r[sl,k,:2,:2]
  axes=np.concatenate([m,n],2);at=np.swapaxes(axes,1,2)
  gap=(abs(np.einsum('ijk,ij->ik',axes,a))-abs(at@m)@dim[j,:2]-abs(at@n)@dim[k,:2]).max(1)
  records.append(dict(actors=[j,k],first=sl.start,end=sl.stop,closest_step=int(np.argmin(gap)+sl.start),min_axis_gap_m=float(gap.min()),intersections=int((gap<0).sum())))
  assert min(gap)>0
 (D/'evidence/spacing.json').write_text(json.dumps(records,indent=2)+'\n')
if __name__=='__main__':check()
