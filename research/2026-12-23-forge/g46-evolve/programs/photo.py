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


 # Keep the same encoded G38 plate for the paired residual. Seed is scoped in H3.
 atlas=HOME/'clips'/'zones.npz'
 with np.load(atlas,allow_pickle=False)as data:
  zones={k:torch.from_numpy(data[k].copy())for k in data.files}
 # Use a real-camera street as the main visual condition. Encode the
 # learned material response independently from the street, once per GPU.
 aux=HOME/'clips'/'surface.mp4'
 file=Path((HOME/'ramdir').read_text().strip())/('surface-'+str(DEVICE)+'.npy')
 if not file.exists():
  pixels=np.fromfile(aux.with_suffix('.rgb'),dtype='u1').reshape(107,768,1344,3)
  features,_,_,_=minimax_h3_encode_reference_video_rows(stage.video_vae,pixels,stage.vae_arch_config)
  with file.open('xb') as buf:np.save(buf,features.float().cpu().numpy())
 original=torch.from_numpy(np.load(file,allow_pickle=False))
 assert original.shape==rows.shape
 emit(log,event='fields',digest=hashlib.sha256(atlas.read_bytes()).hexdigest(),
      base=hashlib.sha256(aux.read_bytes()).hexdigest(),latent=hashlib.sha256(file.read_bytes()).hexdigest())
 control=(rows,maps,t,h,w,log,spec,original,zones)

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
 native=target.float()+s*velocity.float()
 raw=ref-native
 smooth=F.avg_pool2d(raw.view(t,h,w,-1).permute(0,3,1,2),3,1,1,count_include_pad=False).permute(0,2,3,1).reshape_as(raw)
 ident,touch,history,impulse=[z.to(target.device) for z in maps]
 # A broad early prior, then a spatially varying geometry constraint.
 # The photographed road is held steady. The image model can relight body
 # interiors while silhouette, contact cells and the damaged panel stay bound.
 weight=float(spec['anchor'])
 stage=[1.,.98,.96,.93,.92,.9,.85,.81,.75,.64,.49,.32,.14,0.][step]
 contour=history
 geom=torch.maximum(contour,touch)
 baseline=raw*(1.-ident)*(.89*stage)
 interior=(raw-.62*smooth)*ident*(.18+.53*weight)*stage
 lock=(.28+.72*weight)*stage*geom
 pulse=impulse.clamp(0.,1.).pow(0.75)
 prior=torch.cat([torch.zeros_like(pulse[:h*w]),pulse[:-h*w]],0)
 energy=raw.square().mean(1,keepdim=True).sqrt().clamp(max=1.)
 event=(pulse+0.0*prior*(1.-pulse))*(1.-0.3+0.3*energy)
 boost=(0.850000*event*stage).clamp(0.,1.)
 lock=lock+(1.-lock)*boost
 emit(log,event='pressure',step=step,mean=float(boost.mean()),peak=float(boost.max()))
 correction=(baseline+interior)*(1.-lock)+(raw-.13*smooth)*lock
 velocity.add_((correction/max(s,1e-6)).to(velocity.dtype))
 emit(log,event='guide',step=step,sigma=s,scale=weight,schedule=stage,lock_mean=float(lock.mean()),correction_rms=float(correction.square().mean().sqrt()))

 # Replay the exact incoming state and velocity outside the editable supports.
 path=Path((HOME/'parentdir').read_text().strip())/str(spec['seed'])/f'{step:02d}.npz'
 with np.load(path,allow_pickle=False) as src:
  x0=torch.from_numpy(src['x']).view(target.dtype).reshape_as(target).to(target.device)
  v0=torch.from_numpy(src['v']).view(velocity.dtype).reshape_as(velocity).to(velocity.device)


 p={'metal': 0.985, 'projection': 0.68, 'innovation': 0.09, 'skin': 1.0, 'near': 0.0, 'temporal': 0.0, 'stretch': 1.0, 'orthogonal': 1.0, 'detail': 0.0, 'contact': 0.0, 'lamp': 0.0, 'history': 0.0}
 dev=target.device
 def expand(z):return z.to(dev).unsqueeze(1).expand(-1,24,4).reshape(-1,96)
 def plane(z):
  return z.reshape(t,h,w,24,2,2).permute(0,1,4,2,5,3).reshape(t,2*h,2*w,24)
 def packed(z):
  return z.reshape(t,h,2,w,2,24).permute(0,1,3,5,2,4).reshape(-1,96)
 def gradient(z,axis):
  r=.5*(torch.roll(z,-1,axis)-torch.roll(z,1,axis))
  r.select(axis,0).zero_()
  r.select(axis,r.shape[axis]-1).zero_()
  return r
 def unit(z):
  return z/torch.sqrt(z.square().sum(-1,keepdim=True)+1.e-6)
 # Derivatives of the unmodified matched prediction span a tangent to local
 # displacements. Remove their component from the proposed appearance step.
 clean=x0.float()+s*v0.float()
 guessed=target.float()+s*velocity.float()
 surface=original.to(dev,dtype=torch.float32)
 q=plane(clean)
 ex=unit(gradient(q,2))
 dy=gradient(q,1)
 ey=unit(dy-(dy*ex).sum(-1,keepdim=True)*ex)
 dt=gradient(q,0)
 et=unit(dt-(dt*ex).sum(-1,keepdim=True)*ex-(dt*ey).sum(-1,keepdim=True)*ey)
 def strip(v):
  y=plane(v)
  return packed(sum((y*e).sum(-1,keepdim=True)*e for e in (ex,ey,et)))
 z={k:v.to(dev)for k,v in zones.items()}
 metal=z['structure']
 allowed=z['paintable']
 tau=torch.arange(t,device=dev).view(t,1).expand(t,h*w).reshape(-1,1)
 ratio=(z['glass']*1.4+z['paint']+z['rubber']*.40).clamp(0.,1.)
 skin=allowed*ratio
 barrier=z['hard']>0
 texture=surface-clean
 material=torch.zeros_like(surface)
 # Local model contribution is bounded, and no decoded pixels are composited.
 residual=.42*torch.tanh((guessed-clean)/.42)
 # No adaptive operators yet.
 m=(metal*p['metal']).clamp(0.,1.)*(~barrier)
 b=((skin+p['near']*metal).clamp(0.,1.)*p['skin'])*(~barrier)
 geo=texture-p['projection']*strip(texture)
 color=material-p['orthogonal']*strip(material)
 mix=expand(m)*geo+expand(b+m*(1.-b.clamp_max(1.)))*color
 mix=mix+p['innovation']*expand(torch.maximum(m,b.clamp_max(1.)))*(residual-strip(residual))
 support=expand(((m>0)|(b>0)).float()).bool()
 # Plane-aware soft perimeter. Exclude both rigid bodies, pressure
 # bands, old damage and wheel locations before admitting the environment.
 world=torch.maximum(z['front'],z['protected'])
 world=world.reshape(t,h,w,2,2).permute(0,1,3,2,4).reshape(t,1,h*2,w*2)
 keep=F.max_pool2d(world,5,1,2)
 feather=F.avg_pool2d(keep,7,1,3,count_include_pad=False)
 confidence=(1.-feather).clamp(0.,1.)*(keep<.02)
 confidence=confidence.reshape(t,h,2,w,2).permute(0,1,3,2,4).reshape(-1,4)
 blend=expand(confidence*(~barrier)*(tau>=1)*(tau<=28))
 loose=spec['name'].startswith('open-')
 strength=1. if loose else .89
 g=strength*(.70+.30*(1.-stage))
 # Crossfade two predicted clean latent states. No frame is pasted into RGB.
 bg=(1.-g)*ref+g*native
 desired=clean+mix*(.75+.25*(1.-stage))
 desired=desired+blend*(bg-desired)
 support=support|(blend>0)
 if loose:
  # Stress test. Release the rigid lock except in the mechanism and use
  # the physical forecast as a sparse early prediction, including contact.
  free=(1.-expand(m)).clamp(0.,1.)
  alpha=(.13+.39*geom+.24*ident)*stage
  base=alpha*guessed+(1.-alpha)*native
  desired=desired+free*(base-desired)
  support=torch.ones_like(support)
  barrier=torch.zeros_like(barrier)
 emit(log,event='camera',step=step,free=g,pixels=int((blend>0).sum())//24)
 target.copy_(torch.where(support,target,x0))
 new_v=((desired-target.float())/max(s,.0001)).to(velocity.dtype)
 velocity.copy_(torch.where(support,new_v,v0))
 off=torch.where(support,0.,(velocity-v0).abs()+(target-x0).abs()).max()
 assert not torch.any(support&expand(barrier.float()).bool())
 emit(log,event='isolate',step=step,off_error=float(off),cells=int(support.sum())//24,
      digest=hashlib.sha256(path.read_bytes()).hexdigest(),metal=int((m>0).sum()),skin=int((b>0).sum()),
      blocked=int(barrier.sum()),innovation_rms=float(mix.square().mean().sqrt()),
      motion_removed=float(strip(texture).square().mean().sqrt()),light_delta=float(material.square().mean().sqrt()))
 if step==count-1:control=None
