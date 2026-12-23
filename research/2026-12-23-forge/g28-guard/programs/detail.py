"""Render the same crop in each variant, centered on the parent's worst point."""
from pathlib import Path
import cv2 as cv,numpy as np,json,sys
D=Path(__file__).resolve().parents[2]
cv.setNumThreads(1)
def review(final=False):
    tags=[('g27-anchor','anchor'),('g28-guard','guard')]
    if final:tags += [('g29-fusion','neutral'),('g29-fusion','tyre')]
    start=3 if final else 0
    rows=[]
    for i in range(start,6):
        r=json.loads((D/'g27-anchor/feedback'/f'anchor-{i}.json').read_text())['worst']
        crops=[]
        for folder,key in tags:
            f=D/folder/'outputs'/f'{key}-{i}.mp4'
            cap=cv.VideoCapture(str(f))
            for _ in range(r['frame']+1):ok,frame=cap.read()
            assert ok
            cap.release()
            x,y=np.clip(np.rint(r['center']).astype(int),[186,102],[1158,522])
            crop=frame[y-102:y+102,x-186:x+186]
            block=cv.copyMakeBorder(crop,30,0,0,0,cv.BORDER_CONSTANT,value=(29,23,18))
            cv.putText(block,f"{key.upper()}   /   {i}    F{r['frame']:02}   {r['frame']/24:.3f} s",(10,21),cv.FONT_HERSHEY_DUPLEX,.55,(230,223,192),1,cv.LINE_AA)
            crops.append(block)
        rows.append(np.concatenate(crops,axis=1))
    path=D/tags[-1][0]/'outputs/detail.png'
    assert cv.imwrite(str(path),np.concatenate(rows))
if __name__=='__main__':review('final' in sys.argv)
