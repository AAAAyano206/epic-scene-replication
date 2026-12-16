"""Orthographic extraction of the underbody facing the road; the ribs are a procedural finish."""
from pathlib import Path
import numpy as np,cv2,sys,json,hashlib
here=Path(__file__).resolve().parent
meshfile=Path(sys.argv[1]) if len(sys.argv)>1 else here.parent/'vehicle/outputs/canonical-mesh.npz'
data=np.load(meshfile);v=data['vertices'];t=data['triangles'];m=data['triangle_material']
q=v[t];q=q[(q[:,:,2].min(1)<0.09)&(q[:,:,1].max(1)>0)&(m!='tire')&(m!='metal')]
pts=(q[:,:,:2]+[.72,0])*[400,208];height=np.full((510,576),1.,'f')
for tri,p in zip(q,pts):
 a,b=np.maximum([0,0],np.floor(p.min(0)).astype(int));c,d=np.minimum([575,509],np.ceil(p.max(0)).astype(int))
 if a>c or b>d:continue
 mask=np.zeros((d-b+1,c-a+1),np.uint8);cv2.fillConvexPoly(mask,np.int32(p-[a,b]),1)
 v=height[b:d+1,a:c+1];v[:]=np.minimum(v,np.where(mask>0,tri[:,2].mean(),1.))
# Stamped ribs and fasteners on the protective sheet. Ground is nearly black with small sky highlights.
Z=np.minimum(height,-.012);Z=cv2.GaussianBlur(Z,(0,0),2.3)
for x in range(80,551,104):
 cv2.line(Z,(x,55),(x,361),-.43,8,cv2.LINE_AA)
for x in (27,280,547):
 for y in (31,202,442):cv2.circle(Z,(x,y),7,-.5,-1)
Z=cv2.GaussianBlur(Z,(0,0),2.)
dy,dx=np.gradient(Z)
light=np.clip(17+(Z+.35)*27.+(2*dx-dy)*310,6,65)
light+=np.random.default_rng(9).normal(0,1.8,light.shape)
panel=np.uint8(np.clip(light[:,:,None]*[1.54,1.14,.92],0,255))
cv2.imwrite(str(here/'undertray.png'),panel)
(here/'undertray.json').write_text(json.dumps(dict(mesh_sha256=hashlib.sha256(meshfile.read_bytes()).hexdigest(),triangles=len(q),coverage=float((height<1).mean()),width_m=1.44,length_m=2.45),indent=1))
