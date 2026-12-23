"""Supplementary temporal consistency on common tracks; no interaction with the optimizer."""
from pathlib import Path
import sys,json,cv2 as cv,numpy as np
from build import G,folder
cv.setNumThreads(1)
def move(x,y,p):
    args=dict(winSize=(19,19),maxLevel=3,minEigThreshold=1e-5)
    q,a,c=cv.calcOpticalFlowPyrLK(x,y,p,None,**args)
    r,b,d=cv.calcOpticalFlowPyrLK(y,x,q,None,**args)
    return q,(a[:,0]>0)&(b[:,0]>0)&(c[:,0]<30)&(d[:,0]<30)&(np.linalg.norm(p-r,axis=2)[:,0]<1.)
def compare(p,q,r,s,mask):
    corners=cv.goodFeaturesToTrack(p,128,.005,6,mask=mask,blockSize=5)
    if corners is None:return dict(n=0,k=0)
    same,va=move(p,r,corners)
    nextp,vp=move(p,q,corners)
    nextr,vr=move(r,s,same)
    use=va&vp&vr
    a=(nextp-corners)[use,0]
    b=(nextr-same)[use,0]
    err=np.linalg.norm(a-b,axis=1)
    out=dict(n=len(corners),k=len(a))
    if len(a)>=8:
        out.update(median=float(np.median(err)),p95=float(np.percentile(err,95)),
                   parent=float(np.median(np.linalg.norm(a,axis=1))),candidate=float(np.median(np.linalg.norm(b,axis=1))))
    return out
def main(tag,root):
    q=folder(tag);rows=[]
    for i in range(3,6):
        caps=[cv.VideoCapture(str(d/f'outputs/{name}-{i}.mp4'))for d,name in [(G,'parent'),(q,tag)]]
        for c in caps:c.set(cv.CAP_PROP_POS_FRAMES,31)
        def read():return [cv.cvtColor(c.read()[1],cv.COLOR_BGR2GRAY)for c in caps]
        p,r=read()
        frame=[]
        for t in range(31,95):
            x,y=read()
            car=(cv.imread(str(root/f'support-{t:03}.png'),-1)[:,:,0]==1).astype('uint8')
            mask=cv.morphologyEx(car,cv.MORPH_GRADIENT,np.ones((17,17),'uint8'))
            if i==3 and t==34:
                warp=cv.warpAffine(p,np.float32([[1.,0.,3.],[0.,1.,0.]]),(1344,624))
                cal=compare(p,p,p,warp,mask)
                assert 2.85<cal['median']<3.15
            frame.append(dict(frame=t,**compare(p,x,r,y,mask)))
            p,r=x,y
        for c in caps:c.release()
        def window(start,end):
            z=[v for v in frame if start<=v['frame']<end]
            ok=[v for v in z if 'p95'in v]
            return dict(tracked=sum(v['k']for v in z)/max(1,sum(v['n']for v in z)),valid=len(ok),
                  **{k:float(np.median([v[k]for v in ok]))if ok else None for k in ('median','p95','parent','candidate')})
        rows.append(dict(seed=9653171+i-3,roll=window(31,39),impact=window(39,54),slide=window(54,95),frames=frame))
    (q/f'evidence/{tag}-velocity.json').write_text(json.dumps(dict(calibration=cal,runs=rows),indent=1)+'\n')
    for k in ('roll','impact','slide'):
        print(k,*[round(float(np.mean([r[k][f]for r in rows if r[k][f]is not None])),4)for f in ('tracked','valid','median','p95','parent','candidate')])
if __name__=='__main__':main(sys.argv[1],Path(sys.argv[2]))
