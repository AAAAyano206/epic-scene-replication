"""Contact sheet at native pixel scale. Same crop for every frame."""
import cv2 as cv,numpy as np
from pathlib import Path
D=Path(__file__).resolve().parent
cv.setNumThreads(1)
c=cv.VideoCapture(str(D/'outputs/motion.mp4'))
out=[]
for i in range(96):
    ok,f=c.read()
    assert ok
    if i in [30,34,37,39,40,41,42,43,44,45,48,52,60,70,85]:
        roi=f[214:536,172:829].copy()
        cv.putText(roi,'F%02d'%i,(15,26),0,.7,(255,255,255),2,cv.LINE_AA)
        out.append(roi)
c.release()
assert cv.imwrite(str(D/'evidence/landing.jpg'),np.vstack([np.hstack(out[i:i+3]) for i in range(0,15,3)]),[cv.IMWRITE_JPEG_QUALITY,95])
