"""Separate the pre-existing registration limit of the shot from synthesis effects."""
from audit import pr, D, P, F, np, put, sha
s=pr.surface
ctrl=np.genfromtxt(s.CONTROL,names=True,delimiter=',')
panels=np.load(s.PANELS)
idx=panels['names'].tolist().index('old_damage_door')
frames=np.array(s.WINDOW)
raw=ctrl['side_damage_history_m'][frames*5]
assert np.ptp(raw)<1.e-7
out=dict(frames=frames.tolist(),damage_m=raw.tolist(),control=sha(s.CONTROL))
for p in [F/'g10/outputs/motion.mp4',P/'guides/plain-in.mp4']:
    assert p.exists()
    result=s.assess(p,panels['xy'][:,idx],panels['confidence'][:,idx])
    out[p.name]=result
    print(p.name,result['usable_comparisons'],result['decision'])
put(D/'first/evidence/input-check.json',out)
