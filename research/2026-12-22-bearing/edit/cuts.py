"""Locate jumps at the joins between the reference images and the moving shot."""
import numpy as np,cv2 as cv,json,csv
from measure import d,movies
cv.setNumThreads(1)
def samples(p):
    cap=cv.VideoCapture(str(p));assert cap.get(cv.CAP_PROP_FPS)==24
    last=None;rows=[]
    for n in range(96):
        ok,bgr=cap.read();assert ok
        # Fixed, low-resolution tiles make fine texture much less important than layout.
        now=cv.resize(bgr,(168,78),interpolation=cv.INTER_AREA).astype('f')
        if last is not None:
            diff=np.abs(now-last)
            rows.append([float(diff.mean()),float(diff[:15].mean()),float(diff[16:,132:].mean())])
        last=now
    cap.release()
    return np.asarray(rows)
if __name__=='__main__':
    data={};rows=[]
    for k in ('c3','axle','pivot','storm','seated','wet','first-print','study-h3','integrated','final','trim'):
        if k not in movies():continue
        m=samples(movies()[k]);rows.extend([[k,n+1,*np.round(t,4)] for n,t in enumerate(m)])
        data[k]={}
        for i,name in enumerate(('full','top','right')):
            y=m[:,i];typical=float(np.median(y[4:90]))
            data[k][name]=dict(first=round(float(y[0]),3),median=round(typical,3),first_over_median=round(float(y[0])/typical,2),
                last=round(float(y[-1]),3),maximum=round(float(y.max()),3),peak_frame=int(y.argmax()+1))
        print(k,data[k]['full'],data[k]['top']['first_over_median'])
    (d/'evidence/cuts.json').write_text(json.dumps(data,indent=2)+'\n')
    with (d/'evidence/cuts.csv').open('w') as h:
        out=csv.writer(h,lineterminator='\n');out.writerow(['version','to_frame','full','top','right']);out.writerows(rows)
