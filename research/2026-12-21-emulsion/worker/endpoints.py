from pathlib import Path
import cv2 as cv
D=Path(__file__).resolve().parents[1]
cap=cv.VideoCapture(str(D.parent/'2026-12-21-recoil/outputs/impact-120.mp4'))
for n,f in [('begin',0),('end',689)]:
 cap.set(1,f)
 ok,p=cap.read();assert ok
 cv.imwrite(str(D/'stills'/(n+'.png')),cv.copyMakeBorder(p,72,72,0,0,cv.BORDER_REPLICATE))
cap.release()
