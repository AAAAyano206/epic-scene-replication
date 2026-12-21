"""Continuous docklands corridor. Every fixture is stationary in the same world."""
from route import *
from scenery import Geometry
from functools import lru_cache
def block(j):
 g=Geometry();b=g.box;p=g.pipe
 a=128*j;rng=np.random.default_rng(10761+j)
 r=rng.uniform
 river=a>=128
 viaduct=(-3150<a<-1520 or -480<a<128)
 for s in [-1,1]:
  for k in range(16):
   y=a+8*k+4
   b(13.21*s,y,.15,.4,7.99,.3,26,(.58,.56,.51))
   b(15.82*s,y,.07,4.86,8.,.38,26,(.46,.45,.433))
   if viaduct or river:
    b(s*13.34,y,.57,.44,7.99,.58,26,(.58,.54,.485))
    b(s*13.24,y,.88,.55,7.99,.066,25,(.7,.69,.67))
    for z in (1.14,1.44):b(s*13.34,y,z,.066,8.02,.072,28,(.33,.36,.34))
    for dy in (-2,2):b(s*13.34,y+dy,1.18,.10,.12,.62,28,(.17,.20,.193))
   elif k%4:
    for u in [-2.,2.]:
     b(s*13.56,y+u,.65,.086,.086,.85,25,(.093,.107,.116))
     b(s*13.56,y+u,1.04,.093,.093,.078,25,(.89,.724,.28))
   if k%4==2:
    x=s*13.84
    p((x,y,.16),(x,y,8.72),.077,25,(.23,.21,.19))
    p((x,y,8.72),(x-s*2.38,y,9.2),.065,25,(.21,.21,.23))
    b(x-s*2.54,y,9.19,1.34,.47,.17,25,(.35,.33,.27))
    b(x,y,3.9,.95,.11,1.16,25,(.12,.28,.32))
    for dz in [3.62,3.91,4.08]:b(x,y-.067,dz,.73,.02,.07,25,(.89,.83,.74))
   if viaduct and s<0 and k%2==1:
    x=-14.8
    b(x,y-4,4.53,1.9,1.59,9.,27,(.54,.51,.45))
    for z,width in [(7.7,3.5),(8.2,5.75),(8.75,7.91)]:
     b(x,y-4,z,width,1.87,.57,26,(.46,.47,.43))
    for xx in [-3.74,-1.83,1.69,3.75]:
     b(x+xx,y-4,9.4,.28,16,1.24,28,(.14,.255,.22))
     b(x+xx,y-4,8.8,.51,16,.117,25,(.13,.16,.14))
    b(x,y-4,10.12,8.25,16,.43,26,(.64,.63,.58))
    b(x+3.95,y-4,10.69,.28,16,.94,26,(.55,.53,.48))
   if river and k==1:
    x=s*13.69
    b(x,y,14,1.86,2.5,28,27,(.78,.75,.69))
    for dy in range(6,62,7):
     for sign in (-1.,1.):
      p((x,y,25.7),(x,y+sign*dy,.62),.073,25,(.62,.615,.61))
    if s>0:
     for z in (21,26.6):b(0,y,z,28,2.,1.95,26,(.68,.67,.64))
  if a< -5300 or (-4050<a< -3300):
   paints=[(.57,.20,.12),(.25,.365,.41),(.14,.34,.28),(.86,.75,.57),(.58,.47,.38)]
   for u in range(10):
    y=a+12.8*u+6.4
    for level in range(rng.integers(1,4)):
     x=s*18.5;z=1.58+2.64*level
     base=paints[rng.integers(0,len(paints))]
     b(x,y,z,2.52,12.34,2.57,25,base)
     for dy in np.arange(-5.9,6.,.46):b(x-s*1.29,y+dy,z,.074,.162,2.41,25,tuple(.78*q for q in base))
     for dz in (-1.21,1.21):b(x-s*1.27,y,z+dz,.131,12.32,.08,25,(.195,.19,.18))
     b(x-1.34*s,y-4.83,z+.43,.037,1.63,.5,25,(.84,.76,.572))
   if j%3==0:
    x=s*24.;y=a+71
    for z in [22,25]:
     b(x-s*6,y,z,35.,2.4,.48,25,(.52,.215,.089))
    for h in [-5,5]:b(x+h,y,12.5,.94,1.45,25.,25,(.72,.29,.095))
    for k in range(14):p((x-s*(k*2-7),y,22.),(x-s*(k*2-5),y,25.),.108,25,(.69,.25,.083))
  if not river:
   for l in range(4):
    y=a+32*l+16;dep=r(18.,22.4)
    x=s*dep
    h=r(11,36) if a<-4550 else r(18,72)
    tint=r(.81,1.07);w=r(24,31.98)
    b(x+s*9.,y,h*.5,18,w,h,40+int(r(0,4)),(tint,tint,tint))
    b(x-s*.24,y,3.12,1.01,w,6.24,44,(.72,.74,.73))
    b(x-s*.41,y,6.45,1.21,w,.48,26,(.67,.68,.66))
    for z in np.arange(8,h,4.6):
     b(x-s*.17,y,z,.36,w,.16,26,(.51,.53,.54))
    for v in np.linspace(-w*.49,w*.49,6):
     b(x-s*.8,y+v,3.1,.38,.49,6.2,26,(.49,.48,.45))
    if r()<.71:
     colour=[(.11,.24,.18),(.48,.116,.056),(.25,.27,.29),(.42,.31,.159)][int(r(0,4))]
     b(x-s*1.34,y,4.36,2.61,w-.7,.45,25,colour)
     for u in range(5):b(x-s*2.67,y-9+4*u,4.34,.03,2.4,.073,25,(.84,.81,.73))
    if l==0:
     for u in range(3):
      x=s*(dep+r(17.,61.));h=r(25,112)
      b(x,y+u*26.,h*.5,15.,18.,h,41,(.86,.88,.91))
  if river:
   for c in range(2):
    h=r(14.,60.);b(s*r(72.,126.),a+c*64+32,h*.5,31.,51.,h,40,(.92,.9,.85))
 if j==0:
  trip=json.loads((Q/'report.json').read_text())['curb'];x=trip['inner_face_x_m'];h=trip['top_z_m'];lo,hi=trip['y_range_m']
  for y in np.arange(lo,hi,3.2):
   d=min(hi-y,3.2)
   b(x+.183,y+d/2,h*.5,.366,d-.008,h,26,(.54,.54,.52))
   b(x+.183,y+d/2,h-.023,.372,d-.009,.047,26,(.76,.76,.72))
 if j%4==1 and not river:
  y=a+67
  for sign in (-1,1):b(13.63*sign,y,4,.41,.42,8.04,25,(.22,.215,.19))

  for x in [-12.38,12.38]:
   b(x,y,7.26,2.88,.31,1.71,25,(.065,.21,.235))
   for v in (6.97,7.26,7.59):b(x,y-.19,v,2.06,.05,.082,25,(.82,.85,.79))
 z=g.data();z[:,0]+=road(z[:,1]);return z
def traffic(w,i):
 # Absolute positions avoid teleporting cars between an establishing view and a close-up.
 t=i/120;mid=w['pos'][i,2,1];out=[]
 if t>264:return out
 for side,space,speed in [(-1,104,-12.),(1,142,11.65)]:
  n=round((mid-t*speed)/space)
  for q in range(n-2,n+3):
   y=q*space+speed*t
   if abs(y-mid)>120 or y> -115:continue
   yaw=np.arctan(road(y+.5)-road(y-.5))+(np.pi if side<0 else 0)
   x=side*(10.7+.15*np.sin(q*7.11+t*.94))+road(y)
   asset=(q+int(side))%3
   out.append((asset,np.array([x,y,0.]),turn(yaw),abs(speed)*t/[.352,.305,.335][asset]))
 return out
