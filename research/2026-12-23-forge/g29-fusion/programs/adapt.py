"""Use only development vetoes to revise allowed support and control strength."""
from pathlib import Path
import numpy as np,json,sys,hashlib
D=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(D/'g28-guard/programs'))
from build import create,h
from optimize import costs
Q=D/'g29-fusion'
def adapt():
    prev=D/'g28-guard/evidence'
    decisions=json.loads((prev/'gate.json').read_text())['pairs'][:3]
    assert all(p['stage']=='development' for p in decisions)
    votes={key:sum(key in r['veto'] for r in decisions)for key in set(k for p in decisions for k in p['veto'])}
    raw=json.loads((prev/'rgb.json').read_text())[:3]
    leak=any(p['matched_roll_frames']!=8 for p in raw)
    wobble=any(votes.get(k) for k in ['precontact-change','roll-repaint','roll'])
    support_loss=any(votes.get(k) for k in ['outside-peak','outside-total','lost-contact-warmth'])
    nonlocal_loss=any(votes.get(k) for k in ['slide','vault','car','wheel','new-edges','temporal'])
    motion=leak or wobble
    begin=16 if motion else 13
    strength=.35 if nonlocal_loss else .6
    guards=np.load(prev/'zones.npz')
    tyre=np.load(Q/'evidence/tyres.npz')['mask']
    zones={};records=[]
    for i in range(3,6):
        z=guards[str(i)].copy()
        if support_loss:z*=.55
        z[:begin]=0.
        z=np.maximum(z,np.clip(tyre*.85,0,.60))
        zones[str(i)]=z
        records.append([i,int((z>0).sum()),int((tyre>0).sum())])
    np.savez_compressed(Q/'evidence/zones.npz',**zones)
    rules=dict(earliest=begin,gain=strength,slope=1.6 if nonlocal_loss else 2.5,dev_veto_counts=dict(sorted(votes.items())),
        rollback_early=motion,reduce_exclusion=support_loss,wheels=records,development_indices=[0,1,2])
    create(Q,'fusion',rules)
    p=Q/'programs/fusion.py'
    previous=p.read_text()
    s=previous.replace("str(spec['clip'])=='fusion.mp4'","str(spec['clip']) in ('neutral.mp4','tyre.mp4')")
    assert previous!=s
    compile(s,'fusion.py','exec');p.write_text(s)
    import difflib
    (Q/'programs/revision.diff').write_text(''.join(difflib.unified_diff((D/'rsi/candidate.py').read_text().splitlines(True),s.splitlines(True),'rsi/candidate.py','fusion.py',n=1)))
    j=Q/'evidence/revision.json';data=json.loads(j.read_text());data['program']=h(p);j.write_text(json.dumps(data,indent=2)+'\n')
    print(rules)
if __name__=='__main__':adapt()
