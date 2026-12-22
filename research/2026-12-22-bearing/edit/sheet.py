from pathlib import Path
import cv2 as cv,sys,numpy as np
cv.setNumThreads(1)
d=Path(__file__).resolve().parents[1]
for p in map(Path,sys.argv[1:]):
    cap=cv.VideoCapture(str(p));freq=cap.get(cv.CAP_PROP_FPS)
    assert freq>0,p
    frames=[]
    for t in [0,.5,.67,.83,1.,1.167,1.333,1.5,1.67,1.792,1.92,2.125,2.5,3.0,3.958]:
        n=round(t*freq)
        while cap.get(cv.CAP_PROP_POS_FRAMES)<=n:
            ok,bgr=cap.read();assert ok
        out=cv.copyMakeBorder(cv.resize(bgr,(448,208),interpolation=cv.INTER_AREA),24,0,1,1,cv.BORDER_CONSTANT,value=(22,19,16))
        cv.putText(out,f'{p.stem}   {n:03d}   {n/freq:.3f} s',(8,17),cv.FONT_HERSHEY_SIMPLEX,.50,(225,230,224),1,cv.LINE_AA)
        frames.append(out)
    cap.release()
    cv.imwrite(str(d/'evidence'/(p.stem+'-frames.jpg')),np.vstack([np.hstack(frames[j:j+3]) for j in range(0,15,3)]),[cv.IMWRITE_JPEG_QUALITY,95])
