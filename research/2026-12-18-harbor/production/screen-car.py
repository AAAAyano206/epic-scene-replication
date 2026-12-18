"""Let the first two patrol cars brake behind the haul instead of hitting the hero trucks."""
from chicane import W,H,contact_solver,pickup_solver
from pathlib import Path
import sys,json,numpy as np
_,world=contact_solver.install_model_patch()
cfg=json.loads((H/'contact/config.json').read_text())
m=world.World(W/'contact/final/contact.so',{'exit':cfg['exit_assist']})
def take(bl,br):
    m.reset();m.set_pair(cfg['interceptors'])
    m.op[:2]=np.array([[-np.pi/2,3+bl,6.56+bl,16],[np.pi/2,3.1+br,6.63+br,16]])
    z=m.advance(64,True)
    return z,[e for e in m.events() if e['t']<11.7]
if len(sys.argv)==1:
    for v in np.arange(.4,1.26,.1):
        z,hits=take(v,v+.03)
        print(round(v,2),' '.join('%s-%s/%d@%.2f'%(r['a'],r['b'],r['impulse'],r['t'])for r in hits))
else:
    v=float(sys.argv[1]);z,hits=take(v,v+.03)
    assert not any({'gold','blue','vault'}.intersection([r['a'],r['b']]) for r in hits)
    assert any(r['impulse']>4000 for r in hits)
    m.export(W/'pursuers/source',z)
    (H/'evidence/pursuers.json').write_text(json.dumps(dict(delay=[v,v+.03],events=hits),indent=2)+'\n')
    print(m.pose[np.arange(6,16)*120,3:7,:2].round().astype(int).reshape(-1,8))
