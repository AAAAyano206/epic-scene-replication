"""Measure the actual decoded response in each physical region, for paired seeds."""
from pathlib import Path
import json,cv2,numpy as np
d=Path(__file__).resolve().parents[1];f=d/'frames'
stats={}
for a,b,ids in [('r20','r21',range(1,9)),('seed20','seed21',[1,3,4,8]),('r21','r22',range(1,9)),('r21','r23',range(1,9)),('r24','r25',range(1,9))]:
    if not (f/b).exists() or not (f/a).exists():continue
    result={};maps={'tire':[7],'leather_stitch':[10],'friction':[12],'holes':[15],'paint':[2],'steering':[21],'caliper':[6],'letters':[39,40]}
    for i in ids:
        def sample(name):
            file=f/name/f'{i:02}.png'
            return cv2.imread(str(file)).astype('f'),json.loads(file.with_suffix('.json').read_text())
        aa,aa_meta=sample(a);bb,bb_meta=sample(b)
        assert all(aa_meta[k]==bb_meta[k] for k in ['seed','source_sha256','model','view'])
        m=cv2.imread(str(f/aa_meta['source']/f'material{i}.png'),-1)
        delta=np.abs(aa-bb).mean(-1)
        for k,idx in maps.items():
            vals=delta[np.isin(m,idx)]
            if vals.size:result.setdefault(k,[]).append(vals)
    stats[a+'-'+b]={k:dict(n=len(x),mean=round(float(x.mean()),3),p95=round(float(np.percentile(x,95)),3)) for k,y in result.items() for x in [np.concatenate(y)]}
print([(k,{z:o['mean'] for z,o in v.items()}) for k,v in stats.items()])
(d/'log/parts.json').write_text(json.dumps(stats,indent=1)+'\n')
