"""Check image-space effects against the actual WorldMax order, including negative controls."""
from pathlib import Path
import cv2 as cv,numpy as np,json,sys
root=Path(__file__).resolve().parents[1];p=Path(sys.argv[1])
summary={}
for road in ['arc','lane']:
    plan=json.loads((root/'log'/('plan-'+road+'.json')).read_text())
    assert plan['ok'] and not plan['fallback']
    free=plan['levels'][0]
    for a,b in [('bounded','boundedworld'),('detail','world')]:
        v=[]
        for i in range(6):
            im=[cv.imread(str(p/(q+road)/('%02d.png'%(i+1)))) for q in (a,b)]
            d=np.abs(im[0].astype(float)-im[1])
            changed=int((d.max(-1)>0).sum())
            assert (changed==0)==(i in free)
            v.append(dict(view=i+1,changed_pixels=changed,mean_abs_255=float(d.mean())))
        summary[b+road]=v
        print(b,road,[s['changed_pixels']for s in v])
(root/'log/handoff.json').write_text(json.dumps(summary,indent=1)+'\n')
