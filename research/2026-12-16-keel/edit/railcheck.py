"""Recheck every visible position of the six detached assemblies and document the reshoot."""
from pathlib import Path
import sys,json,hashlib
import numpy as np
from retakes import get,cv
here=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(here/'scene'))
from coachwork import TRIM
def survey(file):
    data=np.load(file);v=data['vertices']
    result=[]
    for j,k in enumerate(data['spawn']):
        q=v[k:,j].astype(float);ax=.5*(q[:,[4,2,1],0]-q[:,0:1,0])
        local=np.unique(TRIM[j].reshape(-1,3),axis=0)
        extent=np.einsum('ij,kj->ik',ax,local)+q[:,:,0].mean(1,keepdims=True)
        bad=np.flatnonzero((extent.min(1)<-8.24)|(extent.max(1)>4.57))
        result.append(dict(part=j,mesh_left_m=float(extent.min()),mesh_right_m=float(extent.max()),
                           outside_count=int(len(bad)),first_outside=int(k+bad[0])if len(bad)else None,
                           centres_at_1440_m=v[1440,j].mean(0).astype(float).tolist()))
    return dict(sha256=hashlib.sha256(file.read_bytes()).hexdigest(),pieces=result)
def report(old):
    out={'pass5':survey(old/'landing.npz'),'pass6':survey(here/'scene/landing.npz')}
    assert sum(r['outside_count']>0 for r in out['pass5']['pieces'])==3
    assert sum(r['outside_count'] for r in out['pass6']['pieces'])==0
    (here/'evidence/guardrail.json').write_text(json.dumps(out,indent=2)+'\n')
    if not (here/'screen/native.mp4').exists():return
    rows=[]
    for n,x,y in [(1312,960,150),(1392,960,60),(1440,960,0),(2149,422,372)]:
        row=[]
        for folder,label in [(old,'05'),(here,'06')]:
            a=get(folder,'native',n)[y:y+480,x:x+960]
            frame=cv.resize(a,(768,384),interpolation=cv.INTER_AREA)
            bar=np.full((34,768,3),20,dtype='uint8')
            cv.putText(bar,f'PASS {label}     120 fps     {n:04d}',(16,23),0,.54,(238,238,238),1,cv.LINE_AA)
            row.append(np.vstack((bar,frame)))
        rows.append(np.hstack(row))
    cv.imwrite(str(here/'evidence/rails.jpg'),np.vstack(rows),[cv.IMWRITE_JPEG_QUALITY,95])
if __name__=='__main__':report(Path(sys.argv[1]))
