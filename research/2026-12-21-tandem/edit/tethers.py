"""Two tow eyes on independent tension-only chains. Camera on load, +z down road, +y up.
Relative acceleration includes braking of the loaded sled. This pass follows the H3 trucks,
it does not solve the trucks or the airborne police car.
"""
from sequence import *
import numpy as np,cv2 as cv
def unity(x):return x/max(1.e-6,np.linalg.norm(x))
def draw(p,a,b,color,r=1):
 cv.line(p,tuple(np.rint(a*16).astype(int)),tuple(np.rint(b*16).astype(int)),color,r,cv.LINE_AA,4)
def sample(knots,ix):
 f,*fields=np.array(knots,float).T
 return np.array([np.interp(ix,f,d)for d in fields])
def state(cfg,n):
 focal,H,cy,cx=cfg['camera']
 trigger=cfg['release']
 def truck(side,i):
  x,y=sample(cfg['mounts'][side],i)
  z=focal*(H-cfg['hitch_height'])/(y-cy)
  return np.array([(x-cx)*z/focal,cfg['hitch_height'],z])
 def project(x):
  scale=focal/np.maximum(.15,x[:,2])
  return np.column_stack([cx+x[:,0]*scale,cy+(H-x[:,1])*scale])
 def chain(side):
  sign=2*side-1
  base=np.array(cfg['root'][side],float)
  m=28;t=np.linspace(0,1,m+1)
  # The falling iron connector has more inertia than a single cable segment.
  mass=np.ones(m+1);mass[0]=0;mass[-1]=.34
  steps=10;dt=1/(24*steps);out=[];hit=-1
  for i in range(n):
   if i<=trigger:
    p=base[None,:]*(1-t[:,None])+truck(side,i)*t[:,None]
    p[:,1]-=(.057+.011*np.sin(.57*i+side))*4*t*(1-t)
    p[:,0]+=sign*.007*np.sin(13*t-.65*i)*np.sin(t*np.pi)
    rest=np.linalg.norm(np.diff(p,axis=0),axis=1)*1.001
    velocity=np.zeros_like(p);velocity[:,0]=np.sin(t*1.5)*(-sign)*.18
    velocity[:,2]=-.35*t;velocity[:,1]=-.12*t
   else:
    for j in range(steps):
     old=p.copy();tm=(i-trigger-1)*steps*dt+j*dt
     velocity[1:,1]-=9.81*dt
     velocity[1:,2]+=dt*(4.2 if tm<3.5 else 0)
     velocity[1:]*=.9993
     p+=velocity*dt
     floor=np.full(m+1,.022);floor[-1]=.029
     for _ in range(9):
      # Project each of two disjoint sets of distance inequalities, leaving slack unconstrained.
      for k in (0,1):
       a=slice(k,m,2);b=slice(k+1,m+1,2)
       v=p[b]-p[a];length=np.linalg.norm(v,axis=1)
       fix=v*(np.maximum(0,1-rest[a]/np.maximum(length,1e-9))/(mass[a]+mass[b]))[:,None]
       p[a]+=mass[a,None]*fix;p[b]-=mass[b,None]*fix
      p[:,1]=np.maximum(floor,p[:,1])
     ground=p[:,1]<=floor+1e-5
     if ground[-1] and hit<0:hit=i
     fall=velocity[:,1].copy()
     velocity=(p-old)/dt
     velocity[ground,1]=np.where(fall[ground]<-.55,-.24*fall[ground],0.)
     velocity[ground,2]=np.maximum(-max(0,15-4.2*tm),velocity[ground,2]-dt*4.21)
     velocity[ground,0]*=.98;velocity[0]=0
   floorpts=p.copy();floorpts[:,1]=0
   out.append(dict(xyz=p.copy(),xy=project(p),shadow=project(floorpts),scale=focal/p[:,2],contact=hit,cam=cfg['camera']))
  return out
 return [chain(0),chain(1)]
def cable(p,s,i,idx,trigger):
 pts=s['xy'];sp=s['shadow'];k=s['scale'];z=s['xyz']
 # Suppress distant shadow while the cable is high, sharpen at contact.
 tmp=p.copy()
 for j in range(len(k)-1):
  draw(tmp,sp[j],sp[j+1],(20,19,17),max(1,round(k[j]*.049)))
 cv.circle(tmp,tuple(sp[-1].round().astype(int)),max(2,round(.102*k[-1])),(23,22,22),-1,cv.LINE_AA)
 tmp=cv.GaussianBlur(tmp,(5,5),1.35)
 # Only darken pixels close to the shadow of the wire.
 mask=np.zeros(p.shape[:2],np.uint8)
 cv.polylines(mask,[sp.round().astype('i')],False,255,13,cv.LINE_AA)
 cv.circle(mask,tuple(sp[-1].round().astype(int)),round(.15*k[-1]),255,-1,cv.LINE_AA)
 a=(cv.GaussianBlur(mask,(9,9),2).astype('f')/255)[:,:,None]*(.23 if s['contact']<0 else .43)
 p[:]=np.clip(p+(tmp.astype('f')-p)*a,0,255).astype('uint8')
 for j in range(len(k)-2,-1,-1):
  v=unity(pts[j+1]-pts[j]);w=np.array([v[1],-v[0]])
  if w[1]>0:w=-w
  r=max(1.1,.022*k[j]);aa,bb=pts[j],pts[j+1]
  draw(p,aa,bb,(34,32,30),max(2,round(2*r)))
  draw(p,aa+w*r*.22,bb+w*r*.22,(97,93,87),max(1,round(1.18*r)))
  draw(p,aa+w*r*.56,bb+w*r*.56,(172,168,157),max(1,round(.34*r)))
  length=np.linalg.norm(bb-aa)
  for step in np.arange(0,length,max(3,r*1.5)):
   c=aa+step*v
   draw(p,c+w*.83*r-v*.25*r,c-w*.68*r+v*.25*r,(58,54,50),1)
 # The eye is vertical on the truck and settles flat on the asphalt.
 # Draw the foreshortened edge around its actual centre instead of a fixed screen ellipse.
 focal,H,cy,cx=s['cam']
 def project(q):
  f=focal/q[:,2]
  return np.column_stack([cx+f*q[:,0],cy+f*(H-q[:,1])])
 pos=pts[-1];r=max(4.,k[-1]*.098)
 axis=unity(z[-1]-z[-2])
 normal=unity(np.cross([0,1.,0],axis))
 up=np.cross(axis,normal)
 phase=min(1,max(0,(i-trigger-1)/7))
 phase=phase*phase*(3-2*phase)
 theta=(.21+.045*np.sin(i*.36+idx))*(1-phase)+phase*1.56
 v=np.cos(theta)*up+np.sin(theta)*normal*(2*idx-1)
 # Allow the crimp to swing sideways on release.
 angle=(.41+.17*np.sin(.75*i))*(1-phase)*(2*idx-1)
 along=axis*np.cos(angle)+normal*np.sin(angle)
 arc=np.linspace(0,2*np.pi,33)
 ring3=z[-1]+.104*np.cos(arc)[:,None]*along+.087*np.sin(arc)[:,None]*v
 ring=project(ring3)
 if phase>.82:
  shadow=ring3.copy();shadow[:,1]=0
  cv.polylines(p,[np.rint(project(shadow)).astype('i')],True,(43,41,40),max(3,round(.74*r)),cv.LINE_AA)
 shade=.71+.29*phase
 def steel(values):return tuple(round(b*shade) for b in values)
 draw(p,pts[-2],pos,steel((65,63,60)),max(3,round(r*.58)))
 for j in range(32):
  draw(p,ring[j],ring[j+1],(31,29,26),max(3,round(r*.59)))
 for j in range(32):
  lum=round(110+36*np.cos(arc[j]+1.1))
  draw(p,ring[j]-.6,ring[j+1]-.6,steel((lum+3,lum,lum-9)),max(1,round(r*.28)))
 for j in range(20,26):
  draw(p,ring[j]-1,ring[j+1]-1,steel((209,206,196)))
 pin=project(z[-1]+np.array([-.78,.78])[:,None]*.11*v)
 if i<=trigger:
  draw(p,*pin,(30,29,26),max(3,round(.44*r)))
  draw(p,*pin,(110,103,97),1)
 age=i-s['contact']
 if s['contact']>0 and 0<=age<15 and z[-1,1]<.096:
  rng=np.random.default_rng(52000+100*i+idx)
  for j in range(int(7*(1-age/15))):
   start=sp[-1]+rng.normal([0,0],[r*.74,1.3])
   end=start+rng.normal([(idx*2-1)*6,3],[6,4])
   draw(p,start,end,(52,int(rng.integers(129,233)),255))
def apply(p,cache,i,cfg):
 for idx,side in enumerate(cache):cable(p,side[i],i,idx,cfg['release'])
 return p
