"""Condition a private H3 video sampler with the current physical exposure sequence.

One serial job per process. No modification of shared weights or installed files.
The release produces x_clean = state + sigma * velocity. Move this estimate toward
the encoded path more strongly on silhouettes and loaded surfaces. An additional
low-frequency correction keeps lens, street perspective and overall pose stable.
"""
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
 raw=np.load(HOME/'clips'/spec['map'])['condition'].astype('f')/255.
 weight=F.adaptive_max_pool3d(torch.from_numpy(raw)[None,None],(t,h,w)).reshape(-1,1)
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
 # Retain coarse structure throughout. Permit new fine detail late in the path.
 strength=spec['anchor']+(1.-spec['anchor'])*(.73*(1.-phase)**1.3)
 alpha=strength+(.994-strength)*mask
 prediction=target+s*velocity
 diff=ref-prediction
 smooth=F.avg_pool2d(diff.view(t,h,w,-1).permute(0,3,1,2),3,stride=1,padding=1,count_include_pad=False)
 smooth=smooth.permute(0,2,3,1).reshape_as(diff)
 fix=alpha*diff+(1.-alpha)*smooth*.83
 if spec.get('early',False):
  # Transfer geometry early, fade to zero; do not imprint the grey proxy late.
  fade=max(0.,1.-phase/.48)**1.25
  fix=fade*(.36*diff+.28*smooth)
 velocity.add_(fix/max(s,1.e-6))
 emit(log,event='guide',step=step,sigma=s,alpha_min=float(alpha.min()),alpha_max=float(alpha.max()),residual=float((diff-fix).square().mean().sqrt()))
 if step==count-1:control=None
