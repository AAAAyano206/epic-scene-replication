"""Integrate one vertical degree of freedom after the roof has taken the first impact."""
from pathlib import Path
import json,os,sys,importlib.util
import numpy as np
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
data=np.loadtxt(HERE.parent/'suspension/height.tsv',skiprows=1)
assert np.all(data[:,0]==np.arange(165,480))
frames,z,gap=data[:,0],data[:,2],data[:,3]
# Keep the existing compliant contact under 4 mm. At larger distances infer the
# unprojected height from the smooth positive part s=.5*(x+sqrt(x^2+.006^2)).
s=gap-.001
floor=z-np.maximum(0,s-.000009/np.maximum(.000001,s))
start=230-165
dt=1/480
out=z.copy()
p=z[start];v=(p-z[start-1])*120.
samples=[]
prev=floor[start]
for i in range(start+1,len(z)):
 for j in range(1,5):
  ground=floor[i-1]+(floor[i]-floor[i-1])*j*.25
  speed=(ground-prev)/dt
  v-=9.81*dt
  p+=v*dt
  impulse=0.
  if p<=ground:
   rel=max(0.,speed-v)
   restitution=.085 if rel>.4 else 0.
   impulse=1510*(1+restitution)*rel
   v+=impulse/1510
   p=ground
  samples.append(((frames[i]-1+j*.25)/120,p,v,ground,impulse))
  prev=ground
 out[i]=p
delta=np.zeros(480)
delta[165:]=out-z
assert abs(delta).max()<.1 and np.all(delta[:231]==0)
np.savetxt(HERE/'solve.tsv',samples,delimiter='\t',fmt='%.8f',header='time_s\tcentre_z_m\tvelocity_m_s\tsupport_z_m\timpulse_ns',comments='')
np.savetxt(HERE/'dz.tsv',np.c_[np.arange(480),delta],delimiter='\t',fmt=['%d','%.9f'],header='frame\tdelta_z_m',comments='')
print('change',delta.min(),delta.max(),'post-release peak gap',max((out-floor)[start:]),flush=True)
if '--solve' in sys.argv:sys.exit()
spec=importlib.util.spec_from_file_location('coupling',HERE.parent/'suspension/render.py')
coupling=importlib.util.module_from_spec(spec)
spec.loader.exec_module(coupling)
r=coupling.base_render
r.PUBLIC=HERE
r.OUT_120=HERE/'settle-120.mp4'
r.OUT_24=HERE/'settle.mp4'
def view():
 root=coupling.prepare_project_view()
 os.environ.update(RIVET_ASSETS=str(r.RUNTIME/'assets-root'),TAURUS='1',BUCKLE='1')
 sys.path.insert(0,str(r.SOURCE_STAGE))
 import project
 project.D=root
 import production
 from route import HIT
 init=production.init
 def corrected(*args,**kw):
  world,scene=init(*args,**kw)
  old=world['pos'][HIT:HIT+480,3,2]
  assert np.allclose(old[165:],z,atol=1e-6)
  old+=delta
  return world,scene
 production.init=corrected
 return root
r.prepare_project_view=view
result=r.render()
result['sha256']={k.replace('locked','settle'):v for k,v in result['sha256'].items()}
result['schema']='silverprint-vertical-contact'
(HERE/'render.json').write_text(json.dumps(result,indent=2)+'\n')
