"""A bounded temporal residual generator with a patch discriminator.
All temporal neighbours are indexed at 120 Hz and never blended into the output.
Run in the private working directory with the guide, training bank and layer maps.
"""
from pathlib import Path
import torch,numpy as np,sys,subprocess as sp,json,time
from torch import nn
import torch.nn.functional as F
torch.set_num_threads(2)
torch.manual_seed(8014)
torch.backends.cudnn.allow_tf32=True
torch.backends.cuda.matmul.allow_tf32=True
root=Path('neural')
def to_gpu(x):
 return torch.as_tensor(x.copy(),device='cuda').permute(0,3,1,2).float()/255.
def low(x):return F.avg_pool2d(x,7,1,3,count_include_pad=False)
def features(before,frame,after,aux):
 # Give the network movement without introducing neighbour colours or texture.
 m1,m2=[((b-frame).mean(1,keepdim=True).abs()*4.).clamp_max(1.) for b in (before,after)]
 y=frame.mean(1,keepdim=True)
 edges=(y-low(y)).abs().mul(4).clamp_max(1.)
 return torch.cat([frame,m1,m2,aux,edges],1)
class Block(nn.Module):
 def __init__(self,d):
  super().__init__();self.res=nn.Sequential(nn.Conv2d(32,32,3,padding=d,dilation=d,padding_mode='replicate'),nn.LeakyReLU(.16),nn.Conv2d(32,32,3,padding=1,padding_mode='replicate'))
 def forward(self,x):return x+.38*self.res(x)
class Camera(nn.Module):
 def __init__(self,strength):
  super().__init__();self.strength=strength
  self.net=nn.Sequential(nn.Conv2d(9,32,3,padding=1,padding_mode='replicate'),nn.LeakyReLU(.16),Block(1),Block(2),Block(3),Block(1),nn.Conv2d(32,3,1))
  nn.init.zeros_(self.net[-1].bias)
 def forward(self,x):
  base=x[:,:3]
  guard=(1.-.58*x[:,7:8]-.37*x[:,8:9]).clamp(.25,1.)
  residual=self.net(2*x-1).float().tanh()*self.strength*guard
  if getattr(self,'neutral',False):
   shift=residual.mean(1,keepdim=True)
   residual=shift+.12*(residual-shift)
  return (base+residual).clamp(0,1)
def critic():
 layers=[];last=3
 for c in [32,48,64,96]:
  layers.extend([nn.utils.spectral_norm(nn.Conv2d(last,c,4,2,1)),nn.LeakyReLU(.2)]);last=c
 return nn.Sequential(*layers,nn.Conv2d(last,1,3,1,1))
def crop(arr,n,side=72,pair=False):
 b,h,w,_=arr.shape
 ti=torch.randint(1,b-2,(n,1,1),device='cuda')
 y=torch.randint(0,h-side,(n,1,1),device='cuda')+torch.arange(side,device='cuda')[None,:,None]
 x=torch.randint(0,w-side,(n,1,1),device='cuda')+torch.arange(side,device='cuda')[None,None,:]
 def get(t):return arr[t,y,x].permute(0,3,1,2).float()/255.
 if not pair:return get(ti)
 a,b,c,d=[get(ti+k)for k in (-1,0,1,2)]
 return torch.cat([features(a[:,:3],b[:,:3],c[:,:3],b[:,3:]),features(b[:,:3],c[:,:3],d[:,:3],c[:,3:])])
def train(key):
 tic=time.time()
 weight,limit=({'a':(.035,.115),'b':(.083,.171),'c':(.155,.22),'d':(.083,.171),'e':(.155,.22)})[key]
 # Input bank is entirely project-generated, without reference-film pixels.
 style=torch.tensor(np.fromfile(root/'target.rgb',np.uint8).reshape(-1,312,672,3),device='cuda')
 guide=np.frombuffer(sp.check_output(['ffmpeg','-v','error','-threads','2','-i','guide-120.mp4','-filter_threads','1','-vf','scale=672:312','-f','rawvideo','-pix_fmt','rgb24','-threads','1','-']),np.uint8).reshape(690,312,672,3)
 aux=F.interpolate(to_gpu(np.load(root/'layers.npz')['layers']),size=(312,672),mode='nearest')
 bank=torch.cat([torch.tensor(guide,device='cuda'),(aux*255).byte().permute(0,2,3,1)],3)
 del aux,guide
 net=Camera(limit).cuda().to(memory_format=torch.channels_last)
 net.neutral=key in ('d','e')
 disc=critic().cuda().to(memory_format=torch.channels_last)
 opt=torch.optim.Adam(net.parameters(),lr=1.3e-4,betas=(.5,.97))
 od=torch.optim.Adam(disc.parameters(),lr=8e-5,betas=(.5,.97))
 history=[]
 for i in range(1001):
  x=crop(bank,10,pair=True);real=crop(style,20)
  with torch.autocast(device_type='cuda',dtype=torch.bfloat16):
   gen=net(x);rgb=x[:,:3]
   od.zero_grad(set_to_none=True)
   y=disc(torch.cat([real,gen.detach()])*2-1).float()
   yr,yf=y.chunk(2)
   dloss=F.relu(1-yr).mean()+F.relu(1+yf).mean()
  dloss.backward();od.step()
  opt.zero_grad(set_to_none=True)
  disc.requires_grad_(False)
  with torch.autocast(device_type='cuda',dtype=torch.bfloat16):
   realism=-disc(gen*2-1).float().mean()
  disc.requires_grad_(True)
  residual=gen-rgb
  r1,r2=residual.chunk(2);b1,b2=rgb.chunk(2)
  temporal=((r1-r2).abs()*(-12*(b1-b2).abs()).exp()).mean()
  tone=(gen.mean((0,2,3))-real.mean((0,2,3))).abs().mean()
  contrast=(gen.std((0,2,3))-real.std((0,2,3))).abs().mean()
  edge=((residual-low(residual)).abs()*(1.+x[:,8:9])).mean()
  loss=weight*realism+1.2*residual.abs().mean()+.85*edge+3.*temporal+.72*tone+.63*contrast
  loss.backward();nn.utils.clip_grad_norm_(net.parameters(),.75);opt.step()
  if i%200==0:
   rec=dict(step=i,loss=float(loss.detach()),critic=float(dloss.detach()),shift=float(residual.detach().abs().mean()),temporal=float(temporal.detach()))
   assert np.isfinite(rec['loss'])
   history.append(rec);print(rec,flush=True)
   torch.save(dict(weights=net.state_dict(),limit=limit,neutral=net.neutral),root/f'{key}.pt')
 report=dict(variant=key,seconds=round(time.time()-tic,2),weight=weight,limit=limit,history=history,hardware=torch.cuda.get_device_name(),torch=torch.__version__,memory=int(torch.cuda.max_memory_allocated()))
 (root/f'{key}.json').write_text(json.dumps(report,indent=1)+'\n')
if __name__=='__main__':train(sys.argv[1])
