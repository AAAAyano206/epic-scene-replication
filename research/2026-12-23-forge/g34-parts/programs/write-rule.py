"""Emit independent controls in the H3 denoiser. Each path uses a physically distinct input."""
from pathlib import Path
import hashlib,json,sys,difflib,numpy as np
D=Path(__file__).resolve().parents[2]
Q=D/'g34-parts'
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def write(folder,kind,params):
    config=Q/'evidence/surface.npz'
    with np.load(config)as surface,np.load(Q/'evidence/sparks.npz')as sparks:
        data=dict(parts=surface['parts'],angle=surface['angle'],contact=surface['contact'])
        for i in range(6):data[str(i)]=sparks[str(i)]
        zones=folder/'evidence/fields.npz'
        np.savez_compressed(zones,**data)
    original=D/'rsi/candidate.py'
    source=original.read_text()
    assert 0<=max(params.values())<=1.4 and min(params.values())>=0
    begin="""
 # Two independent reference encodings: joint parent and newly rendered chassis.
 def encode_aux(label):
  video=HOME/'clips'/(label+'.mp4')
  with open(video.with_suffix('.rgb'),'rb') as handle:
   a=np.fromfile(handle,dtype='u1').reshape(107,768,1344,3)
  aux,tt,hh,ww=minimax_h3_encode_reference_video_rows(stage.video_vae,a,stage.vae_arch_config)
  assert (tt,hh//2,ww//2)==(t,h,w)
  emit(log,event='aux',source=label,digest=hashlib.sha256(video.read_bytes()).hexdigest())
  return aux
 parent=encode_aux('parent')
 chassis=encode_aux('chassis')
 fields=HOME/'clips'/(Path(spec['clip']).stem+'-fields.npz')
 with np.load(fields,allow_pickle=False) as data:
  parts=torch.from_numpy(data['parts'].reshape(4,-1,1))
  angle=torch.from_numpy(data['angle'].reshape(-1,1))
  spark=torch.from_numpy(data[spec['name'].split('-')[-1]].reshape(-1,1))
  contact=torch.from_numpy(data['contact'].reshape(-1,1))
 emit(log,event='fields',digest=hashlib.sha256(fields.read_bytes()).hexdigest())
 control=(rows,maps,t,h,w,log,spec,parent,chassis,parts,angle,spark,contact)
"""
    source=source.replace(' control=(rows,maps,t,h,w,log,spec)',begin)
    source=source.replace(' rows,maps,t,h,w,log,spec=control',' rows,maps,t,h,w,log,spec,parent,chassis,parts,angle,spark,contact=control')
    block="""
 # Replay the exact incoming state and velocity outside the editable supports.
 path=Path((HOME/'ramdir').read_text().strip())/str(spec['seed'])/f'{step:02d}.npz'
 with np.load(path,allow_pickle=False) as src:
  x0=torch.from_numpy(src['x']).view(target.dtype).reshape_as(target).to(target.device)
  v0=torch.from_numpy(src['v']).view(velocity.dtype).reshape_as(velocity).to(velocity.device)
 p=PARAMS
 tyre,glass,paint,gear=parts.to(target.device).unbind(0)
 angle,spark,contact=[x.to(target.device) for x in (angle,spark,contact)]
 # Damage/contact protection takes precedence. Emission has its own late schedule.
 spark=spark*(contact<.003).float()*p['spark']
 body=(tyre*p['tyre']+glass*p['glass']*(.50+.5*angle)+paint*p['paint'])*stage
 mech=gear*p['gear']*min(1.,stage*1.7)
 strike=contact.pow(.7)*p['contact']*stage
 support=(tyre*p['tyre']+glass*p['glass']+paint*p['paint']+gear*p['gear']+spark+contact*p['contact'])>0
 target.copy_(torch.where(support,target,x0))
 # Drive the mechanical region toward the actual new chassis. For lighting,
 # transport only the difference of the two clean physical encodings.
 parent=parent.to(target.device,dtype=torch.float32)
 chassis=chassis.to(target.device,dtype=torch.float32)
 predicted=target.float()+s*velocity.float()
 clean0=x0.float()+s*v0.float()
 diff=ref-parent
 low=F.avg_pool2d(diff.reshape(t,h,w,-1).permute(0,3,1,2),3,1,1,count_include_pad=False).permute(0,2,3,1).reshape_as(diff)
 appearance=clean0+(diff-.24*low).clamp(-1.2,1.2)
 est=predicted+body.clamp(0.,1.)*(appearance-predicted)
 est=est+mech.clamp(0.,1.)*(chassis-est)
 est=est+strike.clamp(0.,1.)*(parent-est)
 # Exclude the actual road-contact patch; no rendered RGB is overwritten.
 strength=(spark*min(1.,stage*2.5)).clamp(0.,1.)
 est=est+strength*(parent-est)
 velocity.add_(((est-predicted)/max(s,1e-6)).to(velocity.dtype))
 velocity.copy_(torch.where(support,velocity,v0))
 off=torch.where(support,0.,(velocity-v0).abs()+(target-x0).abs()).max()
 emit(log,event='isolate',step=step,off_error=float(off),cells=int(support.sum()),digest=hashlib.sha256(path.read_bytes()).hexdigest(),channel_sums=[float(x.sum()) for x in [body,mech,strike,strength]])
"""
    source=source.replace(' if step==count-1:control=None',block.replace('PARAMS',repr(params))+' if step==count-1:control=None')
    assert 'encode_aux' in source and 'channel_sums' in source
    dst=folder/'programs'/(kind+'.py')
    compile(source,dst.name,'exec');dst.write_text(source)
    (folder/'programs/revision.diff').write_text(''.join(difflib.unified_diff(original.read_text().splitlines(True),source.splitlines(True),'candidate.py',dst.name,n=0)))
    record=dict(base=sha(original),settings=params,module=sha(dst),fields=sha(zones),gate=sha(D/'g27-anchor/programs/gate.py'),score=sha(D/'g33-parent/programs/score.py'))
    (folder/'evidence/revision.json').write_text(json.dumps(record,indent=1)+'\n')
if __name__=='__main__':
    write(Q,'parts',dict(tyre=.47,glass=.62,paint=.36,gear=.64,spark=.96,contact=.38))
