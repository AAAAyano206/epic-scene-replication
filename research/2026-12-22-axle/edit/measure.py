"""At shared timestamps evaluate outline support and contrast against offset controls."""
from pathlib import Path
import cv2 as cv,numpy as np,hashlib,json,csv,sys
cv.setNumThreads(1)
d=Path(__file__).resolve().parents[1]
s=d/'structure'/'contact'
def movies():
    tests={'prior':d.parent/'2026-12-22-cosmos/outputs/depth.mp4','c3':d.parent/'2026-12-21-fourway/outputs/c3.mp4','silver':d.parent/'2026-12-21-silverprint/outputs/anchor.mp4','plate':s/'base-120.mp4'}
    tests.update({k.stem:k for k in sorted((d/'outputs').glob('*.mp4')) if k.stem not in ['compare','detail-5x','slow','sequential','parts','full']})
    return tests
def sample(cap,n):
    while cap.get(cv.CAP_PROP_POS_FRAMES)<n:assert cap.grab()
    ok,bgr=cap.read();assert ok
    return cv.resize(bgr,(832,386),interpolation=cv.INTER_AREA)
def boundaries():
    ids=np.load(s/'ids.npz')['ids'][::5].copy();parts=np.load(s/'parts.npz')['parts'][::5].copy()
    for m,p in zip(ids,parts):
        m,p=[cv.resize(b,(832,386),interpolation=cv.INTER_NEAREST) for b in (m,p)]
        regions={'sedan':m==4,'vault':m==3,'tyre+rims':(p==1)|(p==2),'underbody':p==3,'glass':p==4,'left':m==1,'right':m==2,'curb':m==8}
        out={}
        for k,mask in regions.items():
            inner=cv.erode(mask.astype('uint8'),np.ones((3,3),'uint8'))
            yy,xx=np.where(mask>inner)
            if len(xx)>=25:out[k]=(yy,xx)
        yield out
def run():
    data={};samples=[];masks=list(boundaries())
    for label,path in movies().items():
        cap=cv.VideoCapture(str(path));fps=round(cap.get(cv.CAP_PROP_FPS));assert fps in (24,30,120),path
        stats={}
        for j,table in enumerate(masks):
            t=j*fps//6
            gray=cv.cvtColor(sample(cap,t),cv.COLOR_BGR2GRAY)
            edge=cv.Canny(cv.GaussianBlur(gray,(5,5),1.),25,65)
            prox=cv.dilate(edge,cv.getStructuringElement(cv.MORPH_ELLIPSE,(7,7)))>0
            for k,(y,x) in table.items():
                rate=prox[y,x].mean()
                ctrl=np.mean([prox[np.clip(y+b,0,385),np.clip(x+a,0,831)].mean() for a,b in ((12,0),(-12,0),(0,12),(0,-12))])
                stats.setdefault(k,[]).append([rate,rate-ctrl])
                samples.append([label,t,round(j/6,4),k,len(x),round(rate,5),round(ctrl,5)])
        cap.release()
        data[label]={k:{'samples':len(s),'support_pct':round(float(np.mean(s,0)[0]*100),2),'above_offset_pp':round(float(np.mean(s,0)[1]*100),2)} for k,s in stats.items()}
        print(label,{k: (x['support_pct'],x['above_offset_pp']) for k,x in data[label].items() if k in ('sedan','vault','tyre+rims','underbody')})
    with (d/'evidence'/'parts.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['take','frame','seconds','part','pixels','support','offset_support']);w.writerows(samples)
    (d/'evidence'/'metrics.json').write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__':run()
