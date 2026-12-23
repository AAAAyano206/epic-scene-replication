"""Generate a new local SGLang constraint module, keeping the original paired state cache."""
import difflib,hashlib,json
from pathlib import Path
G=Path(__file__).resolve().parents[1]
D=G.parent
DEFAULT=dict(metal=.985,projection=.68,innovation=.09,skin=1.,near=.0,temporal=.0,
             stretch=1.,orthogonal=1.,detail=0.,contact=0.,lamp=0.,history=0.)
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def folder(n):return D/{'split':'g43-motion','finish':'g44-surface'}.get(n,'g46-evolve')
def emit(name,prior,cfg,ops):
    assert name in ['split','finish','tune','refine'] and cfg.keys()==DEFAULT.keys()
    assert all(0<=v<=2.0 for v in cfg.values())
    path=folder(name)
    for a in ['programs','evidence']:(path/a).mkdir(exist_ok=True,parents=True)
    f=D/'g42-evolve/programs/direct.py'
    a=f.read_text()
    a=a[:a.index(' # The main input is G38.')]+"""
 # Keep the same encoded G38 plate for the paired residual. Seed is scoped in H3.
 atlas=HOME/'clips'/'zones.npz'
 with np.load(atlas,allow_pickle=False)as data:
  zones={k:torch.from_numpy(data[k].copy())for k in data.files}
 base=HOME/'clips'/'split.mp4'
 file=Path((HOME/'ramdir').read_text().strip())/('lit-'+str(DEVICE)+'.npy')
 if spec['clip']=='split.mp4':
  with file.open('xb')as stream:np.save(stream,rows.float().cpu().numpy())
 original=torch.from_numpy(np.load(file,allow_pickle=False))
 assert original.shape==rows.shape
 emit(log,event='fields',digest=hashlib.sha256(atlas.read_bytes()).hexdigest(),
      base=hashlib.sha256(base.read_bytes()).hexdigest(),latent=hashlib.sha256(file.read_bytes()).hexdigest())
 control=(rows,maps,t,h,w,log,spec,original,zones)

"""+a[a.index('@torch.inference_mode()\ndef constrain'):a.index(' p={')]
    a=a.replace('parent,chassis,parts,angle,spark,contact,street,memory,old=control','original,zones=control')
    a+=r"""
 p=CONFIG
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
 material=ref-surface
 # Local model contribution is bounded, and no decoded pixels are composited.
 residual=.42*torch.tanh((guessed-clean)/.42)
 OPERATORS
 m=(metal*p['metal']).clamp(0.,1.)*(~barrier)
 b=((skin+p['near']*metal).clamp(0.,1.)*p['skin'])*(~barrier)
 geo=texture-p['projection']*strip(texture)
 color=material-p['orthogonal']*strip(material)
 mix=expand(m)*geo+expand(b+m*(1.-b.clamp_max(1.)))*color
 mix=mix+p['innovation']*expand(torch.maximum(m,b.clamp_max(1.)))*(residual-strip(residual))
 support=expand(((m>0)|(b>0)).float()).bool()
 # Full replay outside channels of an eligible subcell, including momentum.
 desired=clean+mix*(.75+.25*(1.-stage))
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
"""
    functions={
    'recenter':"""texture=texture-p['detail']*packed(F.avg_pool2d(plane(texture).permute(0,3,1,2),3,1,1,count_include_pad=False).permute(0,2,3,1))""",
    'core':"""metal=(metal*p['stretch']).clamp(0,1)*torch.where(z['alloy']>.07,1.,.12)""",
    'hold-slide':"""skin=skin*torch.where(tau>=15,p['history'],1.)""",
    'roof-buffer':"""skin=skin*(1.-F.max_pool2d(z['impact'].reshape(t,h,w,2,2).permute(0,1,3,2,4).reshape(t,1,h*2,w*2),5,1,2).reshape(t,h,2,w,2).permute(0,1,3,2,4).reshape(-1,4).clamp(0,1))""",
    'temporal':"""metal=metal*torch.where((tau==8)|(tau==12),p['temporal'],1.)""",
    'metals-only':"""skin=skin*z['alloy'].clamp(0.,1.)""",
    'gain':"""metal=torch.where(metal>.04,(metal*p['stretch']).clamp(0.,1.),metal)""",
    'lambert':"""material=(1.-p['lamp'])*material+p['lamp']*packed(F.avg_pool2d(plane(material).permute(0,3,1,2),3,1,1,count_include_pad=False).permute(0,2,3,1))""",
    'tangent':"""texture=texture+(p['contact']*z['alloy'].mean(-1,keepdim=True))*strip(texture)""",
    'cut-halo':"""metal=metal.square()""",
    }
    a=a.replace('CONFIG',repr(cfg)).replace('OPERATORS','\n '.join(functions[k]for k in ops)or '# No adaptive operators yet.')
    dest=path/'programs'/(name+'.py')
    compile(a,str(dest),'exec')
    dest.write_text(a)
    parent=folder(prior)/'programs'/(prior+'.py') if prior else f
    diff=difflib.unified_diff(parent.read_text().splitlines(True),a.splitlines(True),parent.name,dest.name,n=0)
    (dest.with_suffix('.diff')).write_text(''.join(diff)or '# Same sampler, different input video.\n')
    record=dict(module=sha(dest),source=sha(parent),config=cfg,operators=ops,zones=sha(G/'evidence/zones.npz'),reference='G38' if name=='split' else 'G44')
    (path/'evidence'/(name+'-revision.json')).write_text(json.dumps(record,indent=1)+'\n')
if __name__=='__main__':
    emit('split',None,DEFAULT,[])
    emit('finish','split',DEFAULT,[])
