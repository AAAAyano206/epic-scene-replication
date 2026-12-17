"""Inspect motion across and within shots at 1/4 scale. Does not certify physical realism."""
import csv, json, sys
from pathlib import Path
import cv2 as cv
import numpy as np
cv.setNumThreads(1)
root=Path(__file__).resolve().parents[1]

def sample(p):
    cap=cv.VideoCapture(str(p))
    prev=None
    result=[]
    while True:
        ok,im=cap.read()
        if not ok:break
        sm=cv.resize(cv.cvtColor(im,cv.COLOR_BGR2GRAY),(336,156),interpolation=cv.INTER_AREA)
        if prev is not None:
            mad=float(np.mean(cv.absdiff(sm,prev)))
            flow=cv.calcOpticalFlowFarneback(prev,sm,None,.5,3,15,3,5,1.2,0)
            s=np.hypot(flow[:,:,0],flow[:,:,1])
            result.append([mad,*np.percentile(s,[50,90]),np.mean(sm)-np.mean(prev)])
        prev=sm
    cap.release()
    assert len(result)
    return np.array(result)

def stats(seg):
    return [round(float(n),3) for n in (np.median(seg[:,0]),np.percentile(seg[:,0],95),
        np.median(seg[:,1]),np.median(seg[:,2]),np.max(np.abs(seg[:,3])))]

if __name__=='__main__':
    if len(sys.argv)>1:
        for n in sys.argv[1:]:
            vals=sample(root/'takes'/(n+'.mp4'))
            print(n,len(vals)+1,stats(vals),'largest differences',1+np.argsort(vals[:,0])[-4:])
    else:
        vals=sample(root/'outputs'/'crosshaul.mp4')
        marks=json.loads((root/'evidence'/'cut.json').read_text())
        assert len(vals)+1==marks[-1]['until']
        with (root/'evidence'/'motion.csv').open('w') as fh:
            writer=csv.writer(fh,lineterminator='\n')
            writer.writerow(['clip','diff_median','diff_p95','flow_median_px','flow_p90_median_px','max_luma_change','peak_difference_frame','quietest_frame','minimum_difference'])
            for m in marks:
                a,b=m['first'],m['until']
                seg=vals[a:b-1]
                writer.writerow([m['clip'],*stats(seg),a+1+np.argmax(seg[:,0]),a+1+np.argmin(seg[:,0]),round(float(min(seg[:,0])),3)])
