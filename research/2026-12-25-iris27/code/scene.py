"""Common 3D covariance, view SH and front-to-back compositing."""
import math,time,json,sys
from pathlib import Path
import torch as t
import torch.nn.functional as F
import numpy as np
from PIL import Image
from raster import raster
def T(a):return t.as_tensor(a,dtype=t.float32,device='cuda')
def unit(v):return F.normalize(v,dim=-1)
def sh(d):
 x,y,z=d.unbind(-1);xx,yy,zz=x*x,y*y,z*z
 return t.stack([-.488603*y,.488603*z,-.488603*x,1.092548*x*y,-1.092548*y*z,.315392*(2*zz-xx-yy),-1.092548*x*z,.546274*(xx-yy),-.590044*y*(3*xx-yy),2.890611*x*y*z,-.457046*y*(4*zz-xx-yy),.373176*z*(2*zz-3*xx-3*yy),-.457046*x*(4*zz-xx-yy),1.445306*z*(xx-yy),-.590044*x*(xx-3*yy)],1)
class Scan:
 def __init__(s):
  dat=np.load('data/scan.npz')
  s.A=T(dat['A']);s.c=T(dat['c']);s.xyz=T(dat['xyz'])@s.A.T-s.c
  s.dc=T(dat['dc'])*.282094792+.5
  s.sh=T(dat['rest']).reshape(-1,3,15)/300
  p=T(dat['params']);s.op=p[:,0].sigmoid();s.sc=p[:,1:4].exp()
  w,x,y,z=unit(p[:,4:8]).unbind(1)
  R=s.A@t.stack([1-2*(y*y+z*z),2*(x*y-w*z),2*(x*z+w*y),2*(x*y+w*z),1-2*(x*x+z*z),2*(y*z-w*x),2*(x*z-w*y),2*(y*z+w*x),1-2*(x*x+y*y)],1).reshape(-1,3,3)
  s.normal=R.gather(2,s.sc.argmin(1)[:,None,None].expand(-1,3,1)).squeeze(-1)
  s.cov=(R*s.sc[:,None,:].square())@R.transpose(1,2)
  x,y,z=s.xyz.T
  s.plate=((x>2.76)&((y-.042).abs()<.37)&(z<-.308)&(z>-.562))|((x< -2.65)&((y+.04).abs()<.37)&(z>-.014)&(z<.215))
  s.parts=t.zeros_like(x,dtype=t.long)
  s.parts[(z>.22)&(x.abs()<2.08)]=1
  s.parts[(((x+.065).abs()-1.775).square()+(z+.48).square()<.455**2)&(y.abs()>.73)]=2
  s.parts[(x.abs()>2.28)&(z>-.07)&(z<.28)&(y.abs()>.58)]=3
  s.parts[(x< -2.53)&(s.parts==0)]=4
  s.parts[s.plate]=5
 def color(s,C,full=True):
  return s.dc+(s.sh*sh(unit(s.xyz-C)@s.A)[:,None,:]).sum(2) if full else s.dc.clone()
 def project(s,C,R,K):
  fx,fy,cx,cy=K;x,y,z=((s.xyz-C)@R.T).T;d=z.clamp_min(.05);u=x/d;v=y/d
  uv=t.stack([fx*u+cx,fy*v+cy],1)
  J=t.stack([fx*(R[0]-u[:,None]*R[2]),fy*(R[1]-v[:,None]*R[2])],1)/d[:,None,None]
  Q=J@s.cov@J.transpose(1,2)
  a=Q[:,0,0]+.30;b=Q[:,0,1];c=Q[:,1,1]+.30
  det=(a*c-b*b).clamp_min(1e-6)
  con=t.stack([c,-b,a],1)/det[:,None]
  r=(3*((a+c+((a-c)**2+4*b*b).sqrt())*.5).sqrt()).ceil()
  return uv,z,con,r
 def draw(s,P,rgb,h,w):
  uv,z,con,r=P;m=(z>.15)&(uv[:,0]>-r)&(uv[:,0]<w+r)&(uv[:,1]>-r)&(uv[:,1]<h+r)&(r<max(w,h)*1.5)
  return raster(*[a[m].float().contiguous() for a in [uv,z,con,s.op,rgb,r]],h,w)
def camera(a,w,h,high=.93):
 angle=math.radians(a);D=8.6+1.9*abs(math.sin(angle))**.75
 C=T([D*math.cos(angle),D*math.sin(angle),high])
 f=unit(T([0,0,-.195])-C);r=unit(t.linalg.cross(f,T([0,0,1])));R=t.stack([r,t.linalg.cross(f,r),f])
 return C,R,[w*1.24,w*1.24,w*.5,h*.5]
def env(name):
 return T(np.asarray(Image.open('data/'+name+'.jpg')).copy())/255
def lookup(p,dirs):
 x,y,z=dirs.unbind(-1)
 a=(t.atan2(y,x)/(math.pi*2)+.57)%1
 b=.5-t.atan2(z,(x*x+y*y).sqrt())/math.pi
 return F.grid_sample(p.permute(2,0,1)[None],t.stack([2*a-1,2*b-1],-1).reshape(1,1,-1,2),align_corners=False,padding_mode='border').reshape(3,*a.shape).movedim(0,-1)
def world(p,C,R,K,h,w):
 fx,fy,u,v=K
 y,x=t.meshgrid(t.arange(h,device='cuda'),t.arange(w,device='cuda'),indexing='ij')
 ray=t.stack([(x+.5-u)/fx,(y+.5-v)/fy,t.ones_like(x)],-1)@R
 at=C+ray*((C[2]+.91)/(-ray[:,:,2:]).clamp_min(.001))
 x,y,z=at.unbind(-1)
 ground=t.stack([x,y,t.full_like(z,-1.96)],-1)
 mix=((-.005-ray[:,:,2:])/.034).clamp(0,1)
 bg=lookup(p,ray)
 body=t.exp(-((x/2.78)**6+(y/1.13)**6)*.88)
 soft=t.exp(-((x/3.12)**4+(y/1.35)**4))
 wheel=t.exp(-((((x+.065).abs()-1.775)/.33)**2+((y.abs()-1.015)/.235)**2))
 return bg*((1-.57*body)*(1-.29*soft)*(1-.79*wheel))[:,:,None]
def publish(s,c):
 col=c.clone();col[s.plate]=T([.142,.15,.161])
 return col.clamp(0,1)
def save(im,path):
 Image.fromarray((im*255+.5).clamp(0,255).byte().cpu().numpy()).save(path)
YAW=[0,40,90,140,180,-90]
if __name__=='__main__':
 s=Scan();p=env('cloud')
 for i,a in enumerate(YAW):
  h,w=720,1280;C,R,K=camera(a,w,h);P=s.project(C,R,K)
  im,alpha=s.draw(P,publish(s,s.color(C,False)),h,w)
  save(im+(1-alpha[:,:,None])*world(p,C,R,K,h,w),f'work/test{i}.png')
