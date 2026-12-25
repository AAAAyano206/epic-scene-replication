"""World-space completion. No screen-space repair or photographed vehicle layers."""
from render import *
def amend(s,tyres=True):
 x,y,z=s.xyz.T
 rad=t.hypot((x+.064).abs()-1.774,z+.524)
 # Half shell symmetry only within the side panels. Glass and central badges keep their handedness.
 side=(y.abs()>.54)&(x.abs()<2.65)&(z<.72)
 axle=((x+.064).abs()-1.774).abs()<.475
 floor=((z<-.571)&(~axle|(y.abs()<.72)))|((z<-.595)&(rad>.424))
 valid=(~floor)&(z>-.939)&(s.sc.amax(1)<.142)
 ids=t.where(valid&~((y<0)&side))[0];copy=t.where(valid&side&(y>0))[0]
 both=t.cat([ids,copy])
 fl=T([1,-1,1])
 for key in ['xyz','dc','sh','normal','op','cov','parts','plate']:
  setattr(s,key,getattr(s,key)[both].clone())
 s.xyz[len(ids):]*=fl;s.normal[len(ids):]*=fl
 s.cov[len(ids):]*=fl[None,None,:]*fl[None,:,None]
 # Cap long smearing Gaussians specifically below the sill.
 mx=t.where(s.xyz[:,2]<-.48,.032,.082)
 s.cov*=((mx/s.sc[both].amax(1)).clamp_max(1)**2)[:,None,None]
 s.sc=s.sc[both]
 length=len(s.xyz);s.counts=[int(i) for i in [len(ids),len(copy)]]
 if not tyres:return length
 # Add actual three-dimensional shoulder and tread samples to close lower tyre holes.
 coords=[];normals=[];cols=[]
 for xc,outer in [(-1.838,1.078),(1.71,1.14)]:
  for sign in (-1,1):
   a=t.arange(384,device='cuda')*math.tau/384
   xx,zz=a.cos(),a.sin()
   for j in range(46):
    if j<13:
     radius=.315+.008*j
     depth=outer-.022+.012*math.sin(j*math.pi/12)
     bright=.132+.012*math.cos(j*2.7)+.027*max(0,(j-6)/6)
     ny=sign
    else:
     k=j-13;radius=.415+.011*math.sin(math.pi*k/32)-(.007 if k in [6,13,20,27] else 0)
     depth=outer-.023-.008*k
     bright=.074 if k in [6,13,20,27] else .122
     ny=.05*sign
    x=xc+radius*xx;z=(-.524+radius*zz).clamp_min(-.936)
    y=t.full_like(z,sign*depth)+sign*.006*((-.845-z)/.09).clamp(0,1)
    xyz=t.stack([x,y,z],1)
    n=unit(t.stack([xx*.45,t.full_like(y,ny),zz*.45],1))
    coords.append(xyz);normals.append(n)
    cols.append((bright+.015*(a*85).cos()*(j>=13)+.042*zz)[:,None]*T([.96,.98,1]))
 pos=t.cat(coords);n=t.cat(normals);rgb=t.cat(cols);cnt=len(pos)
 def add(key,data):setattr(s,key,t.cat([getattr(s,key),data]))
 add('xyz',pos);add('dc',rgb);add('normal',n)
 add('op',t.full_like(rgb[:,0],.89))
 add('cov',(.0069**2)*(t.eye(3,device='cuda')[None]-.75*n[:,:,None]*n[:,None,:]))
 add('parts',t.full((cnt,),2,device='cuda',dtype=t.long))
 add('plate',t.zeros(cnt,device='cuda',dtype=t.bool));s.counts.append(cnt)
 return length
def project_world(p,C,R,K,h,w):
 fx,fy,u,v=K
 y,x=t.meshgrid(t.arange(h,device='cuda'),t.arange(w,device='cuda'),indexing='ij')
 ray=t.stack([(x+.5-u)/fx,(y+.5-v)/fy,t.ones_like(x)],-1)@R
 # Virtual car origin offset in the captured ground plane. Distant skyline stays on the sphere.
 ground=C+ray*((C[2]+.936)/(-ray[:,:,2:]).clamp_min(.0001))
 x,y,z=ground.unbind(-1)
 plane=t.stack([x+3.2,y+3.75,t.full_like(z,-1.9)],-1)
 fade=(-ray[:,:,2:]/.095).clamp(0,1);fade=fade.square()*(3-2*fade)
 bg=lookup(p,unit(plane)*fade+unit(ray)*(1-fade))
 body=t.exp(-((x/2.84)**8+(y/1.16)**8)*.7)
 soft=t.exp(-((x/3.22)**4+(y/1.39)**4))
 wheel=t.exp(-((((x+.064).abs()-1.774)/.35)**2+((y.abs()-.987)/.246)**2))
 return bg*((1-.71*body)*(1-.33*soft)*(1-.91*wheel))[:,:,None]
def new_color(s,C,l,p,lighting,mode,seed):
 out=s.dc.clone()
 out[:l]+=(s.sh*sh(unit(s.xyz[:l]-C)@s.A)[:,None,:]).sum(2)
 if mode=='plain':return out
 v=unit(C-s.xyz);n=s.normal
 # The normal of a flat Gaussian is unsigned. Reflection is invariant to the sign.
 refl=2*(v*n).sum(1,keepdim=True)*n-v
 spec=lookup(p,refl)
 part=s.parts
 gain={'cloud':[.89,.93,.98],'sun':[1.04,1.0,.94],'dusk':[.48,.52,.60]}[lighting]
 out*=T(gain)
 factor=t.where(part==1,.24,t.where(part==0,.145,.048))
 factor=factor*(.5+.5*(1-(n*v).sum(1).abs())**3)
 return t.lerp(out,spec,factor[:,None])
def series(tag,light,mode,poses,seed,tires=True):
 import render as pipeline
 pipeline.world=project_world
 s=Scan();l=amend(s,tires)
 p=env(light)
 render(s,tag,lambda C:new_color(s,C,l,p,light,mode,seed),light,poses)
 print('counts',s.counts)
if __name__=='__main__':
 tag,light,mode=sys.argv[1:4]
 series(tag,light,mode,YAW if 'spare' not in sys.argv else [-43,-136,23,68,113,161],277,'no-tyres' not in sys.argv)
