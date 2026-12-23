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
 # Only the full geometry render is used here.
 route=4
 bank=HOME/'clips'/spec['map']
 guides=np.load(bank,allow_pickle=False)
 maps=[]
 for j,k in enumerate(('identity','contact','damage','impulse')):
  raw=guides[k]
  assert raw.shape==(107,256,448)
  active=j<route
  visible=torch.from_numpy(raw.astype('f'))[None,None]/255.
  pooled=F.adaptive_max_pool3d(visible,(t,h,w))
  mask=pooled*.84+.16*F.avg_pool3d(pooled,(1,3,3),1,(0,1,1),count_include_pad=False)
  if not active:mask.zero_()
  emit(log,event='field',name=k,active=active,peak=float(mask.max()),mean=float(mask.mean()))
  maps.append(mask.reshape(-1,1))
 emit(log,event='encoded',map_sha256=hashlib.sha256(bank.read_bytes()).hexdigest(),shape=[t,h,w],rows=list(rows.shape))


 atlas=HOME/'clips'/'zones.npz'
 with np.load(atlas,allow_pickle=False)as data:
  zones={k:torch.from_numpy(data[k].copy())for k in data.files}
 control=(rows,maps,t,h,w,log,spec,None,zones)
 emit(log,event='fields',base=hashlib.sha256(path.read_bytes()).hexdigest(),digest=hashlib.sha256(atlas.read_bytes()).hexdigest())

@torch.inference_mode()
def constrain(target,velocity,sigma,step,count):
 global control
 if control is None:return
 rows,maps,t,h,w,log,spec,original,zones=control
 assert target.shape==rows.shape==velocity.shape and count==14
 s=float(sigma)
 u=1.-step/count
 assert abs(s-3.8*u/(1.+2.8*u))<.002
 ref=rows.to(device=target.device,dtype=torch.float32)
 # H3 predicts a residual velocity. Anchor the estimated clean video in separate bands.
 raw=ref-(target.float()+s*velocity.float())
 ident,touch,history,impulse=[z.to(target.device) for z in maps]
 # A broad early prior, then a spatially varying geometry constraint.
 # The photographed road is held steady. The image model can relight body
 # interiors while silhouette, contact cells and the damaged panel stay bound.
 weight=float(spec['anchor'])
 stage=[1.,.98,.96,.93,.92,.9,.85,.81,.75,.64,.49,.32,.14,0.][step]
 contour=history
 geom=torch.maximum(contour,touch)
 lock=(.28+.72*weight)*stage*geom
 pulse=impulse.clamp(0.,1.).pow(0.75)
 prior=torch.cat([torch.zeros_like(pulse[:h*w]),pulse[:-h*w]],0)
 energy=raw.square().mean(1,keepdim=True).sqrt().clamp(max=1.)
 event=(pulse+0.0*prior*(1.-pulse))*(1.-0.3+0.3*energy)
 boost=(0.850000*event*stage).clamp(0.,1.)
 lock=lock+(1.-lock)*boost
 emit(log,event='pressure',step=step,mean=float(boost.mean()),peak=float(boost.max()))

 # Soft spatiotemporal occupancy. The camera and all rigid bodies use one
 # denoising path. There is no second trajectory to crossfade at a boundary.
 def view(z):
  return z.view(t,h,w,24,2,2).permute(0,3,1,4,2,5).reshape(t,24,h*2,w*2)
 def pack(z):
  return z.reshape(t,24,h,2,w,2).permute(0,2,4,1,3,5).reshape(-1,96)
 def area(k):
  return zones[k].to(target.device).view(t,h,w,2,2).permute(0,1,3,2,4).reshape(t,1,h*2,w*2)
 def lift(z):
  return z.reshape(t,h,w,1).permute(0,3,1,2).repeat_interleave(2,2).repeat_interleave(2,3)
 core=torch.maximum(area('front'),area('protected')).clamp(0.,1.)
 peak=F.max_pool2d(core,5,1,2)
 field=F.avg_pool2d(peak,7,1,3,count_include_pad=False)
 field=torch.maximum(field,core)
 # Shared structure and contact condition for both arms.
 k=torch.maximum(field,lift(geom).clamp(0.,1.))
 a=(.025+.93*k)*stage
 a=torch.maximum(a,.96*lift(boost))
 metal=area('alloy').clamp(0.,1.)
 a=torch.maximum(a,(.84*stage+.14)*metal)
 # Limit the lowest spatial band of the correction in wash only.
 # Both arms preserve the generated environment rather than restoring G33.
 z=view(raw)
 coarse=F.avg_pool2d(z,9,1,4,count_include_pad=False)
 ratio=.76 if spec['name'].startswith('wash-') else .14
 correction=pack(a*(z-ratio*coarse))
 velocity.add_((correction/max(s,1.e-6)).to(velocity.dtype))
 emit(log,event='guide',step=step,sigma=s,scale=weight,schedule=stage,lock_mean=float(a.mean()),correction_rms=float(correction.square().mean().sqrt()))
 emit(log,event='camera',step=step,coarse_release=ratio,pixels=int((a>.1).sum()),metal=float(metal.sum()))
 if step==count-1:control=None
