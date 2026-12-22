"""Measure consistency of small visible regions in the delivered frames, independent of generator masks."""
from pathlib import Path
import numpy as np,cv2 as cv,sys,csv,json,hashlib
from PIL import Image,ImageDraw
cv.setNumThreads(1)
d=Path(__file__).resolve().parents[1]
def sample(field,xy):
    return cv.remap(field,((xy-.25)/6).astype('f').reshape(-1,1,2),None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE).reshape(-1,2)
def run(k,r):
    link=d/'outputs'/(k+'.mp4') if k!='light' else d.parent/'2026-12-22-negative/outputs/final.mp4'
    meta=json.loads((d/'evidence'/(k+'-flow.json')).read_text())
    assert meta['source_hash']==hashlib.sha256(link.read_bytes()).hexdigest()
    field=np.load(r/(k+'-flow.npz'))['grid'].astype('f')/32
    boxes=json.loads((d/'inputs/patches.json').read_text())[k]
    cap=cv.VideoCapture(str(link));cap.set(1,60)
    panel=[];rows=[];metrics={}
    for name,(x,y,w,h) in boxes.items():
        # Start on decoded frame 60. Keep a fixed set of points until occlusion or inconsistency.
        yy,xx=np.mgrid[y:y+h:2,x:x+w:2]
        origin=np.c_[xx.ravel(),yy.ravel()].astype('f')*3
        current=origin.copy();valid=np.ones(len(current),bool)
        metrics[name]=dict(valid=[],drift=[],step=[],travel=[])
        for n in range(60,95):
            delta=sample(field[n,0],current)
            post=current+delta
            err=np.linalg.norm(sample(field[n,1],post)+delta,axis=1)
            valid&=(err<1.8)&(post[:,0]>0)&(post[:,1]>0)&(post[:,0]<1344)&(post[:,1]<624)
            if valid.sum()<max(8,len(valid)*.45):break
            def residual(src):
                a=src[valid]
                b=post[valid]
                X=np.c_[a,np.ones(len(a))]
                model=np.linalg.lstsq(X,b,rcond=None)[0]
                return float(np.percentile(np.linalg.norm(X@model-b,axis=1),90))
            vals=[np.mean(valid),residual(origin),residual(current),np.median(np.linalg.norm(delta[valid],axis=1))]
            rows.append([k,name,n+1,len(valid),valid.sum(),*[round(float(v),4) for v in vals]])
            for a,v in zip(metrics[name],vals):metrics[name][a].append(round(float(v),4))
            current=post
    for t in range(60,96):
        ok,img=cap.read();assert ok
        if t==60:
            for i,(name,(x,y,w,h)) in enumerate(boxes.items()):
                cv.rectangle(img,(3*x,3*y),(3*(x+w),3*(y+h)),[(76,189,248),(252,207,142),(157,249,172)][i],2,cv.LINE_AA)
            cv.imwrite(str(d/'evidence'/(k+'-regions.jpg')),img)
    cap.release()
    summary={}
    for key,val in metrics.items():
        summary[key]=dict(measured_intervals=len(val['drift']),median_p90_drift_px=round(float(np.median(val['drift'])),3) if val['drift'] else None,median_p90_step_px=round(float(np.median(val['step'])),3) if val['step'] else None,retention=val['valid'][-1] if val['valid'] else 0,travel_px=round(sum(val['travel']),2))
    print(k,summary)
    with (d/'evidence'/(k+'-drift.csv')).open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow('take part frame count tracked ratio affine_error90_cumulative_px affine_error90_step_px median_motion_px'.split());w.writerows(rows)
    (d/'evidence'/(k+'-drift.json')).write_text(json.dumps(summary,indent=2)+'\n')
if __name__=='__main__':run(sys.argv[1],Path(sys.argv[2]))
