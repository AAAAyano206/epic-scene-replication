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
 # Sparse conditioning before the reference encoder, never edit the decoded film.
 parcel=path.with_suffix('.panels.npz')
 if parcel.exists():
  with np.load(parcel,allow_pickle=False) as pack:
   ix=pack['ix'].astype('i8'); mods=pack['drgb']
   assert len(ix)>0 and np.all(np.diff(ix)>0) and mods.shape==(len(ix),3)
   ti,slot=np.divmod(ix,624*1344)
   assert ti.min()>=25 and ti.max()<=95 and np.isfinite(mods).all()
   loc=(ti*768+72)*1344+slot
   flat=frames.reshape(-1,3)
   prev=flat[loc].copy()
   flat[loc]=np.clip(prev.astype('i2')+mods,0,255).astype('u1')
   count=np.bincount(ti, minlength=96)
   emit(log,event='panels',sha256=hashlib.sha256(parcel.read_bytes()).hexdigest(),
        pixels=len(loc),changed=int(np.any(prev!=flat[loc],axis=1).sum()),
        early=int(count[31:39].sum()),landing=int(count[38:56].sum()),
        per_frame=count.tolist(),condition_hash=hashlib.sha256(memoryview(frames)).hexdigest())
   del ix,mods,ti,slot,loc,prev,flat
 print("Start physical encode",flush=True)
 rows,t,h,w=minimax_h3_encode_reference_video_rows(stage.video_vae,frames,stage.vae_arch_config)
 print("End physical encode",flush=True)
 del frames
 h//=2;w//=2
 assert len(rows)==t*h*w
 # Light supplies the only appearance source. No RGB composite with the 3D pass.
 route=3
 bank=HOME/'clips'/spec['map']
 if bank.with_suffix('.field.npz').is_file():
  from transport import run
  rows,stats=run(rows,bank,t,h,w)
  emit(log,event='geometry',**stats)
 guides=np.load(bank,allow_pickle=False)
 maps=[]
 for j,k in enumerate(('identity','contact','damage')):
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
 parcel=HOME/'clips'/(spec['name']+'.material.npz')
 if parcel.exists():
  import runpy
  program=HOME/'worker/material.py'
  with np.load(parcel,allow_pickle=False) as z:
   spec['material']={k:torch.from_numpy(z[k]) for k in z.files}
  spec['apply']=runpy.run_path(str(program))['apply']
  emit(log,event='material_bound',program=hashlib.sha256(program.read_bytes()).hexdigest(),
       state=hashlib.sha256(parcel.read_bytes()).hexdigest())
 control=(rows,maps,t,h,w,log,spec)

@torch.inference_mode()
def constrain(target,velocity,sigma,step,count):
 global control
 if control is None:return
 rows,maps,t,h,w,log,spec=control
 assert target.shape==rows.shape==velocity.shape and count==14
 s=float(sigma)
 u=1.-step/count
 assert abs(s-3.8*u/(1.+2.8*u))<.002
 ref=rows.to(device=target.device,dtype=torch.float32)
 # H3 predicts a residual velocity. Anchor the estimated clean video in separate bands.
 raw=ref-(target.float()+s*velocity.float())
 smooth=F.avg_pool2d(raw.view(t,h,w,-1).permute(0,3,1,2),3,1,1,count_include_pad=False).permute(0,2,3,1).reshape_as(raw)
 ident,touch,history=[z.to(target.device) for z in maps]
 schedule=[
 [.48,.67,.74,.78,.78,.73,.71,.66,.58,.44,.32,.18,.07,0.],
 [.31,.56,.80,.96,1.,.95,.91,.88,.86,.79,.62,.36,.12,0.],
 [.14,.26,.41,.56,.65,.71,.80,.88,.91,.91,.84,.74,.43,0.]]
 gain=float(spec['anchor'])
 a=ident*schedule[0][step]
 b=touch*schedule[1][step]
 c=history*schedule[2][step]
 # Convex combination at overlaps prevents a double exposure from summed gains.
 combined=(a+b+c).clamp_min(1.)
 delta=(a*(raw-.35*smooth)+b*(raw-.08*smooth)+c*(raw-.59*smooth))/combined
 correction=delta*gain
 field_mix=0.
 if spec['guide']:
  # A single moving photographic scene throughout the latent volume. Start near
  # the Light reference then release the global prior and retain local controls.
  field_mix=[.98,.98,.98,.97,.96,.94,.92,.90,.86,.80,.68,.40,.12,0.][step]
  # Prefer the strongest local handle without adding another object's displacement.
  importance=torch.maximum(a,torch.maximum(b,c)).clamp(0.,1.)
  mix=field_mix*(1.-.5*importance)
  correction=correction*(1.-mix)+raw*mix
 if 'material' in spec and 3<=step<=12:
  z={k:x.to(target.device) for k,x in spec['material'].items()}
  extra,stats=spec['apply'](ref,ref-raw+correction,z,step)
  correction=correction+extra
  emit(log,event='material_step',step=step,**stats)
 velocity.add_((correction/max(s,1e-6)).to(velocity.dtype))
 emit(log,event='guide',step=step,sigma=s,peaks=[float(x.max()) for x in [a,b,c]],scale=gain,field_mix=field_mix,correction_rms=float(correction.square().mean().sqrt()))
 if step==count-1:control=None
