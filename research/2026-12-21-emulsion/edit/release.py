"""Camera match for H3. World positions, release and contact times all come from one cache."""
from sequence import *
import numpy as np
def chains(cfg,n):
 w=np.load(REC/'solve/world.npz')
 marks=json.loads((D/'edit/impacts.json').read_text())
 u=cfg['release'];start=(frame('free')-frame('hit'))*5
 assert 5*(u+1)+start==int(w['release_time']*120+.5)
 focal,H,cy,cx=cfg['camera']
 pts=w['rope_points']
 result=[]
 for j,tr in enumerate(cfg['mounts']):
  samples=[]
  for i in range(n):
   f=start+5*i;anchor=start+5*min(i,u)
   root=pts[f,j,-1];a=pts[anchor,j]
   x,y=np.array(tr[min(i,u)])[1:];z=focal*(H-cfg['hitch_height'])/(y-cy)
   mount=np.array([(x-cx)*z/focal,cfg['hitch_height'],z])
   base=np.array(cfg['root'][j]);vector=mount-base
   # Match measured vehicle anchors to the view from the load. Preserve lateral
   # swing, vertical displacement, sag and post-release motion in local metres.
   along=a[0,:2]-a[-1,:2];length=np.linalg.norm(along)
   direction=along/length;perp=np.array([-direction[1],direction[0]])
   line=pts[f,j,::-1];local=line[:,:2]-root[:2]
   v=local @ direction/length;cross=local @ perp
   p=base+v[:,None]*vector
   p[:,0]-=cross;p[:,1]=line[:,2]*cfg['hitch_height']/max(.12,a[0,2])
   p[:,2]=np.maximum(.85,p[:,2])
   scale=focal/p[:,2];xy=np.column_stack([cx+p[:,0]*scale,cy+(H-p[:,1])*scale])
   shadow=xy.copy();shadow[:,1]+=p[:,1]*scale
   touch=marks['ground'][j]
   samples.append(dict(xyz=p,xy=xy,scale=scale,shadow=shadow,contact=touch if i>=touch else -1,cam=cfg['camera']))
  result.append(samples)
 with (D/'evidence/hitches.tsv').open('w')as stream:
  print('frame\tsolve_index\tside\tattached\tx\ty\tclearance_m',file=stream)
  for i in range(n):
   for j in range(2):
    f=start+5*i;x,y=result[j][i]['xy'][-1]
    print(frame('free')+i,f,j,int(i<=u),round(x,2),round(y,2),round(float(pts[f,j,0,2]-.025),5),sep='\t',file=stream)
 return result
