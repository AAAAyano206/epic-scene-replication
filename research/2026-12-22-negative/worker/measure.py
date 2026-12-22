"""Sample support for the expected geometry. A hidden wheel has no observable contour."""
from pathlib import Path
import cv2 as cv,numpy as np,json,csv
d=Path(__file__).resolve().parents[1]
b=d.parent/'2026-12-22-bearing'
def load(k):return np.load(b/'fitted'/(k+'-24.npz'))[k]
cv.setNumThreads(1)
def movies():
    p={'c3':d.parent/'2026-12-21-fourway/outputs/c3.mp4','bearing':b/'outputs/final.mp4','cosmos':b/'outputs/seat.mp4','prior-guide':b/'inputs/seated.mp4','prior-h3':b/'outputs/seated.mp4','motion':d/'inputs/motion.mp4'}
    p.update({x.stem:x for x in (d/'outputs').glob('*.mp4') if x.stem not in ('slow','compare','final','layers')})
    return p
def masks():
    m,p,q=[load(k) for k in ('ids','parts','identity')]
    all_masks=[]
    for t in range(96):
        a,b,c=[cv.resize(i[t],(832,386),interpolation=cv.INTER_NEAREST) for i in (m,p,q)]
        regions={'body':a==4,'vault':a==3,'wheel':(b==1)|(b==2),'floor':b==3,'glass':b==4,'curb':a==8,'cable':a==9,'number':c==10}
        regions.update({'wheel'+str(k):c==k for k in range(1,5)})
        valid={}
        for k,v in regions.items():
            inner=cv.erode(v.astype('uint8'),np.ones((3,3),'uint8'))
            y,x=np.where(v>inner)
            if len(x)>=25:valid[k]=(y,x)
        all_masks.append(valid)
    return all_masks
def run():
    all_masks=masks();summary={};details=[]
    for name,path in movies().items():
        cap=cv.VideoCapture(str(path));fps=round(cap.get(cv.CAP_PROP_FPS))
        assert fps in (24,30,120),path
        values={}
        for t,regions in enumerate(all_masks):
            if t%4 and fps==30:continue
            idx=t*fps//24
            while cap.get(cv.CAP_PROP_POS_FRAMES)<idx:assert cap.grab()
            ok,im=cap.read();assert ok
            gray=cv.cvtColor(cv.resize(im,(832,386),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY)
            e=cv.Canny(cv.GaussianBlur(gray,(5,5),1.),25,65)
            close=cv.dilate(e,cv.getStructuringElement(cv.MORPH_ELLIPSE,(7,7)))>0
            for k,(y,x) in regions.items():
                hit=close[y,x].mean()
                shifted=np.mean([close[np.clip(y+j,0,385),np.clip(x+i,0,831)].mean() for i,j in ((12,0),(-12,0),(0,12),(0,-12))])
                for group in (['shared','all'] if t%4==0 else ['all']):
                    values.setdefault(group,{}).setdefault(k,[]).append([hit,hit-shifted])
                details.append([name,t,idx,k,len(x),round(hit,5),round(shifted,5)])
        cap.release()
        summary[name]={group:{k:[len(v),*np.round(100*np.mean(v,axis=0),2)] for k,v in items.items()} for group,items in values.items()}
        print(name,{k:v[1:] for k,v in summary[name]['shared'].items() if k in ('body','floor','wheel','vault')},flush=True)
    (d/'evidence/metrics.json').write_text(json.dumps(summary,indent=2)+'\n')
    with (d/'evidence/parts.csv').open('w') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(['take','h3_frame','source_frame','region','pixels','support','offset']);w.writerows(details)
if __name__=='__main__':run()
