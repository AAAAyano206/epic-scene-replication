"""Localized temporal controls in H3 clean video prediction. No pasting into decoded images."""
import os,json,hashlib,subprocess as sp
from pathlib import Path
import numpy as np
import torch
import faulthandler
from torch.nn import functional as F
HOME=Path(__file__).resolve().parent.parent
DEVICE=int(os.environ['GUIDE_DEVICE'])
control=None

def emit(file,**info):
 with file.open('a') as fp:print(json.dumps(info),file=fp,flush=True)

@torch.inference_mode()
def capture(stage):
 from sglang.multimodal_gen.runtime.pipelines_core.stages.model_specific_stages.minimax_h3.reference_encoding import minimax_h3_encode_reference_video_rows
 global control
 control=None
 cfg=HOME/f'clips/{DEVICE}.json'
 if not cfg.is_file():return
 spec=json.loads(cfg.read_text())
 if not spec.get('guide',False):return
 if not (HOME/'logs'/(spec['name']+'.clock')).exists():return
 path=HOME/'clips'/spec['clip']
 log=HOME/'logs'/(spec['name']+'.jsonl')
 print('Guidance array load',spec['name'],flush=True)
 rawpath=path.with_suffix('.rgb')
 # No large NumPy allocation or huge-page hint on a shared host.
 n=spec['frames']*768*1344*3
 assert rawpath.stat().st_size==n
 buf=bytearray(n)
 with rawpath.open('rb',buffering=0) as fp:
  for pos in range(0,n,1<<20):
   block=memoryview(buf)[pos:pos+(1<<20)]
   assert fp.readinto(block)==len(block)
 frames=np.frombuffer(buf,dtype=np.uint8).reshape(-1,768,1344,3)
 print('Guidance array ready',frames.shape,flush=True)
 assert len(frames)==spec['frames']
 emit(log,event='frames',frames=len(frames),first=spec['first'],sha256=hashlib.sha256(path.read_bytes()).hexdigest())
 print("Start physical encode",flush=True)
 rows,t,h,w=minimax_h3_encode_reference_video_rows(stage.video_vae,frames,stage.vae_arch_config)
 print("End physical encode",flush=True)
 del frames
 h//=2;w//=2
 assert len(rows)==t*h*w
 # Max pooling, so the contact band is not erased by temporal compression.
 if spec['clip'] in ('bind.mp4','curb.mp4','coherent.mp4','rigid.mp4'):
  spec['map']='footprint.npz'
 emit(log,event='map',key=spec['map'],sha256=hashlib.sha256((HOME/'clips'/spec['map']).read_bytes()).hexdigest())
 raw=np.load(HOME/'clips'/spec['map'])['condition'].astype('f')/255.
 weight=F.adaptive_max_pool3d(torch.from_numpy(raw)[None,None],(t,h,w))
 if spec['name'] in ('reprise','street','match','final'):
  # Account for the area in which the free model placed a SECOND car.
  # Keep the skyline free but extend the road envelope through both hypotheses.
  extended=F.max_pool3d(weight,(3,9,13),stride=1,padding=(1,4,6))
  extended=F.avg_pool3d(extended,(3,5,7),stride=1,padding=(1,2,3),count_include_pad=False)
  amount=torch.linspace(0.,1.,h)[None,None,None,:,None]
  weight=torch.maximum(weight,extended*.91)
  weight=torch.maximum(weight,.66*torch.clamp((amount-.14)*3.7,0.,1.))
  if spec['name']=='street':
   # Let the skyline and outer sides stay with the photographic references.
   width=torch.linspace(-1.,1.,w)[None,None,None,None,:]
   island=torch.clamp((amount-.06)*3.2,0.,1.)*torch.clamp((1.-width.abs())*3.,0.,1.)
   direct=F.adaptive_max_pool3d(torch.from_numpy(raw)[None,None],(t,h,w))
   weight=torch.maximum(direct*.86,weight*island)
  emit(log,event='envelope',mean=float(weight.mean()))
 weight=weight.reshape(-1,1)
 emit(log,event='encode',shape=[t,h,w],rows=list(rows.shape),weight_range=[float(weight.min()),float(weight.max())])
 control=(rows,weight,t,h,w,log,spec)

def constrain(target,velocity,sigma,step,count):
 global control
 if control is None:return  # warm-up
 rows,weight,t,h,w,log,spec=control
 assert target.shape==rows.shape==velocity.shape,(target.shape,rows.shape,velocity.shape)
 ref=rows.to(target.device)
 mask=weight.to(target.device)
 s=float(sigma)
 phase=step/max(1,count-1)

 # High force/contact cues have value 1. Outside the projected objects no change is made.
 clock=torch.linspace(0,106,t,device=target.device).reshape(-1,1,1)
 event=torch.zeros_like(clock)
 for frame in [14,17,25,35,41]:
  event=torch.maximum(event,torch.exp(-.5*((clock-frame)/2.8)**2))
 event=event.expand(t,h*w,1).reshape(-1,1)
 # Only constrain the region of the visible objects. Close the mask after the early
 # denoising steps and let the generative prior finish the material and fine detail.
 prediction=target+s*velocity
 diff=ref-prediction
 low=F.avg_pool2d(diff.view(t,h,w,-1).permute(0,3,1,2),3,stride=1,padding=1,count_include_pad=False).permute(0,2,3,1).reshape_as(diff)
 scale=spec['anchor']
 fade=max(0.,1.-phase/.80)**1.1
 alpha=scale*fade*mask*(.40+.60*event)
 if spec['clip'] in ('bind.mp4','curb.mp4','coherent.mp4','rigid.mp4'):
  # For a 3.8-shifted 14-step grid the final few steps move the sample much more
  # than the first few. Budget guidance in state space, then return to velocity.
  assert count==14
  a=1.-(step+1)/count
  next_s=a*3.8/(1.+2.8*a)
  present=1.-step/count
  assert abs(s-3.8*present/(1.+2.8*present))<.002
  dt=max(1.e-6,s-next_s)
  # Preserve the current image's smooth tones. Keep a small amount of late
  # influence near the wheel and roof, then let H3 finish for two steps.
  gate=[.36,.46,.54,.65,.75,.82,.91,1.,1.,.90,.60,.28,0.,0.][step]
  alpha=min(1.65,scale*gate*s/dt)*mask*(.68+.32*event)
  if spec['name']=='street':
   fix=alpha*(diff-.64*low)
  else:
   fix=alpha*(diff-.39*low)
  emit(log,event='schedule',step=step,gain_max=float((alpha*dt/s).max()))
 elif spec.get('early',False):
  # In the locked geometry run, keep the spatio-temporal contrast of the panels
  # while rejecting spatially smooth synthetic shading.
  fix=alpha*(diff-.72*low)
 else:
  fix=alpha*(.85*diff+.15*low)
 velocity.add_(fix/max(s,1.e-6))
 emit(log,event='guide',step=step,sigma=s,alpha_min=float(alpha.min()),alpha_max=float(alpha.max()),avg=float(alpha.mean()),residual=float((diff-fix).square().mean().sqrt()))
 if step==count-1:control=None
