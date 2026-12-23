"""Compare full-resolution uncompressed frames before transfer encoding."""
import json,re,sys
from pathlib import Path
import numpy as np
from collections import Counter
def source(name):
    task=re.search(r'[a-f0-9-]{36}',Path('logs',name+'.receipt').read_text())[0]
    return np.memmap(Path(Path('ramdir').read_text().strip())/(task+'.raw'),'u1','r',shape=(107,768,1344,3))[:96,72:-72]
def scan(kind,i):
    a,b=source('anchor-'+str(i)),source(f'{kind}-{i}')
    f='guard' if kind=='guard' else 'fusion'
    zone=np.load('clips/'+f+'-zones.npz')[str(i)]>0
    footprint=zone.any(0)
    # Conservative spatial bound, union over all latent times. No assumed VAE timing.
    canvas=footprint.repeat(32,0).repeat(32,1)[72:-72]
    peak=json.loads(Path('peak.json').read_text())[i]
    x,y=np.round(peak['center'] or [0,0]).astype(int)
    rows=[]
    for frame in range(96):
        err=np.abs(a[frame].astype(np.int16)-b[frame])
        delta=err.max(2)
        rows.append(dict(frame=frame,mae=float(err.mean()),maximum=int(delta.max()),
              changed=int((delta>0).sum()),over4=int((delta>4).sum()),
              outside_over4=int(((delta>4)&~canvas).sum())))
    def warmth(rgb):
        r,g,b=rgb.astype('i').transpose(2,0,1)
        return int(((r>=205)&(r>b+55)&(g>b+15)&(r+10>=g)).sum())
    def crop(z):return z[peak['frame'],max(0,y-28):y+29,max(0,x-28):x+29]
    return dict(kind=kind,index=i,scope=int(zone.sum()),screen_coverage=float(canvas.mean()),
        roll_max=max(r['maximum']for r in rows[31:39]),n_roll_over4=sum(r['over4']for r in rows[31:39]),
        first_over4=next((r['frame']for r in rows if r['over4']),None),
        outside_over4=sum(r['outside_over4']for r in rows),total_over4=sum(r['over4']for r in rows),
        peak_window=[peak['frame'],int(x),int(y)],parent_warm=warmth(crop(a)),candidate_warm=warmth(crop(b)),rows=rows)
if __name__=='__main__':
    kind=sys.argv[1]
    print(json.dumps([scan(kind,i)for i in range(0 if kind=='guard' else 3,6)],indent=1))
