"""Final static candidates. Vehicle-local adjustments, sun-direction shadow, no screen retouch."""
from physical import *
import physical as base
def assembly(s):
 n=complete(s)
 # Front vector is +X and camera right is +Y in the front view.
 plates=s.parts[n:]==5
 tail=s.xyz[n:]
 for sign,cy in [(1,.026),(-1,-.034)]:
  q=plates&(sign*tail[:,0]>0)
  tail[q,1]=2*cy-tail[q,1]
  tail[q,2]-=.003
 s.dc[n:][plates]*=1.16
 tyres=s.parts[n:]==2
 # Align fitted rim centres to the shoulder; leave tread flattening fixed.
 x,y,z=s.xyz[:n].T
 xf=t.where(x>0,1.738,-1.845);zf=t.where(x>0,-.555,-.534)
 r=t.hypot(x-xf,z-zf)
 q=(r<.415)&(y.abs()>.785)
 coef=t.where(q,.913,1.)
 x[q]=xf[q]+(x[q]-xf[q])*coef[q]
 z[q]=-.524+(z[q]-zf[q])*coef[q]
 s.cov[:n][q]*=.913**2
 s.op[:n][q]*=1-((r[q]-.323)/.052).clamp(0,1)
 # Outside tyre walls have a slight bulge near the contact patch.
 tail[tyres,0]+=t.where(tail[tyres,0]>0,.028,-.007)
 tail[tyres,1]+=.018*tail[tyres,1].sign()
 # Pressure-dependent envelope here is a geometric prior, not a measured load.
 # Near-black detached blobs below door sills are rejected in vehicle coordinates.
 low=(z<-.53)&(y.abs()<.8)&(x.abs()<2.52)
 s.op[:n][low]=0
 return n
def stage(p,C,R,K,h,w):
 fx,fy,u,v=K
 y,x=t.meshgrid(t.arange(h,device='cuda'),t.arange(w,device='cuda'),indexing='ij')
 ray=t.stack([(x+.5-u)/fx,(y+.5-v)/fy,t.ones_like(x)],-1)@R
 ground=C+ray*((C[2]+.936)/(-ray[:,:,2:]).clamp_min(.0001))
 x,y,z=ground.unbind(-1)
 plane=t.stack([x+.35,y+.17,t.full_like(z,-1.86)],-1)
 f=((-ray[:,:,2:]-.086)/.089).clamp(0,1);f=f*f*(3-2*f)
 bg=lights(p,unit(plane)*f+unit(ray)*(1-f))
 soft=t.exp(-((x/3.02)**6+(y/1.30)**6))
 body=t.exp(-((x/2.81)**8+(y/1.1)**8))
 wheel=t.exp(-((((x+.054).abs()-1.792)/.33)**2+((y.abs()-1.015)/.195)**2))
 ao=(1-.54*body)*(1-.38*soft)*(1-.86*wheel)
 if lighting in ['sun','mall']:
  # Dominant source picked in the latlong image, fitted shadow envelopes at three heights.
  az=(.64-4903/8192)*math.tau;alt=(.5-1610/4096)*math.pi
  shade=t.zeros_like(x)
  for height,rx,ry,shift in [(.51,2.75,1.04,0),(1.12,2.39,1.01,.03),(1.63,1.26,.92,-.29)]:
   d=height/math.tan(alt)
   dist=(((x-shift+d*math.cos(az))/rx)**6+((y+d*math.sin(az))/ry)**6).clamp_min(1.e-6)**(1/6)
   shade=t.maximum(shade,t.sigmoid((1-dist)*18))
  ao*=1-.29*shade
 return bg*ao[:,:,None]
if __name__=='__main__':
 tag,lighting=sys.argv[1:3]
 base.complete=assembly;base.lot=stage
 base.shoot(tag,lighting,[-43,-136,23,68,113,161] if 'spare' in sys.argv else YAW)
