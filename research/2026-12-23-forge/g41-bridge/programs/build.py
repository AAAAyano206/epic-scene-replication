"""Emit a transport operator for the local H3 FL2VA runtime."""
from pathlib import Path
import json,hashlib,difflib
Q=Path(__file__).resolve().parents[1]
D=Q.parent
defaults=dict(vision=.30,light=.55,body=.24,hardware=.56,contact=.29,emission=.73,
              feedback=.23,step_limit=.38,roll=1.,slide=.52,old=.90,edge=.28)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def emit(name,cfg,ops,source=None):
    directory=Q if name=='bridge' else D/'g42-evolve'
    assert set(cfg)==set(defaults) and all(0<=v<=1.5 for v in cfg.values())
    base=D/'g35-revise/programs/revise.py'
    s=base.read_text().split(' p={')[0]
    assert s.count('def constrain')==1 and 'v0=torch' in s
    s=s.replace('# Two independent reference encodings: joint parent and newly rendered chassis.','# The main input is G38. Encode the old parent, measured structure and street independently.')
    s=s.replace("chassis=encode_aux('chassis')","chassis=encode_aux('asset')\n street=encode_aux('street')")
    s=s.replace("  parts=torch", """  memory=torch.from_numpy(data['memory'].reshape(-1,1))
  old=torch.from_numpy(data['old'].reshape(-1,1))
  parts=torch""")
    s=s.replace('angle,spark,contact)','angle,spark,contact,street,memory,old)').replace('angle,spark,contact=control','angle,spark,contact,street,memory,old=control')
    s+="""
 p=CONFIG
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
 TRANSFORM
 delta=(limit*torch.tanh(delta/limit))*support
 # Blend in clean-prediction space. At the final step, integrate toward the
 # proposed clean target rather than restoring all details to zero.
 schedule=.26+.74*stage
 desired=clean+schedule*delta
 target.copy_(torch.where(support,target,x0))
 new_v=((desired-target.float())/max(s,.0001)).to(velocity.dtype)
 velocity.copy_(torch.where(support,new_v,v0))
 off=torch.where(support,0.,(velocity-v0).abs()+(target-x0).abs()).max()
 emit(log,event='isolate',step=step,off_error=float(off),cells=int(support.sum()),digest=hashlib.sha256(path.read_bytes()).hexdigest(),
      active_memory=int(((memory>0)&support).sum()),innovation_rms=float(delta.square().mean().sqrt()),
      channel_sums=[float(v.abs().sum())for v in (geom,light,material,impulse)])
 if step==count-1:control=None
"""
    transforms={'collar':"delta=delta*torch.where(roll>0,(.20+.80*gear.pow(2)),1.)",
        'local-contact':"delta=torch.where(pressure>.01,impulse*.72+local*.08,delta)",
        'slide-lock':"support=support&((slide==0)|(emission>0))",
        'late-only':"delta=delta*min(1.,.05+step/7.)",
        'highpass':"delta=delta-.54*low(delta)*gear",
        'conservative':"delta=torch.where((memory>.08)|(old>0),0.,delta)",
        'trim-motion':"delta=delta-(delta*v0.float()).mean(1,keepdim=True)*v0.float()/(v0.float().square().mean(1,keepdim=True)+1.e-5)",
        'no-air':"support=support&((tau>=8)|(gear>.20))"}
    s=s.replace("CONFIG",repr(cfg)).replace("TRANSFORM","\n ".join(transforms[k] for k in ops) or '# Initial bounded transport.')
    dest=directory/'programs'/(name+'.py')
    compile(s,str(dest),'exec');dest.write_text(s)
    before=source or base
    diff=difflib.unified_diff(before.read_text().splitlines(True),s.splitlines(True),before.name,dest.name,n=0)
    (directory/'programs'/(name+'.diff')).write_text(''.join(diff))
    (directory/'evidence'/(name+'-revision.json')).write_text(json.dumps(dict(operators=ops,parameters=cfg,source=sha(before),module=sha(dest),fields=sha(Q/'evidence/fields.npz')),indent=1)+'\n')
if __name__=='__main__':emit('bridge',defaults,[])
