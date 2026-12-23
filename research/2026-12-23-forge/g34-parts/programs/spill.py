"""Measure post-VAE RGB spread on the same raw frame before any video compression.

This is deliberately a conservative diagnostic. Include the union of editable
cells at every time, a further 64-pixel margin, and exclude the padded rows.
Time-varying or exact receptive-field claims cannot be made from this test.
"""
from pathlib import Path
import sys,json,re,hashlib
import numpy as np
def take(tag):
    uid=re.search('[a-f0-9-]{36}',Path('logs',tag+'.receipt').read_text())[0]
    arr=Path(Path('ramdir').read_text().strip())/(uid+'.raw')
    assert arr.stat().st_size==331333632
    return np.memmap(arr,'u1','r',shape=(107,768,1344,3))[:96,72:-72]
def summary(grid,k,i):
    a,b=take('parent-'+str(i)),take(k+'-'+str(i))
    union=np.any(grid['parts']>0,axis=(0,1))|np.any(grid['contact']>0,axis=0)|np.any(grid[str(i)]>0,axis=0)
    expanded=np.lib.stride_tricks.sliding_window_view(np.pad(union,2), (5,5)).any(axis=(-2,-1))
    far=~expanded.repeat(32,0).repeat(32,1)[72:-72]
    assert far.shape==(624,1344) and far.mean()>.05
    rows=[]
    for t in range(96):
        d=np.abs(np.subtract(a[t],b[t],dtype=np.int16)).max(axis=2)
        m=d[far]
        rows.append([t,int((m>=4).sum()),int((m>=12).sum()),int(m.max()),float(m.mean())])
    return dict(index=i,pixels=int(far.sum()),columns=['frame','diff_ge4','diff_ge12','max','mean'],
                roll_max_fraction_ge4=max(r[1] for r in rows[31:39])/int(far.sum()),rows=rows)
if __name__=='__main__':
    k=sys.argv[1]
    assert k in ('parts','revise')
    fields=Path('clips',k+'-fields.npz')
    with np.load(fields,allow_pickle=False) as grid:
        print(json.dumps(dict(fields=hashlib.sha256(fields.read_bytes()).hexdigest(),
                              measurements=[summary(grid,k,i) for i in range(6)]),indent=1))
