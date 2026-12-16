"""Sample separated vehicle surfaces in proportion to area. One material location per Gaussian."""
from pathlib import Path
import numpy as np
def points(count=125000):
 mesh=np.load(Path(__file__).resolve().parents[1]/'vehicle/outputs/canonical-mesh.npz')
 v=mesh['vertices'];t=mesh['triangles'];items=mesh['triangle_part'];roles=mesh['part_role']
 a,b,c=v[t].transpose(1,0,2);n=np.cross(b-a,c-a);areas=np.linalg.norm(n,axis=1)
 areas[roles[items]=='interior']*=.04
 rng=np.random.default_rng(16169300);ix=rng.choice(len(areas),count,p=areas.astype(float)/areas.astype(float).sum())
 normals=n[ix]/areas[ix,None];normals/=np.linalg.norm(normals,axis=1,keepdims=True)
 uv=rng.random((count,2));uv[uv.sum(1)>1]=1-uv[uv.sum(1)>1]
 p=a[ix]+uv[:,0,None]*(b[ix]-a[ix])+uv[:,1,None]*(c[ix]-a[ix])
 mat=mesh['triangle_material'][ix]
 col=np.tile([.18,.206,.242],(count,1))
 for key,color in dict(glass=[.22,.345,.406],interior=[.065,.072,.082],metal=[.335,.353,.368],trim=[.095,.104,.12],tire=[.065,.075,.081],lamp_red=[.84,.086,.045],lamp_clear=[.87,.92,.96]).items():
  col[mat==key]=color
 stripe=(mat=='paint')&(abs(p[:,0])>.034)&(abs(p[:,0])<.31)&(p[:,2]>.32)
 col[stripe]=[.86,.89,.9]
 transfer=(p[:,0]>.81)&(p[:,1]>1.18)&(abs(p[:,2]-.04+.1*p[:,1])<.028)
 col[transfer]=[.9,.61,.16]
 return p.astype('f'),col.astype('f'),normals.astype('f')
