"""Quantify repeat variation before attributing tiny pixel differences to any intervention."""
from pathlib import Path
import cv2 as cv,json,numpy as np
D=Path(__file__).resolve().parents[1]
cv.setNumThreads(1)
def diff(g,a,k,b):
    x,y=[cv.VideoCapture(str(D/m/'takes'/(n+'.mp4'))) for m,n in ((g,a),(k,b))]
    seq=[]
    for i in range(96):
        f=x.read()[1][72:696];h=y.read()[1][72:696]
        q=cv.absdiff(f,h)
        seq.append([float(q.mean()),float(q[190:558,233:952].mean())])
    x.release();y.release()
    z=np.array(seq)
    return dict(early=z[:20,0].mean(),roof=z[36:56,1].mean(),slide=z[60:,1].mean(),series=seq)
checks={}
for k,g,p,s,c in [('repeat','g8','anchor','g11','ref11'),('corrected','g11','ref11','g11','evolve'),('timing','g8','ref8','g10','motion')]:
    checks[k]=diff(g,p,s,c);print(k,checks[k]['roof'])
(D/'g11/evidence/repeated.json').write_text(json.dumps(checks,indent=2)+'\n')
