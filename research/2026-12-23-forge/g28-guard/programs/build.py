"""Produce a restricted sampler from measured thresholds, scopes and a frozen reference."""
from pathlib import Path
import json,hashlib,difflib,sys
D=Path(__file__).resolve().parents[2]
def h(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def create(q,name,settings):
    source=D/'rsi/candidate.py';orig=source.read_text()
    guard=f""" # The original trajectory is immutable. An inactive cell gets its own
 # incoming state and velocity, even when attention in active cells changes.
 path=Path((HOME/'ramdir').read_text().strip())/str(spec['seed'])/f'{{step:02d}}.npz'
 coord=int(spec['name'].split('-')[-1])
 assert str(spec['clip'])=='{name}.mp4' and (t,h,w)==(32,24,42)
 with np.load(path,allow_pickle=False) as src:
  x0=torch.from_numpy(src['x']).view(target.dtype).reshape_as(target).to(target.device)
  v0=torch.from_numpy(src['v']).view(velocity.dtype).reshape_as(velocity).to(velocity.device)
 with np.load(HOME/'clips/{name}-zones.npz',allow_pickle=False) as z:
  edit=torch.from_numpy(z[str(coord)]).to(target.device).reshape(-1,1)
 assert not edit[:{settings['earliest']}*h*w].any()
 support=(edit>0)
 target.copy_(torch.where(support,target,x0))
 # Move only the allowed local estimates toward the clean physical reference.
 # The last denoising steps release contact detail smoothly.
 blend=edit*{settings['gain']:.6f}*min(1.,{settings['slope']:.6f}*stage)
 residual=ref-(target.float()+s*velocity.float())
 velocity.add_((blend*residual/max(s,1e-6)).to(velocity.dtype))
 velocity.copy_(torch.where(support,velocity,v0))
 off=torch.where(support,0.,(velocity-v0).abs()+(target-x0).abs()).max()
 emit(log,event='isolate',step=step,off_error=float(off),cells=int(support.sum()),digest=hashlib.sha256(path.read_bytes()).hexdigest())
"""
    new=orig.replace(' if step==count-1:control=None',guard+' if step==count-1:control=None')
    assert new!=orig and (q/'evidence/zones.npz').is_file()
    compile(new,name+'.py','exec')
    p=q/'programs'/(name+'.py');p.write_text(new)
    (q/'programs/revision.diff').write_text(''.join(difflib.unified_diff(orig.splitlines(True),new.splitlines(True),'rsi/candidate.py',name+'.py',n=1)))
    log=dict(name=name,rules=settings,base=h(source),program=h(p),zones=h(q/'evidence/zones.npz'),
       gate=h(D/'g27-anchor/programs/gate.py'),review=h(D/'g27-anchor/programs/review.py'))
    (q/'evidence/revision.json').write_text(json.dumps(log,indent=2)+'\n')
if __name__=='__main__':
    q=D/'g28-guard'
    best=json.loads((q/'evidence/search.json').read_text())['chosen']
    create(q,'guard',dict(earliest=13,gain=min(.95,.75+best['mean'][0]),slope=2.5,
                          selected=best['params'],source='development-only search from the three historical seeds'))
