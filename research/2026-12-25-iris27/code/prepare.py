"""Read the public GSA real_car evaluation scan and its pinhole cameras."""
import numpy as np,struct,hashlib,json
from pathlib import Path
def rotate(q):
 w,x,y,z=q
 return np.array([[1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y)],[2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x)],[2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)]])
def read():
 s=Path('source')
 a=(s/'point_cloud.ply').read_bytes()
 m=np.frombuffer(a[a.index(b'end_header\n')+11:],'<f4').reshape(-1,65)
 intr=struct.unpack('<QiiQQ4d',(s/'cameras.bin').read_bytes())
 assert intr[0:3]==(1,1,1)
 r={}
 with (s/'images.bin').open('rb') as f:
  def get(fmt):return struct.unpack('<'+fmt,f.read(struct.calcsize('<'+fmt)))
  for i in range(get('Q')[0]):
   data=get('i7di');name=b''
   while (b:=f.read(1))!=b'\0':name+=b
   f.seek(get('Q')[0]*24,1);R=rotate(data[1:5]);C=-R.T@np.array(data[5:8])
   r[name.decode()]=(R,C)
 return m,dict(sorted(r.items())),intr[-4:]
def align(m):
 from math import sin,cos
 a=-.117;b=.055
 X=m[:,:3];A=np.linalg.eigh(np.cov(X.T))[1].T[[2,1,0]]
 A*=np.sign([A[0,2],A[1,0],A[2,1]])[:,None]*np.array([[-1],[1],[-1]])
 A=np.array([[cos(b),0,sin(b)],[0,1,0],[-sin(b),0,cos(b)]])@np.array([[1,0,0],[0,cos(a),-sin(a)],[0,sin(a),cos(a)]])@A
 c=np.quantile(X@A.T,[.0005,.9995],0).mean(0)
 return A,c
if __name__=='__main__':
 m,rs,intr=read()
 A,c=align(m)
 v=m[:,:3]@A.T-c
 for i in (1,-1):
  for j in (1,-1):
   x,y,z=v.T;print(i,j,np.quantile(z[(abs(x-i*1.79)<.28)&(j*y>.72)],[0,.002,.01,.05]))
 p=Path('data');p.mkdir(exist_ok=True)
 np.savez_compressed(p/'scan.npz',xyz=m[:,:3],dc=m[:,6:9].astype('f2'),rest=np.round(m[:,9:54]*300).clip(-127,127).astype('i1'),params=m[:,54:62].astype('f2'),A=A,c=c)
 for name in ['point_cloud.ply','images.bin','cameras.bin']:
  print(name,hashlib.sha256(Path('source',name).read_bytes()).hexdigest())
