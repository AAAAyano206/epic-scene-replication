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

 # The main input is G38. Encode the old parent, measured structure and street independently.
 def encode_aux(label):
  video=HOME/'clips'/(label+'.mp4')
  with open(video.with_suffix('.rgb'),'rb') as handle:
   a=np.fromfile(handle,dtype='u1').reshape(107,768,1344,3)
  aux,tt,hh,ww=minimax_h3_encode_reference_video_rows(stage.video_vae,a,stage.vae_arch_config)
  assert (tt,hh//2,ww//2)==(t,h,w)
  emit(log,event='aux',source=label,digest=hashlib.sha256(video.read_bytes()).hexdigest())
  return aux
 parent=encode_aux('parent')
 chassis=encode_aux('asset')
 street=encode_aux('street')
 fields=HOME/'clips'/(Path(spec['clip']).stem+'-fields.npz')
 with np.load(fields,allow_pickle=False) as data:
  memory=torch.from_numpy(data['memory'].reshape(-1,1))
  old=torch.from_numpy(data['old'].reshape(-1,1))
  parts=torch.from_numpy(data['parts'].reshape(4,-1,1))
  angle=torch.from_numpy(data['angle'].reshape(-1,1))
  spark=torch.from_numpy(data[spec['name'].split('-')[-1]].reshape(-1,1))
  contact=torch.from_numpy(data['contact'].reshape(-1,1))
 emit(log,event='fields',digest=hashlib.sha256(fields.read_bytes()).hexdigest())
 control=(rows,maps,t,h,w,log,spec,parent,chassis,parts,angle,spark,contact,street,memory,old)


@torch.inference_mode()
def constrain(target,velocity,sigma,step,count):
 global control
 if control is None:return
 rows,maps,t,h,w,log,spec,parent,chassis,parts,angle,spark,contact,street,memory,old=control
 assert target.shape==rows.shape==velocity.shape and count==14
 s=float(sigma)
 u=1.-step/count
 assert abs(s-3.8*u/(1.+2.8*u))<.002
 ref=rows.to(device=target.device,dtype=torch.float32)
 # H3 predicts a residual velocity. Anchor the estimated clean video in separate bands.
 raw=ref-(target.float()+s*velocity.float())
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
 path=Path((HOME/'ramdir').read_text().strip())/str(spec['seed'])/f'{step:02d}.npz'
 with np.load(path,allow_pickle=False) as src:
  x0=torch.from_numpy(src['x']).view(target.dtype).reshape_as(target).to(target.device)
  v0=torch.from_numpy(src['v']).view(velocity.dtype).reshape_as(velocity).to(velocity.device)

 p={'vision': 0.05292, 'light': 0.4125, 'body': 0.0893, 'hardware': 0.56, 'contact': 0.64, 'emission': 0.22, 'feedback': 0.04, 'step_limit': 0.23119, 'roll': 0.64736, 'slide': 0.06, 'old': 0.99, 'edge': 0.28}
 dev=target.device
 tyre,glass,paint,gear=parts.to(dev).unbind(0)
 memory,old,angle,spark,contact=[z.to(dev)for z in (memory,old,angle,spark,contact)]
 parent,chassis,street=[z.to(dev,dtype=torch.float32)for z in (parent,chassis,street)]
 tau=torch.arange(t,device=dev).view(-1,1,1).expand(t,h*w,1).reshape(-1,1)
 # These are time bins in the VAE, not exact contact frames. Use the frozen
 # contact field for spatial support. Do not activate old damage from a timer.
 roll=((tau>=8)&(tau<=11)).float()
 slide=(tau>=16).float()
 area=(tyre+glass+paint+gear).clamp(0.,1.)
 exposure=(glass*(.6+.4*angle)+paint*.56+tyre*.25).clamp(0.,1.)
 history=(1.-p['old']*memory)*(1.-old)
 pressure=contact.pow(1.2)
 emission=spark.float()*(contact<.003).float()
 support=((area+pressure+emission)>0)&(tau>=2)&(tau<=28)&(old<.05)
 def low(v):
  return F.avg_pool2d(v.reshape(t,h,w,-1).permute(0,3,1,2),3,1,1,count_include_pad=False).permute(0,2,3,1).reshape_as(v)
 # G37 minus parent carries shape, G38 minus G37 carries the illumination
 # measurement, the changed road contributes only to reflective materials.
 hardware=chassis-parent
 detail=hardware-p['edge']*low(hardware)
 lighting=ref-chassis
 environment=low(street-chassis)
 geom=gear*p['hardware']*detail
 light=area*p['light']*lighting+exposure*p['vision']*environment
 material=(tyre+glass+paint)*p['body']*hardware
 clean=x0.float()+s*v0.float()
 local=(geom+light+material)*history
 active=pressure*p['contact']+emission*p['emission']
 impulse=active*(parent-clean)
 # The proposal is bounded relative to the same seed at this exact step.
 model=target.float()+s*velocity.float()-clean
 gate=(1.+(p['roll']-1.)*roll)*(1.+(p['slide']-1.)*slide)
 delta=(local+impulse+p['feedback']*model*history)*gate
 limit=p['step_limit']
 delta=delta*torch.where(roll>0,(.20+.80*gear.pow(2)),1.)
 delta=torch.where((memory>.08)|(old>0),0.,delta)
 support=support&((slide==0)|(emission>0))
 delta=delta*min(1.,.05+step/7.)
 support=support&((tau>=8)|(gear>.20))
 delta=delta-(delta*v0.float()).mean(1,keepdim=True)*v0.float()/(v0.float().square().mean(1,keepdim=True)+1.e-5)
 delta=torch.where(pressure>.01,impulse*.72+local*.08,delta)
 delta=(limit*torch.tanh(delta/limit))*support
 # Blend in clean-prediction space. At the final step, integrate toward the
 # proposed clean target rather than restoring all details to zero.
 schedule=.26+.74*stage
 desired=clean+schedule*delta
 # Anchor the new, lit assembly directly in clean prediction space.
 # Avoid roll timing by clock alone. Verify actual visible geometry as well.
 metal=(gear*2.8).clamp(0.,1.)*(1.-old)*(1.-memory)
 eligible=(tau>=8)&(tau<=12)&(contact<.003)&(old<.05)&support
 alpha=(0.96*metal.clamp(0.,1.)*eligible).float()
 desired=desired+alpha*(ref-desired)
 emit(log,event='direct',step=step,cover=int((alpha>0).sum()),peak=float(alpha.max()),
      added=float((alpha*(ref-clean-schedule*delta)).square().mean().sqrt()))
 target.copy_(torch.where(support,target,x0))
 new_v=((desired-target.float())/max(s,.0001)).to(velocity.dtype)
 velocity.copy_(torch.where(support,new_v,v0))
 off=torch.where(support,0.,(velocity-v0).abs()+(target-x0).abs()).max()
 emit(log,event='isolate',step=step,off_error=float(off),cells=int(support.sum()),digest=hashlib.sha256(path.read_bytes()).hexdigest(),
      active_memory=int(((memory>0)&support).sum()),innovation_rms=float(delta.square().mean().sqrt()),
      channel_sums=[float(v.abs().sum())for v in (geom,light,material,impulse)])
 if step==count-1:control=None
