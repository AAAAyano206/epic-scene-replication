"""Industrial spur with earlier braking and a second bend, without the interception cue."""
from chicane import W,H,contact_solver,pickup_solver
import json,numpy as np,sys
_,world=contact_solver.install_model_patch()
cfg=json.loads((H/'contact/config.json').read_text())
options=dict(early=144,speed=22.4,bendspeed=12.,sep=3.55,lead=.5,diverge=-.2)
if len(sys.argv)>1:options.update(early=float(sys.argv[1]),bendspeed=float(sys.argv[2]))
m=world.World(W/'contact/final/contact.so',dict(options,exit=cfg['exit_assist']))
m.reset();m.set_pair(cfg['interceptors'])
m.op[:6,1:3]+=90.
z=m.advance(64,True)
events=[r for r in m.events() if r['t']<49.]
print([(r['t'],r['a'],r['b'],r['impulse']) for r in events][:9])
for k in range(6,49,2):print(k,m.pose[k*120,[0,1,2],:2].round().astype(int).flatten())
if len(sys.argv)>1:sys.exit()
m.export(W/'mill-solve/source',z)
(H/'evidence/mill-solve.json').write_text(json.dumps(dict(parameters=options,delay_s=90,events=events),indent=2)+'\n')
