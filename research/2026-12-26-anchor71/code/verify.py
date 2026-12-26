"""Check all recorded silhouettes against R70 and measure post-handoff PNG differences."""
import json
from pathlib import Path
import numpy as np
import cv2 as cv
root=Path(__file__).resolve().parents[1]
def load(f):return json.loads(f.read_text())
def row(shots):return [(s['station'],s['angle'],s['mask_id'])for s in shots]
report={}
for street,suffix in [('arc',''),('lane','-lane')]:
    baseline=root.parent/'2026-12-26-observer59'/'log'/('r70'+suffix+'.json')
    reference=row(load(baseline)['shots'])
    assert len(reference)==6
    matched=[]
    for f in sorted((root/'log').glob('r7[1-7]*.json')):
        if f.stem.endswith('-lane')!=bool(suffix):continue
        assert row(load(f)['shots'])==reference, f.name
        matched.append(f.stem)
    assert len(matched)==29
    plan=load(root/'log'/f'plan-{street}.json')
    assert plan['ok'] and not plan['fallback']
    changes={}
    for a,b in [('r72','r73'),('r72-hard','r73-hard'),('r75-independent','r75'),
                ('r76-single','r76'),('r76-alt-single','r76-alt'),
                ('r77-paint','r77-paint-world'),('r77-open','r77')]:
        result=[]
        for i in range(6):
            l,r=[cv.imread(str(root/'frames'/(name+suffix)/('%02d.png'%(i+1)))) for name in (a,b)]
            assert l.shape==r.shape==(600,800,3)
            n=int(np.any(l!=r,axis=2).sum())
            assert (n==0)==(i in plan['levels'][0]),(a,b,i,n)
            result.append(n)
        changes[b+suffix]=result
    report[street]=dict(r70=reference,matching_groups=matched,output_changed_pixels=changes)
    print(street,len(matched),changes['r77'+suffix])
(root/'log/consistency.json').write_text(json.dumps(report,indent=1)+'\n')
