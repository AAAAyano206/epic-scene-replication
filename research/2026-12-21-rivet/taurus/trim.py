"""Supplement the unified steel shell with lenses, mirrors, grille and police equipment."""
from pathlib import Path
import numpy as np,os
from steel import tube,box
def vehicle(q):
 src=np.load(q/'taurus/all.npz')['mesh']
 # Longitudinal body fit differs from vertical fit. Preserve round rolling
 # radii by applying the vertical scale in both axes about each axle.
 wheels=src[:,6]>0
 src[wheels,1]=src[wheels,10]+(src[wheels,1]-src[wheels,10])*(1.067/.986)
 pieces=[]
 def fixture(c,d,m):
  box(pieces,'fixture',c,d,m,(.82,.55,0.,.78) if c[2]>.64 else (0.,0.,0.,0.))
 def bar(a,b,r,m):tube(pieces,'equipment',a,b,r,m,10)
 def lens(c,r,m,yaw):
  center=np.array(c);cs=np.cos(yaw);sn=np.sin(yaw)
  def at(u,v):
   x,y,z=np.array(r)*[np.cos(u)*np.cos(v),np.cos(u)*np.sin(v),np.sin(u)]
   return center+np.array([cs*x-sn*y,sn*x+cs*y,z])
  for i in range(9):
   a=-np.pi*.5+i*np.pi/9;b=a+np.pi/9
   for j in range(24):
    u=j*np.pi/12;v=u+np.pi/12
    pts=[at(a,u),at(a,v),at(b,v),at(b,u)]
    for tri in [[0,1,2],[0,2,3]]:
     p=[pts[k] for k in tri];n=np.cross(p[1]-p[0],p[2]-p[0]);size=np.linalg.norm(n)
     if size>1.e-10:pieces.append(np.float32([[*w,*(n/size),0,0,m,0,0,0,0,0,0,0]for w in p]))
 fixture((0,-.22,.866),(1.06,.205,.054),8)
 for h in [-1,1]:
  fixture((h*.38,-.22,.816),(.083,.085,.103),8)
  for j in range(5):fixture((h*(.111+j*.091),-.218,.91),(.087,.184,.062),11 if h==1 else 12)
  bar((h*.85,.72,.19),(h*1.026,.68,.24),.026,8)
  lens((h*1.016,.659,.26),(.115,.071,.062),0,.21*h)
  lens((h*.652,2.177,-.024),(.272,.117,.098),8,-h*.59)
  lens((h*.652,2.195,-.024),(.261,.121,.083),10,-h*.59)
  lens((h*.83,2.091,-.022),(.068,.083,.06),13,-h*.6)
  lens((h*.659,-2.266,.11),(.237,.134,.119),9,h*.51)
  lens((h*.654,-2.353,.093),(.15,.063,.028),6,h*.51)
  for y in [.04,-.90]:lens((h*.931,y,.054),(.029,.087,.021),8,0.)
 fixture((0,2.324,-.059),(.822,.048,.142),8)
 for z in [-.106,-.075,-.044,-.013]:fixture((0,2.356,z),(.786,.014,.008),6)
 fixture((0,-2.49,-.134),(.536,.022,.173),15)
 for x in [-.68,.68]:
  bar((x,-1.57,-.558),(x,-2.401,-.491),.04,6)
  bar((x,-2.41,-.491),(x,-2.43,-.491),.032,8)
 fixture((0,-.24,-.541),(1.12,2.31,.13),8)
 for y in [-1.76,-1.34,1.1,1.47]:
  bar((-.802,y,-.38),(0,y,-.528),.058,8)
  bar((.802,y,-.38),(0,y,-.528),.058,8)
 t=np.vstack(pieces).astype('f');t[:,7]=0
 return np.vstack((src,t))
