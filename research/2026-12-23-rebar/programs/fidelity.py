"""Paired feature correspondences and independent contour distances.
Uses the actual camera visibility pass, not a prior fixed image crop."""
import numpy as np,cv2 as cv,json,sys,hashlib
from pathlib import Path
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1]
def nearest(g,q,m):
    u=cv.Canny(g,34,95)>0
    v=cv.Canny(q,34,95)>0
    ref=u&m
    if ref.sum()<18:return None
    dist=cv.distanceTransform((~v).astype('u1'),cv.DIST_L2,5)[ref]
    return [int(len(dist)),round(float(np.median(dist)),3),round(float(np.percentile(dist,90)),3),round(float((dist>4.).mean()),4)]
def work(root,ref,n,tag,out):
    a,b=[cv.VideoCapture(str(t))for t in (ref,n)]
    steps=[int(round(s.get(5)/24)) for s in (a,b)]
    assert all(s.get(7)/s.get(5)==4 for s in (a,b))
    stats=[]
    for i in range(96):
        x,y=[cv.cvtColor(s.read()[1],cv.COLOR_BGR2GRAY)for s in (a,b)]
        for s,k in zip((a,b),steps):
            for j in range(k-1):s.grab()
        v=cv.imread(str(root/('nested-%03d.png'%i)),-1)
        id,part,depth,alpha=cv.split(v)
        car=(id==1).astype('u1')
        silhouette=cv.morphologyEx(car,cv.MORPH_GRADIENT,np.ones((7,7),'u1'))>0
        old=(id==1)&(part==64)
        mask=cv.erode(car,np.ones((9,9),'u1'))
        features=cv.goodFeaturesToTrack(x,280,.005,6,mask=mask,blockSize=5)
        ft=None
        if features is not None:
            kw=dict(winSize=(19,19),maxLevel=2)
            q,ok,err=cv.calcOpticalFlowPyrLK(x,y,features,None,**kw)
            r,rev,_=cv.calcOpticalFlowPyrLK(y,x,q,None,**kw)
            valid=(ok[:,0]>0)&(rev[:,0]>0)&(np.linalg.norm(r-features,axis=2)[:,0]<1.2)&(err[:,0]<30)
            if valid.sum()>=8:
                mv=np.linalg.norm((q-features)[valid,0],axis=1)
                ft=[int(len(features)),int(len(mv)),float(np.median(mv)),float(np.percentile(mv,90))]
        stats.append(dict(frame=i,features=ft,car=nearest(x,y,silhouette),door=nearest(x,y,old),vault=nearest(x,y,id==2),wheel=nearest(x,y,(id==1)&(part==0))))
    def agg(k,index,lo=0,hi=96):
        m=[q[k][index]for q in stats[lo:hi]if q[k]]
        return (len(m),round(float(np.median(m)),3) if m else None)
    summary=dict(outline_px_p90=agg('car',2),vault_px_p90=agg('vault',2),door_px_p90=agg('door',2,12,29),impact_flow=agg('features',2,39,56),late_flow=agg('features',2,56,96),wheel_px_p90=agg('wheel',2))
    z=dict(summary=summary,frames=stats,sha256=hashlib.sha256(n.read_bytes()).hexdigest())
    (out/f'{tag}.json').write_text(json.dumps(z,indent=1)+'\n')
    print(tag,summary,flush=True)
if __name__=='__main__':
    root,ref,n,tag,out=sys.argv[1:];work(Path(root),Path(ref),Path(n),tag,Path(out))
