"""Quantify cross-platform drift of the local recomputation against the actual renderer input."""
from pathlib import Path
import sys,hashlib,json,numpy as np
here=Path(__file__).resolve().parent
raw=here/'glass-120hz.npz'
gpu=Path(sys.argv[1])
def digest(p):
    with p.open('rb')as f:return hashlib.file_digest(f,'sha256').hexdigest()
report=dict(local=digest(raw),renderer=digest(gpu),equal=[],delta={})
with np.load(raw)as a,np.load(gpu)as b:
    assert set(a.files)==set(b.files)
    for k in a.files:
        x,y=a[k],b[k]
        assert x.shape==y.shape and x.dtype==y.dtype
        if x.tobytes()==y.tobytes():
            report['equal'].append(k);continue
        delta=np.abs(x-y)
        report['delta'][k]=dict(absolute_max=float(delta.max()),changed=int(np.count_nonzero(delta)),elements=int(x.size))
print(report['delta'])
(here.parent/'evidence/glass-cross-check.json').write_text(json.dumps(report,indent=2)+'\n')
