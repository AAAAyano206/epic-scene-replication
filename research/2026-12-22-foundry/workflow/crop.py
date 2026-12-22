import cv2 as cv,sys,numpy as np
from pathlib import Path
cv.setNumThreads(1)
d=Path('research/2026-12-22-foundry'); out=Path('.runtime/foundry-rsi');r=sys.argv[1]
names=sys.argv[2:]
rows=[]
for k in names:
 p=d/r/'outputs'/(k+'.mp4') if k!='old' else d.parent/'2026-12-22-keelson/outputs/coherent.mp4'
 cap=cv.VideoCapture(str(p));frames=[]
 for i in range(96):
  ok,im=cap.read();assert ok
  if i in [36,40,43,55,80]:
   tile=cv.resize(im[198:566,200:980],(305,144),interpolation=cv.INTER_AREA)
   cv.putText(tile,k+' '+str(i),(4,15),0,.46,(227,244,255),1,cv.LINE_AA)
   frames.append(tile)
 rows.append(np.hstack(frames))
cv.imwrite(str(out/(r+'-crop.jpg')),np.vstack(rows))
