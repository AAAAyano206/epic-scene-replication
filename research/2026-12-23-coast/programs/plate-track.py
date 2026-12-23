"""Track the original number-plate corners, with no reseeding or use of the motion guide."""
from pathlib import Path
import cv2 as cv, numpy as np, json,sys
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1]
def track(path):
    cap=cv.VideoCapture(str(path))
    cap.set(1,48)
    last=cv.cvtColor(cap.read()[1],cv.COLOR_BGR2GRAY)
    roi=np.zeros_like(last);roi[341:387,356:461]=255
    start=cv.goodFeaturesToTrack(last,80,.012,4,mask=roi,blockSize=4)
    p=start.copy()
    use=np.ones(len(p),bool)
    out=[]
    for t in range(49,96):
        cur=cv.cvtColor(cap.read()[1],cv.COLOR_BGR2GRAY)
        kw=dict(winSize=(19,19),maxLevel=2)
        q,a,e=cv.calcOpticalFlowPyrLK(last,cur,p,None,**kw)
        r,b,_=cv.calcOpticalFlowPyrLK(cur,last,q,None,**kw)
        use&=(a[:,0]>0)&(b[:,0]>0)&(np.linalg.norm(r[:,0]-p[:,0],axis=1)<.8)&(e[:,0]<24)
        if use.sum()<8:break
        step=np.median((q-p)[use,0],axis=0)
        delta=np.median((q-start)[use,0],axis=0)
        out.append(dict(frame=t,points=int(use.sum()),step_px=step.tolist(),from_48_px=delta.tolist()))
        last,p=cur,q
    cap.release()
    return dict(initial=len(start),last_reliable=out[-1]['frame'] if out else None,values=out)
for name in sys.argv[1:]:
    path=(D.parent/'2026-12-22-stanchion/retake/outputs/coupled.mp4') if name=='old' else D/'outputs'/(name+'.mp4')
    obj=track(path)
    (D/'evidence'/('plate-'+name+'.json')).write_text(json.dumps(obj,indent=1)+'\n')
    print(name,obj['last_reliable'],[(p['frame'],p['points'],round(p['from_48_px'][0],2)) for p in obj['values'] if p['frame'] in [60,72,84,95]])
