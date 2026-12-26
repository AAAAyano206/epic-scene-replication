"""Compute scores locally. The training hosts never see the test photographs."""
import cv2 as cv,numpy as np,json,hashlib,sys
from pathlib import Path
root,out=map(Path,sys.argv[1:3])
scores={}
for road in ['arc','lane']:
    for tag in ['low','wide']:
        name=road+tag;rows=[]
        for p in sorted((root/road/'test').glob('??.png')):
            ref=cv.imread(str(p));est=cv.imread(str(out/name/'pred'/p.name))
            assert est.shape==ref.shape==(600,800,3)
            error=est.astype(float)-ref
            rows.append(dict(station=p.stem,reference_sha256=hashlib.sha256(p.read_bytes()).hexdigest(),
             psnr=float(10*np.log10(255**2/np.mean(error**2))),mae=float(np.abs(error).mean()),
             road_mae=float(np.abs(error[400:]).mean()),sky_mae=float(np.abs(error[:200]).mean())))
        assert len(rows)==6
        scores[name]=dict(rows=rows,means={k:float(np.mean([w[k]for w in rows])) for k in ['psnr','mae','road_mae','sky_mae']})
        print(name,[round(x,4) for x in scores[name]['means'].values()])
(Path(__file__).resolve().parents[1]/'log'/'streets.json').write_text(json.dumps(scores,indent=1)+'\n')
