"""Exploratory matched-frame element displacement. This is not a 3D compression gauge."""
import numpy as np, cv2 as cv, sys, json
from audit import D,names,sha
from bind import rail
cv.setNumThreads(1)
def shift(a,b,mask):
    p=cv.goodFeaturesToTrack(a,maxCorners=240,qualityLevel=.014,minDistance=4,mask=mask)
    if p is None or len(p)<8:return None
    def lk(a,b,p):return cv.calcOpticalFlowPyrLK(a,b,p,None,winSize=(17,17),maxLevel=2,
        criteria=(cv.TERM_CRITERIA_COUNT|cv.TERM_CRITERIA_EPS,25,.01))
    q,good,e=lk(a,b,p)
    r,back,_=lk(b,a,q)
    ok=(good[:,0]>0)&(back[:,0]>0)&(e[:,0]<15)&(np.linalg.norm((p-r)[:,0],axis=1)<.6)
    if ok.sum()<max(8,.5*len(p)):return None
    dp=(q-p)[ok,0]
    return [int(ok.sum()),len(p),*np.median(dp,axis=0).tolist(),float(np.percentile(np.linalg.norm(dp,axis=1),90))]
def masks(i,shape):
    a=np.zeros(shape,np.uint8);b=a.copy()
    poly=np.array([rail(i,u,v) for u,v in [(0,0),(1,0),(1,.94),(0,.94)]]).round().astype(np.int32)
    cv.fillConvexPoly(a,poly,255)
    b[249:353,430:838]=255
    return a,b
def probe(i,a,b):
    lower,upper=masks(i,a.shape)
    l=shift(a,b,lower);h=shift(a,b,upper)
    return dict(frame=i,lower=l,upper=h,relative_y=None if l is None or h is None else l[3]-h[3])
def run(stage):
    folder=D/stage
    group=names[stage]
    pairs=[(0,1),(0,2),(1,3),(2,3),(0,3)]
    results={group[x]+'-'+group[y]:[] for x,y in pairs}
    inputs=[folder/'outputs'/(n+'.mp4') for n in group]
    caps=[cv.VideoCapture(str(p)) for p in inputs]
    for i in range(56):
        data=[cv.cvtColor(c.read()[1],cv.COLOR_BGR2GRAY) for c in caps]
        if i<41:continue
        if i==44:
            z=data[0]; q=cv.warpAffine(z,np.float32([[1,0,0],[0,1,3]]),z.shape[::-1])
            check=probe(i,z,q)
            assert abs(check['relative_y'])<.15 and abs(check['lower'][3]-3)<.15
            y=z.copy();y[367:548]=q[367:548]
            pos=probe(i,z,y)
            assert abs(pos['relative_y']-3)<.15
        for x,y in pairs:results[group[x]+'-'+group[y]].append(probe(i,data[x],data[y]))
    for c in caps:c.release()
    scores={}
    for key,series in results.items():
        d=[r['relative_y'] for r in series if r['relative_y'] is not None]
        scores[key]=dict(usable=len(d),median_signed_down=float(np.median(d)) if d else None,
          median_abs=float(np.median(np.abs(d))) if d else None)
    out=dict(inputs={p.name:sha(p) for p in inputs},units='image pixels, right/down positive',
      fields=['inliers','corners','dx','dy','norm_p90'],global_shift_test=check,local_shift_test=pos,
      summary=scores,pairs=results)
    (folder/'evidence/transfer.json').write_text(json.dumps(out,indent=1,allow_nan=False)+'\n')
    print(scores)
if __name__=='__main__':run(sys.argv[1])
