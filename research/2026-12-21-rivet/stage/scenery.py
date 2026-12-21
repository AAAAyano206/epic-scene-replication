"""Street geometry in the same metre frame as solve/world.npz. +Y is travel."""
from pathlib import Path
import numpy as np,cv2 as cv,json
D=Path(__file__).resolve().parents[1]
import os
R=D.parents[1];Q=Path(os.environ.get('RIVET_ASSETS',R/'.runtime/rivet'));T=D.parent/'2026-12-21-tandem'
REC=D.parent/'2026-12-21-recoil'
def source(n):
 return cv.imread(str((D.parent/'2026-12-21-crosshaul-recut/stills')/(n+'.png')))
def textures():
 import sys
 sys.path.insert(0,str(T/'edit'))
 from door import steel
 cap=cv.VideoCapture(str(D.parent/'2026-12-21-deadline/takes/secure.mp4'))
 door=steel(cap.read()[1]);cap.release()
 # Panel photographs from the original Crosshaul first frames.
 bank=cv.imread(str(T/'stills/bank.png'))
 decal=np.full((168,428,3),(195,196,191),np.uint8)
 cv.rectangle(decal,(6,5),(420,163),(62,62,61),5)
 cv.putText(decal,'M E T R O',(114,37),0,.88,(69,60,50),2,cv.LINE_AA)
 cv.putText(decal,'6X-270',(20,132),0,3.19,(34,37,30),7,cv.LINE_AA)

 cap=cv.VideoCapture(str(T/'takes/curb.mp4'));plate=cap.read()[1];cap.release()
 def fit(pt):
  H=cv.getPerspectiveTransform(np.float32(pt),np.float32([[0,0],[639,0],[639,639],[0,639]]))
  return cv.warpPerspective(plate,H,(640,640),borderMode=cv.BORDER_REFLECT)
 door=fit([[-38,119],[348,83],[348,565],[-38,544]])
 facade=fit([[618,242],[703,243],[703,369],[618,374]])
 arch=fit([[707,242],[749,239],[749,344],[707,351]])
 wall=fit([[793,0],[964,0],[964,133],[793,87]])
 window=fit([[1040,0],[1130,0],[1130,215],[1040,204]])

 panels=[door,source('blast')[155:569,183:589],decal,wall,
         window,source('pinch')[0:192,0:193],arch,facade,
         cv.imread(str(R/'.runtime/aftershock/dark_brick_wall_diff.jpg'))]
 atlas=np.vstack([np.hstack([cv.resize(p,(640,640),interpolation=cv.INTER_CUBIC)for p in panels[i:i+3]]) for i in [0,3,6]])
 return atlas
class Geometry:
 def __init__(self):self.geo=[]
 def quad(self,a,b,c,d,k,col=(1,1,1),uv=None):
  pos=np.array([a,b,c,d],float)
  n=np.cross(pos[1]-pos[0],pos[2]-pos[0]);n/=max(1e-8,np.linalg.norm(n))
  if uv is None:uv=[[0,1],[1,1],[1,0],[0,0]]
  self.geo.append(np.column_stack((pos,np.tile(n,(4,1)),uv,np.full(4,k),np.tile(col,(4,1))))[[0,1,2,0,2,3]])
 def box(self,x,y,z,w,l,h,k=25,col=(1,1,1),face=None):
  a,b=x-w*.5,x+w*.5;c,d=y-l*.5,y+l*.5;u,v=z-h*.5,z+h*.5
  q=self.quad
  q((a,c,u),(b,c,u),(b,c,v),(a,c,v),k if face is None else face,col)
  q((b,d,u),(a,d,u),(a,d,v),(b,d,v),k,col)
  q((b,c,u),(b,d,u),(b,d,v),(b,c,v),k,col)
  q((a,d,u),(a,c,u),(a,c,v),(a,d,v),k,col)
  q((a,c,v),(b,c,v),(b,d,v),(a,d,v),k,col)
  q((a,d,u),(b,d,u),(b,c,u),(a,c,u),k,col)
 def pipe(self,a,b,r,k,col,sides=9):
  a,b=np.array(a),np.array(b);axis=b-a;axis/=np.linalg.norm(axis)
  u=np.cross(axis,[0,0,1]if abs(axis[2])<.92 else [0,1,0]);u/=np.linalg.norm(u);v=np.cross(axis,u)
  ang=np.arange(sides+1)*2*np.pi/sides
  off=(np.cos(ang)[:,None]*u+np.sin(ang)[:,None]*v)*r
  for i in range(sides):self.quad(a+off[i],a+off[i+1],b+off[i+1],b+off[i],k,col)
 def data(self):return np.vstack(self.geo).astype('f')
def vault():
 g=Geometry()
 g.box(0,0,.055,3.34,3.34,2.96,31,face=30)
 g.box(0,0,-1.472,3.4,3.4,.156,34,(.28,.28,.28))
 for s in [-1,1]:
  g.box(s*1.65,0,1.54,.052,3.34,.018,34,(.27,.28,.29))
  g.box(s*1.665,0,.02,.017,3.35,.042,34,(.21,.21,.23))
  g.box(s*1.668,-1.66,.04,.028,.038,2.98,34,(.19,.2,.2))
  for y in [-1.37,0,1.37]:g.box(s*1.545,y,1.542,.11,.22,.022,34,(.32,.31,.28))
  for y in [-1.62,1.62]:
   for z in np.arange(-1.3,1.51,.37):g.box(s*1.676,y,z,.026,.045,.045,34,(.23,.22,.2))
 return g.data()
def street():
 g=Geometry();b=g.box;p=g.pipe
 rng=np.random.default_rng(3620)
 for s in [-1,1]:
  for y in range(-110,255,10):
   b(13.13*s,y,.155,.28,9.98,.31,26,(.64,.62,.57))
   b(15.28*s,y,.086,4.1,9.99,.42,26,(.57,.56,.54))
   b(s*13.3,y,.57,.37,9.994,.61,26,(.62,.61,.57))
   b(s*13.26,y,.89,.44,9.995,.05,25,(.76,.75,.72))
   b(13.06*s,y,.71,.024,.48,.085,25,(.92,.68,.33))
  y=-87.
  while y<275:
   w=rng.uniform(15,42);h=rng.uniform(22,87);x=18+rng.uniform(.3,8)
   k=int(rng.integers(0,4))
   c=rng.uniform(.75,1.12)
   b(s*(x+10),y+w*.5,h*.5,20,w-.14,h,40+k,(c,c,c))
   b(s*(x+10),y+w*.5,3.2,20.6,w-.08,6.4,44,(.76,.77,.77))
   b(s*x,y+w*.5,6.56,1.3,w,.28,25,(.39,.4,.42))
   for j in np.arange(.1,w,5.1):
    b(s*(x-.5),y+j,3.2,.8,.42,6.4,26,(.53,.52,.5))
   y+=w+rng.choice([.2,1.,3.,9.])
  for y in range(-84,180,19):
   x=s*13.77
   p((x,y,.1),(x,y,8.74),.069,25,(.24,.24,.24))
   p((x,y,8.72),(x-s*1.48,y,9.1),.057,25,(.25,.25,.24))
   b(x-s*1.73,y,9.1,.85,.29,.115,25,(.26,.27,.29))
   if s>0 and y%3==0:
    b(x-.11,y,3.13,.69,.07,.92,25,(.17,.31,.31))
    for dz in [3.36,3.19,3.02]:b(x-.11,y-.043,dz,.46,.018,.054,25,(.87,.88,.86))
  # The strip along the high-level tracks is in shade. Edge fixtures
  # and the lower rails stay in the same fixed coordinate system.
  for j,y in enumerate(range(-96,216,7)):
   x=13.82*s
   b(x,y,1,.11,.11,1.46,25,(.14,.14,.135))
   for z in [1.22,1.53]:b(x,y,z,.052,7.02,.057,25,(.28,.27,.25))
   if j%4==0:
    b(x,y,2.12,.1,.1,2.3,25,(.14,.15,.15))
    b(x,y,3.,.71,.1,.64,25,(.26,.36,.34))
    for z in [3.18,3.,2.88]:b(x,y-.065,z,.44,.025,.048,25,(.73,.77,.67))
 for y in range(-100,236,14):
  x=-13.9
  b(x,y,4.4,1.42,1.46,8.7,27,(.54,.51,.45))
  b(x,y,7.86,4.8,1.69,.94,27,(.47,.46,.43))
  b(x,y,7.15,2.89,1.5,.55,26,(.44,.43,.41))
  b(x,y,8.43,7.95,.46,.51,25,(.13,.18,.15))
  for u in [-3.72,-1.41,1.27,3.71]:
   b(x+u,y,9.03,.28,14.,1.18,28,(.14,.27,.22))
   b(x+u,y,8.49,.47,14.,.11,25,(.08,.13,.12))
  for a in range(7):
   b(x+3.89,y-6+2*a,9.11,.12,.105,1.23,25,(.14,.24,.201))
  for xx in [-2.8,-.68,1.52,2.88]:
   b(x+xx,y,9.21,.19,14.,.26,25,(.13,.16,.145))
   for dy in [1.5,5.2,-3.7]:
    b(x+xx,y+dy,8.94,1.75,.1,.18,25,(.16,.24,.203))
  for xx in [.83,-.83]:
   b(x+xx,y-.5,3.9,.096,.074,7.6,25,(.22,.19,.15))
  b(x,y,9.74,8,14,.45,26,(.53,.52,.48))
  b(x+3.94,y,10.19,.19,14,.72,26,(.6,.59,.55))
  for z in [10.79,11.22]:b(x+3.9,y,z,.058,14,.055,25,(.25,.26,.25))
  for j in range(7):b(x+3.9,y-6+2*j,10.93,.05,.061,.81,25,(.22,.24,.2))
 meta=json.loads((REC/'solve/report.json').read_text())
 if meta.get('curb'):
  trip=meta['curb'];x=trip['inner_face_x_m'];h=trip['top_z_m']
  lo,hi=trip.get('y_range_m',[-36.,84.])
  for y in np.arange(lo,hi,3.2):
   d=min(hi-y,3.2)
   b(x+.183,y+d/2,h*.5,.366,d-.008,h,26,(.54,.54,.52))
   b(x+.183,y+d/2,h-.023,.372,d-.009,.047,26,(.76,.76,.72))
   b(x+.374,y+.32,h*.71,.019,.31,.061,25,(.91,.65,.12))
 # Far bank behind the road crest, beyond the longest trajectory.
 for j in range(-7,8):
  h=30.+14.*np.sin(j*13.3)+19.*np.cos(1.7*j)
  b(18*j,234.+5.*np.sin(j*1.41),.5*h,17.9,12.,h,46,(.91,.94,.97))
 # Suspended spans at the river end of the district
 for y in [140,204,268]:
  for s in [-1,1]:
   b(12.85*s,y,15,1.85,2.4,30,26,(.69,.71,.73))
   b(12.2*s,y,14,.23,2.44,28,25,(.53,.56,.57))
  for z in [23,28.65]:b(0,y,z,26,1.75,1.64,26,(.58,.61,.62))
 return g.data()
