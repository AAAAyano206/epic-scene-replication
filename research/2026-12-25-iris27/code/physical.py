"""Rework after the R31 stress tests. Re-use the same scan, never edit finished frames."""
from rebuild import *
import scene,render as pipe
def complete(s):
 orig={k:getattr(s,k) for k in ['sc','op','xyz','dc','parts','plate','normal','cov','sh']}
 l=amend(s);spares={k:getattr(s,k)[l:]for k in orig if k not in ['sc','sh']}
 x,y,z=orig['xyz'].T
 # Every large, low-opacity primitive on smooth bodywork must be retained.
 rad=t.hypot((x+.064).abs()-1.774,z+.524)
 valid=(z>-.588)|((y.abs()>.77)&(rad<.403)&(z>-.909))
 side=(y.abs()>.54)&(x.abs()<2.65)&(z<.72)
 ids=t.where(valid&~((y<0)&side))[0];copy=t.where(valid&side&(y>0))[0]
 both=t.cat([ids,copy]);fl=T([1,-1,1])
 for k,v in orig.items():setattr(s,k,v[both].clone())
 s.xyz[len(ids):]*=fl;s.normal[len(ids):]*=fl
 s.cov[len(ids):]*=fl[None,None,:]*fl[None,:,None]
 x,y,z=s.xyz.T
 cap=t.where(z<-.477,.035,t.where(z<-.368,.075,1.2))
 s.cov*=((cap/s.sc.amax(1)).clamp_max(1)**2)[:,None,None]
 n=len(both)
 for k,v in spares.items():setattr(s,k,t.cat([getattr(s,k),v]))
 # Two synthetic test plates at fixed positions in the vehicle coordinate frame.
 for front in [True,False]:
  sg=1 if front else -1
  vv,uu=t.meshgrid(t.linspace(-.098,.098,48,device='cuda'),t.linspace(-.338,.338,162,device='cuda'),indexing='ij')
  v=vv.reshape(-1);u=uu.reshape(-1)
  X=3.007 if front else -2.891
  p=t.stack([t.full_like(u,X)-.16*v,(.026 if front else -.034)-u*sg,v+(-.419 if front else .105)],1)
  c=t.ones_like(u)*(.63 if front else .50)+.34*v
  c[(v.abs()>.083)|(u.abs()>.324)]=.072
  c[(v.abs()>.093)|(u.abs()>.333)]=.19
  c[((u.abs()-.29).square()+v.square())<.00009]=.13
  glyphs={'I':[7,2,2,2,7],'R':[6,5,6,5,5],'S':[7,4,7,1,7],'2':[7,1,7,4,7],'7':[7,1,2,2,2]}
  for j,ch in enumerate('IRIS27'):
   for i,row in enumerate(glyphs[ch]):
    for col in range(3):
     if row&(4>>col):
      du=(j-2.5)*.069+(col-1)*.016+(-.009 if j<4 else .009)
      c[((u-du).abs()<.0084)&((v-(2-i)*.019).abs()<.010)]=.11
  count=len(c)
  extra=dict(xyz=p,dc=c[:,None]*T([1,.99,.93]),normal=T([sg,0,.16*sg]).expand(count,-1),op=t.ones_like(c)*.98,cov=t.diag(T([.001,.0037,.0037])**2).expand(count,3,3),parts=t.full((count,),5,dtype=t.long,device='cuda'),plate=t.zeros_like(c,dtype=t.bool))
  for k,a in extra.items():setattr(s,k,t.cat([getattr(s,k),a]))
 print('measured, mirrored, tyres, plate',len(ids),len(copy),len(spares['dc']),len(s.xyz)-n-len(spares['dc']))
 return n
def lights(p,d):
 x,y,z=d.unbind(-1)
 # Increasing azimuth runs left in the captured latlong map.
 a=(.64-t.atan2(y,x)/(math.pi*2))%1
 b=.5-t.atan2(z,(x*x+y*y).sqrt())/math.pi
 return F.grid_sample(p.permute(2,0,1)[None],t.stack([2*a-1,2*b-1],-1).reshape(1,1,-1,2),align_corners=False,padding_mode='border').reshape(3,*a.shape).movedim(0,-1)
def lot(p,C,R,K,h,w):
 fx,fy,u,v=K
 y,x=t.meshgrid(t.arange(h,device='cuda'),t.arange(w,device='cuda'),indexing='ij')
 ray=t.stack([(x+.5-u)/fx,(y+.5-v)/fy,t.ones_like(x)],-1)@R
 ground=C+ray*((C[2]+.936)/(-ray[:,:,2:]).clamp_min(.0001))
 x,y,z=ground.unbind(-1)
 plane=t.stack([x+1.,y+.83,t.full_like(z,-1.8)],-1)
 f=((-ray[:,:,2:]-.073)/.1).clamp(0,1);f=f*f*(3-2*f)
 bg=lights(p,unit(plane)*f+unit(ray)*(1-f))
 soft=t.exp(-((x/3.08)**6+(y/1.32)**6))
 body=t.exp(-((x/2.78)**8+(y/1.13)**8)*.92)
 wheels=t.exp(-((((x+.064).abs()-1.774)/.31)**2+((y.abs()-.99)/.238)**2))
 return bg*((1-.66*body)*(1-.42*soft)*(1-.87*wheels))[:,:,None]
def shoot(tag,lighting,angles):
 pipe.world=lot
 s=Scan();n=complete(s)
 p=env(lighting)
 small=F.avg_pool2d(p.permute(2,0,1),16).permute(1,2,0)
 def adapt(C):
  out=s.dc.clone();out[:n]+=(s.sh*sh(unit(s.xyz[:n]-C)@s.A)[:,None,:]).sum(2)
  v=unit(C-s.xyz)
  x,y,z=s.xyz.T
  normal=unit(t.stack([(x/2.9)**7,(y/1.08)**7,((z+.13)/.9)**3+.02],1))
  spec=lights(small,2*(normal*v).sum(1,keepdim=True)*normal-v)
  fac=t.where(s.parts==1,.13,t.where(s.parts==0,.068,.018))
  gain={'cloud':[.89,.92,.95],'sun':[1,.97,.95],'mall':[1,.97,.95],'dusk':[.48,.52,.60]}[lighting]
  return t.lerp(out*T(gain),spec,fac[:,None])
 render(s,tag,adapt,lighting,angles)
if __name__=='__main__':
 shoot(sys.argv[1],sys.argv[2],[-43,-136,23,68,113,161] if 'spare' in sys.argv else YAW)
