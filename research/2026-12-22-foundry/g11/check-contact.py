"""Separate added roof locations from locations sharing rear-body coordinates."""
import json,numpy as np
from pathlib import Path
D=Path(__file__).resolve().parent
def read(p):return json.loads(p.read_text())
def audit():
    z=np.load(D/'programs/evolve.attn.npz')
    jobs=read(D/'evidence/jobs.json')
    previous=read(D.parent/'g8/evidence/jobs.json')['anchor']
    contact=read(D/'programs/contact.json')
    trace=jobs['evolve']['internal']
    assert len(trace)==33 and all(x['program']==contact['program'] for x in trace)
    assert all(x['program']==previous['internal'][0]['program'] for x in jobs['ref11']['internal'])
    count=contact['geometry']['previous_rows']
    groups={}
    for idx in np.unique(z['contact'][:,0]):
        row=int(z['rows'][idx])
        x,y=row%42*32,(row//42)%24*32-72
        v=[t['by_cell'][str(row)] for t in trace]
        groups[row]=dict(stamp=int(z['stamp'][idx]),pixel_box=[x,y,x+32,y+32],
            parent_part=['wheel','rear','roof','old_damage'][z['part'][idx]] if idx<count else None,
            count=sum(k>0 for k in v),peak=max(v))
    report=dict(rerun_equal=jobs['ref11']['output']==previous['output'],
        same_program=previous['internal'][0]['program']==jobs['ref11']['internal'][0]['program'],
        same_state=previous['internal'][0]['state']==jobs['ref11']['internal'][0]['state'],
        cells=groups)
    print(report)
    (D/'evidence/cells.json').write_text(json.dumps(report,indent=2)+'\n')
    assert report['same_program'] and report['same_state'] and any(v['count'] for v in groups.values() if v['parent_part'] is None)
if __name__=='__main__':audit()
