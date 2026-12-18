"""Continue the same complete solve into the last 21 seconds of the story."""
from chicane import W,H,contact_solver,pickup_solver
from pathlib import Path
import json,numpy as np,hashlib
_,world=contact_solver.install_model_patch()
cfg=json.loads((H/'contact/config.json').read_text())
m=world.World(W/'contact/final/contact.so',{'exit':cfg['exit_assist']})
m.reset();m.set_pair(cfg['interceptors'])
pickup_solver.add_final_bend_separation(m,float(cfg['final_bend_extra_separation_m']))
# Append the same tangent beyond the original road. Preserve all original controls.
last=m.road[-1].copy()
extra=np.arange(2.,480.,2.)
m.road=np.concatenate([m.road,last+np.c_[extra,0*extra,extra]])
base=np.arange(len(m.ctrl))
s=np.arange(len(m.ctrl),round(m.road[-1,2]*20)+20)*.05
new=m.ctrl[-1:,:].repeat(len(s),axis=0)
for j,lead in [(0,20),(2,20),(6,21),(8,21)]:new[:,j]=last[0]+s-last[2]+lead
m.ctrl=np.vstack((m.ctrl,new))
m.advance(85,True)
pose=m.pose[:,[1,0,2,*range(3,13)]].copy()
pose[:,:,[3,5]]=np.unwrap(pose[:,:,[3,5]],axis=0)
old=np.load(W/'bend10/physics/state.npz')
prefix=pose[:7681].astype(old['state'].dtype)
identical=np.array_equal(old['state'],prefix)
print('same',identical,'max',abs(prefix-old['state']).max(),flush=True)
assert identical
out=W/'outbound';out.mkdir(exist_ok=True)
clip=pose[7680:].astype('f')
track=m.rope[7680:,:2][:,::-1].astype('f')
print('tension,expect',track[0],old['tension'][-1],'last state',clip[-1,:3,:2])
assert np.allclose(track[0],old['tension'][-1],rtol=.001)
print('lane',clip[:,:2,1].min(0),clip[:,:2,1].max(0))
print('velocity',clip[:,:2,10].min(0),clip[:,:2,10].max(0))
np.savez_compressed(out/'state.npz',names=old['names'],state=clip,tension=track,hz=120)
(out/'events.json').write_text('[]\n')
report=dict(whole_simulation_seconds=85,hz=240,export_hz=120,first_7681_identical=identical,source_seconds=[64,85],first=clip[0,:3,:].tolist(),last=clip[-1,:3,:].tolist(),events=[r for r in m.events() if r['t']>64],sha256=hashlib.sha256((out/'state.npz').read_bytes()).hexdigest())
(H/'evidence/outbound.json').write_text(json.dumps(report,indent=2)+'\n')
