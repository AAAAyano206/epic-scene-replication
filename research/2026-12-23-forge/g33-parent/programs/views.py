"""Match each generation to the same physical time. No optical interpolation."""
from pathlib import Path
import sys,cv2 as cv,numpy as np
from score import D,F
sys.path.insert(0,str(D/'comparison'))
import panel
cv.setNumThreads(1)
def take(kind,i):
    return (D/F[kind]/'outputs'/f'{kind}-{i}.mp4',f'{kind.upper()}   /   {9652971+i if i<3 else 9653171+i-3}')
def export(kind):
    out=D/F[kind]/'outputs'
    panel.O=out
    for i in range(3):
        j=i+3
        if kind=='parent':
            items=[(D/'g27-anchor/outputs'/f'anchor-{j}.mp4','G27   /   HISTORICAL'),take('parent',i),
                   (D/'g31-light/outputs/light.mp4','G31   /   INTRINSIC'),take('parent',j)]
        elif kind=='parts':
            items=[take(k,s)for s in (i,j)for k in ('parent','parts')]
        else:
            items=[take('parent',j),take('parts',j),(D/'g33-parent/outputs/chassis.mp4','G33    /   CHASSIS'),take(kind,j)]
        panel.panel('paired-'+str(i),items)
    if kind=='parent':return
    selected=[31,35,38,42,50,81]
    for i in range(3,6):
        names=[take('parent',i),(D/'g33-parent/outputs/chassis.mp4','HARDWARE'),take('parts',i)]
        if kind!='parts':names+=[take(kind,i)]
        vs=[cv.VideoCapture(str(f))for f,l in names]
        rows=[]
        for t in range(96):
            images=[s.read()[1] for s in vs]
            if t not in selected:continue
            covers=[]
            for (_,k),f in zip(names,images):
                x,y=((690,90) if t<42 else (734,170))
                area=cv.resize(f[y:y+412,x:x+601],(420,286),interpolation=cv.INTER_AREA)
                p=cv.copyMakeBorder(area,35,0,0,0,cv.BORDER_CONSTANT,value=(32,24,18))
                cv.putText(p,f'{k}    F{t}',(12,24),cv.FONT_HERSHEY_DUPLEX,.63,(215,235,224),1,cv.LINE_AA)
                covers.append(p)
            rows.append(np.hstack(covers))
        for s in vs:s.release()
        cv.imwrite(str(out/f'surfaces-{i}.jpg'),np.vstack(rows),[cv.IMWRITE_JPEG_QUALITY,96])
if __name__=='__main__':export(sys.argv[1])
