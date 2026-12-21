"""Extract finite shot lists and compare same-clock contact geometry from multiple views."""
from pathlib import Path
import json, numpy as np
from restrike import audit
from printlab import D,Q,c
hero=['approach','part','pivot','hook','swing','turn','pull','out']
low=['scrub','roof','stop']
inserts=['wide-'+v for v in ['nw','ne','se','sw','end']]
groups={'square':inserts,'rushes':hero,'groundside':low,'witness':['witness'],'left':['left'],'right':['right']}
frames={'square':[i for i in range(6720,7020) if i%5],'rushes':range(6120,7680),'groundside':range(7020,7620),'witness':range(6720,7680,5),
        'left':range(1452,1536),'right':range(1452,1536)}

def read():
    deliveries={}
    contact={}
    glass=None
    for lens,tags in groups.items():
        indices=[];lines=[]
        for tag in tags:
            raw=(Q/tag/'shots.txt').read_text().splitlines()
            shots=[x.split() for x in raw if x.startswith('SHOT ')]
            assert len(shots)==int(next(x for x in raw if x.startswith('COMPLETE ')).split()[1]),tag
            ix=[int(x[1]) for x in shots]
            indices.extend(ix)
            dt=[float(x[2]) for x in shots]
            mode=tag not in hero[:3]
            assert 'FOUNDRY COUPLED '+str(mode) in raw
            counts=next(x for x in raw if x.startswith('FORGE BIND '))
            if mode:
                assert counts=='FORGE BIND [33, 33]'
                panes=[x.split()[2:5] for x in raw if x.startswith('FOUNDRY PANE ')]
                assert len(panes)==12
                if glass is None:glass=panes
                assert glass==panes
            deliveries[tag]=dict(n=len(ix),start=min(ix),last=max(ix),median_s=round(float(np.median(dt)),3),
                                 sum_shot_s=round(sum(dt),3),coupled=mode,bindings=json.loads(counts[11:]))
            lines.extend(x for x in raw if x.startswith('CLEARANCE '))
        assert sorted(indices)==list(frames[lens]),lens
        if lines:
            (Q/lens/'daily.log').write_text('\n'.join(lines)+'\n')
            contact[lens]=audit(lens)
    reference={r[0]:r for r in contact['rushes']}
    for lens,rows in contact.items():
        assert all(reference[r[0]]==r for r in rows),lens
    result=dict(shots=deliveries,total_images=sum(x['n']for x in deliveries.values()),
        sum_per_frame_s=round(sum(x['sum_shot_s']for x in deliveries.values()),3),
        pane_triangle_count=sum(int(x[1])for x in glass),pane_fracture_frame_count_source=glass,
        clearance_rows_match_at_shared_frames=True,physical_state=c.sha(D/'solve/state.npz'),
        material_state=c.sha(D/'solve/strain.npz'))
    print(result['total_images'],result['sum_per_frame_s'],result['pane_triangle_count'])
    (D/'evidence/render.json').write_text(json.dumps(result,indent=2)+'\n')
if __name__=='__main__':read()
