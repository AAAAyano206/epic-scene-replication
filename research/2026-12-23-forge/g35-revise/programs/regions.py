"""Post-hoc split of the frozen roll registration. Never used to select or promote.

Run with registration.py, contours.npz and the G33 visibility map chassis.npz
in the same worker before removing the original uncompressed takes.
"""
import json,sys,hashlib
from pathlib import Path
import numpy as np,cv2 as cv
from registration import scan
cv.setNumThreads(1)
def audit(k,i,hardware,contours):
    parent=scan('parent-'+str(i));variant=scan(k+'-'+str(i))
    frames=[]
    for t in range(31,39):
        a,b=[cv.cvtColor(x[t],cv.COLOR_RGB2GRAY) for x in (parent,variant)]
        y,x=contours[str(t)]
        mask=np.zeros_like(a)
        cv.fillConvexPoly(mask,cv.convexHull(np.stack([x,y],1).astype('i')),255)
        points=cv.goodFeaturesToTrack(a,240,.005,6,mask=mask,blockSize=5)
        kw=dict(winSize=(19,19),maxLevel=2)
        dst,s,err=cv.calcOpticalFlowPyrLK(a,b,points,None,**kw)
        back,o,_=cv.calcOpticalFlowPyrLK(b,a,dst,None,**kw)
        valid=(s[:,0]>0)&(o[:,0]>0)&(err[:,0]<30)&(np.linalg.norm(points-back,axis=2)[:,0]<1.2)
        d=np.linalg.norm(points-dst,axis=2)[:,0]
        u,v=points[:,0].astype(int).T
        near=cv.dilate(hardware[t].astype('u1'),np.ones((33,33),'u1'))[v,u]>0
        def summarize(region):
            choices=region&valid
            return dict(candidates=int(region.sum()),kept=int(choices.sum()),
                        p95=float(np.percentile(d[choices],95)) if choices.sum()>=8 else None)
        frames.append(dict(t=t,all=summarize(np.ones_like(near)),near=summarize(near),away=summarize(~near)))
    return dict(index=i,frames=frames)
if __name__=='__main__':
    family=sys.argv[1]
    assert family in ('parts','revise')
    with np.load('chassis.npz')as data,np.load('contours.npz')as contours:
        visible=data['mask']
        print(json.dumps(dict(mask=hashlib.sha256(Path('chassis.npz').read_bytes()).hexdigest(),
                              rows=[audit(family,i,visible,contours)for i in range(6)]),indent=1))
