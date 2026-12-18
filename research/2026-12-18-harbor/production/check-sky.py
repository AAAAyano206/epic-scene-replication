"""Compare the same dock camera at the same instants with and without the far bank."""
from pathlib import Path
import numpy as np,cv2 as cv,json
H=Path(__file__).resolve().parents[1]
W=H.parents[1]/'.runtime/harbor'
cv.setNumThreads(1)
summary={}
for p in sorted(W.glob('*/gs*/alpha.json')):
    v=json.loads(p.read_text())
    a=v.pop('before_occlusion_mean_alpha')
    summary[str(p.parent.relative_to(W))]=dict(**v,alpha_max=max(a),alpha_mean=float(np.mean(a)))
rows=[]
for i in range(168,252):
    a,b=[cv.imread(str(W/d/f'{i:04}.jpg')) for d in ['plate-spray','plate-unsprayed']]
    assert a.shape==b.shape==(588,1344,3)
    d=cv.absdiff(a,b).max(2)
    rows.append([i,round(float(d.mean()),5),int((d>8).sum()),int((d>24).sum()),int((d[294:]>8).sum())])
    if i in [168,202,251]:
        cv.imwrite(str(W/f'basin-{i}.jpg'),np.vstack([a[:240],b[:240],cv.absdiff(a,b)[:240]*3]))
result=dict(coverage=summary,columns=['frame','mean_max_delta','pixels_over_8','pixels_over_24','lower_half_pixels_over_8'],pixels=588*1344,mean_percentage_over_8=float(np.mean([r[2] for r in rows])/588/1344*100),frames=rows)
print(result['mean_percentage_over_8'],rows[0],rows[-1])
print({k:v['alpha_max'] for k,v in summary.items()})
(H/'evidence/far-bank.json').write_text(json.dumps(result,indent=2)+'\n')
