"""Can a good adjacent frame match hide long-baseline track loss? Read-only diagnostic."""
import json,runpy
from pathlib import Path
import cv2 as cv
import numpy as np
D=Path(__file__).resolve().parents[1]
S=runpy.run_path(str(D/'g12/old-surface.py'))
def reliable(row):
    return row['usable'] and row['inlier_fraction']>=.50 and row['excluded_fraction']<=.58
def run(stage,name):
    base=D/stage
    path=base/'outputs'/(name+'.mp4')
    meta=json.loads((base/'evidence/old-surface.json').read_text())
    ref=next(meta[k] for k in ('parent','candidate') if meta[k]['file']==path.name)
    assert S['sha256'](path)==ref['sha256']
    data=np.load(S['PANELS'])
    xy=data['xy'][:,data['names'].tolist().index('old_damage_door')]
    seq=cv.VideoCapture(str(path));images={}
    for n in range(39):
        ok,v=seq.read()
        assert ok
        if n>=31:images[n]=v
    seq.release()
    rows=[]
    for i in range(32,39):
        pair=[]
        for a,b in ((i-1,i),(i,i-1)):
            r=S['compare'](images[a],images[b],xy[a],xy[b])
            pair.append(dict(src=a,dst=b,reliable=reliable(r),p90=r.get('edge_chamfer_p90_px'),
                             inliers=r.get('inlier_fraction'),match=r.get('edge_match_fraction')))
        fixed=ref['comparisons'][i-32]
        assert fixed['frame']==i
        rows.append(dict(frame=i,bidirectional=all(r['reliable'] for r in pair),long_baseline=reliable(fixed),pair=pair))
    assert sum(r['long_baseline'] for r in rows)==ref['usable_comparisons']
    return dict(stage=stage,file=name,sha256=ref['sha256'],fixed=ref['usable_comparisons'],
        adjacent=sum(r['bidirectional'] for r in rows),
        local_only=[r['frame'] for r in rows if r['bidirectional'] and not r['long_baseline']],rows=rows)
if __name__=='__main__':
    results={}
    for i in range(12,16):
        g='g'+str(i)
        gate=json.loads((D/g/'evidence/gate.json').read_text())
        for role in ('parent','child'):
            n=gate[role]
            results[n]=r=run(g,n)
            print(n,r['fixed'],r['adjacent'],r['local_only'])
    (D/'g15/evidence/short-tracks.json').write_text(json.dumps(results,indent=2)+'\n')
