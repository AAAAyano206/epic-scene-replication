"""Diagnostic paired feature motion in the car region before encoding. Does not change the gate."""
import numpy as np,cv2 as cv,json,sys,re
from pathlib import Path
cv.setNumThreads(1)
def scan(s):
    uid=re.search('[a-f0-9-]{36}',Path('logs',s+'.receipt').read_text())[0]
    return np.memmap(Path(Path('ramdir').read_text().strip())/(uid+'.raw'),'u1','r',shape=(107,768,1344,3))[:96,72:-72]
def audit(k,i):
    v=scan('anchor-'+str(i));q=scan(k+'-'+str(i))
    rows=[]
    with np.load('contours.npz') as masks:
        for t in range(31,96):
            a,b=[cv.cvtColor(x[t],cv.COLOR_RGB2GRAY)for x in (v,q)]
            y,x=masks[str(t)]
            m=np.zeros_like(a)
            cv.fillConvexPoly(m,cv.convexHull(np.stack([x,y],1).astype('i')),255)
            points=cv.goodFeaturesToTrack(a,240,.005,6,mask=m,blockSize=5)
            kw=dict(winSize=(19,19),maxLevel=2)
            moved,status,err=cv.calcOpticalFlowPyrLK(a,b,points,None,**kw)
            back,ok,_=cv.calcOpticalFlowPyrLK(b,a,moved,None,**kw)
            valid=(status[:,0]>0)&(ok[:,0]>0)&(err[:,0]<30)&(np.linalg.norm(points-back,axis=2)[:,0]<1.2)
            disp=np.linalg.norm(points-moved,axis=2)[valid,0]
            assert len(disp)>=8
            rows.append(dict(frame=t,count=len(points),kept=len(disp),median=float(np.median(disp)),
                 p95=float(np.percentile(disp,95)),peak=float(np.max(disp))))
    def summary(seg):
        return dict(p95_max=max(p['p95']for p in seg),peak=max(p['peak']for p in seg),
               coverage_min=min(p['kept']/p['count']for p in seg),minimum_features=min(p['kept']for p in seg))
    return dict(name=k+'-'+str(i),roll=summary(rows[:8]),landing=summary(rows[8:23]),slide=summary(rows[23:]),frames=rows)
if __name__=='__main__':
    print(json.dumps([audit(k,i)for k in sys.argv[1:]for i in range(0 if k=='guard'else 3,6)],indent=1))
