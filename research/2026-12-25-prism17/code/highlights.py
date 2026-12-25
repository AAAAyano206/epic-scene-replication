"""Count ungrounded warm highlights in the car paint, with a per-pixel physical reference."""
from pathlib import Path
import numpy as np,json,cv2
d=Path(__file__).resolve().parents[1];f=d/'frames'
report={}
for k in ['r20','r21','r22','r23','r24','r25','r26','seed26']:
    if not (f/k).is_dir():continue
    report[k]={}
    for i in range(1,9):
        def im(name):return cv2.imread(str(f/name/f'{i:02}.png')).astype(np.float32)
        m=cv2.imread(str(f/'pr19'/f'material{i}.png'),-1)
        paint=cv2.erode((m==2).astype('uint8'),np.ones((11,11),np.uint8))==1
        def warm(x):
            B,G,R=cv2.split(x)
            return (R-B>14)&(R>G+3)&(R>74)
        ref=im('pr24' if k in ['r24','r25'] else ('pr26' if k in ['r26','seed26'] else 'pr19'));image=im(k)
        new=paint&warm(image)&~warm(ref)
        area=cv2.connectedComponentsWithStats(new.astype('uint8'),connectivity=8)[2][1:,4]
        low=lambda a:cv2.GaussianBlur(a,(61,61),10)[paint]
        report[k][i]=dict(pixels=int(paint.sum()),new=int(new.sum()),largest=int(max(area,default=0)),coarse_delta=round(float(np.abs(low(ref)-low(image)).mean()),3))
    print(k,sum(a['new'] for a in report[k].values()),max(a['largest'] for a in report[k].values()),round(np.mean([a['coarse_delta'] for a in report[k].values()]),2))
(d/'log/highlights.json').write_text(json.dumps(report,indent=1)+'\n')
