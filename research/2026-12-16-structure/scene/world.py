"""One world and one set of solved material points seen from a choice of cameras."""
import sys,os,numpy as np
from pathlib import Path
from functools import lru_cache
from scipy.spatial.transform import Rotation
from fieldmap import read,bind,sample
sys.path.insert(0,str(Path(__file__).resolve().parents[2]/'2026-12-16-impact/geometry'))
import impact_scene as kit
from field import camera,rigid,K0
sol=read(os.getenv('LOADCASE','rollover'))
# Local asset right, forward, up -> projection scene front, down, image right. Reflect to match screen-left landing.
M=np.array([[0,0,1],[1,0,0],[0,-1,0]],'f')
ground=kit.GROUND_Y
@lru_cache(None)
def vehicle():
 from surface import points
 xyz,col,normal=points()
 b=kit._rows(xyz@M,(.013,.013,.013),col,.976)
 return b,xyz,bind(xyz,sol['v']),normal,col
@lru_cache(None)
def pier():
 rng=np.random.default_rng(790);a=[]
 def box(c,s,k,rgb):a.append(kit._box(c,s,k,rgb))
 # Lamps, crane, water-streaked tarmac and freight bays have fixed surveyed positions.
 x,z=np.meshgrid(np.arange(-56,62,.31),np.arange(-7.5,8,.31))
 a.append(kit._rows(np.c_[x.ravel(),np.full(x.size,ground),z.ravel()],(.24,.018,.24),(.092,.109,.125),.995))
 a.append(kit._rows(np.c_[rng.uniform(-23,44,4700),np.full(4700,ground-.025),rng.uniform(-4,8,4700)],(.25,.007,.042),(.28,.31,.37),rng.uniform(.08,.26,4700)))
 for t in np.arange(-38,56,4):
  box((t,ground-.016,-2.38),(1.57,.015,.14),.105,(.86,.89,.86))
  box((t,ground-.34,2.65),(3.97,.68,.42),.13,(.73,.53,.21))
 for t in np.arange(-39,51,6.2):
  box((t,ground-1.27,7.1),(6.,2.54,2.14),.26,(.11,.25,.34))
  for j in np.arange(t-2.88,t+2.9,.32):
   box((j,ground-1.27,6.),(.05,2.47,.04),.19,(.2,.38,.45))
  box((t,ground-2.7,4.2),(.08,5.4,.08),.15,(.23,.26,.27))
  a.append(kit._rows([(t,ground-5.44,4.2)],(.32,.09,.13),(.98,.84,.6)))
 for t in (-12,-5):box((t,-3.6,5.3),(.44,10.6,.54),.2,(.58,.23,.12))
 box((-8.5,-8.87,5.3),(13.6,.56,.62),.24,(.59,.24,.14))
 y,z=np.meshgrid(np.arange(-28,4,.8),np.arange(-55,35,.8))
 a.append(kit._rows(np.c_[np.full(y.size,-39.),y.ravel(),z.ravel()],(.1,.63,.63),(.58,.685,.74),.995))
 return np.vstack(a).astype('f')
def _state(i):
 return dict(body_center=sol['center'][i].tolist(),rotation_rows=sol['r'][i].tolist(),
   max_local_displacement=float(np.linalg.norm(sol['delta'][i],axis=1).max()),failed=int((~sol['active'][i]).sum()),
   peak_contact_n=float(sol['force'][i].max()),peak_abs_plastic_strain=float(abs(sol['strain'][i]).max()))
@lru_cache(4)
def project(i):
 b,pts,weights,norm,col=vehicle();r=sol['r'][i];c=sol['center'][i]
 t=b.copy()
 normal=norm@r
 level=.55+.52*np.clip(normal @ np.array([.16,-.23,.95]),0,1)
 spec=np.power(np.clip(normal @ np.array([.08,.64,.76]),0,1),10.)*.24
 t[:,11:14]=kit._rgb(np.clip(col*level[:,None]+spec[:,None],0,1))
 t[:,:3]+=sample(sol['delta'][i],weights)@M
 q=Rotation.from_matrix((M.T@r@M).T).as_quat(scalar_first=True).astype('f')
 body=rigid(t,c@M+[0,ground,0],q,np.zeros(3,'f'))
 return body
def view(i):
 c=sol['center'][i]@M+[0,ground,0]
 # A dolly follows only the longitudinal centre. The horizon is level.
 front=os.getenv('LENS','front')=='front'
 eye=[c[0]+10.7,-.84,c[2]+2.1] if front else [c[0]+6.4,-2.12,-9.3]
 cam=camera(1344,756,eye=eye,aim=[c[0],.61,c[2]],zoom=2.1 if front else 1.95,principal=(836,470))
 cam[16]=3.2
 return cam
def scene(i):
 assert 0<=i<144
 prev=max(0,i-1);env=pier();b=project(i)
 return 'quay',view(i),1344,756,np.vstack([env,b]),np.vstack([env[:,:3],project(prev)[:,:3]]).astype('f'),view(prev),i==0
