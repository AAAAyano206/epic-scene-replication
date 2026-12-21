"""Freestanding roadwork drums knocked over by the vault. All positions in world space."""
from route import *
from scenery import Geometry
def drum():
 g=Geometry();n=16
 def ring(r0,r1,z0,z1,col):
  for j in range(n):
   a,b=np.array([j,j+1])*2*np.pi/n
   def p(r,t,z):return (r*np.cos(t),r*np.sin(t),z)
   g.quad(p(r0,a,z0),p(r0,b,z0),p(r1,b,z1),p(r1,a,z1),25,col)
 orange=(.98,.217,.031);white=(.93,.908,.83);dark=(.101,.114,.117)
 for lo,hi,c in [(-.49,-.40,dark),(-.40,-.24,orange),(-.24,-.12,white),(-.12,.05,orange),(.05,.19,white),(.19,.43,orange)]:
  r=.351 if lo<-.45 else .289
  ring(r,r-.013,lo,hi,c)
 ring(.282,.001,.43,.435,orange);ring(.34,.001,-.49,-.492,dark)
 return g.data()
def collisions(w):
 p=w['pos'];r=w['rot']
 table=[]
 for ts in (18.84,41.37,89.82,117.87,141.1,176.2,202.4,227.87,246.35,267.66):
  f=int(ts*120)
  for j in range(3):
   tick=f+j*8;offset=(-1)**j*(.44+j*.28)
   point=p[tick,2]+r[tick,2]@np.array([offset,1.96,-1.06])
   origin=point.copy();origin[2]=.49
   a=tick-162;b=tick
   delta=origin-p[a:b+1,:2]
   u=np.einsum('tni,tnij->tnj',delta,r[a:b+1,:2])
   if (np.max(abs(u[:,:,:2])-[1.4,3.18],axis=-1)<0).any():continue
   v=120*(p[tick,2]-p[tick-1,2])
   outward=np.sign(offset)
   vel=v*.935+r[tick,2]@np.array([outward*(7.5+j*.72),2.6,3.+j*.82])
   table.append((tick,origin,vel,outward))
 return table
def objects(items,tick):
 for event,x,v,direction in items:
  dt=(tick-event)/120.
  if dt < -4. or dt>5.5:continue
  u=max(0.,dt)
  first=(v[2]+np.sqrt(v[2]**2+2*9.81*.17))/9.81
  flight=min(first,u);ground=max(0,u-first)
  speed=np.linalg.norm(v[:2])
  travel=flight+min(ground,speed/13.)-6.5*min(ground,speed/13.)**2/speed
  c=x+v*travel
  centre=road(c[1]);c[0]=np.clip(c[0],centre-12.54,centre+12.54)
  angle=direction*min(1.,u/.58)*(2.5*np.pi)
  c[2]=max(.31+.18*abs(np.cos(angle)),x[2]+v[2]*flight-4.905*flight*flight+max(0,ground*2.02-4.905*ground*ground))
  j,k=np.sin(angle),np.cos(angle)
  yield c,np.array([[k,0,j],[0,1,0],[-j,0,k]])
