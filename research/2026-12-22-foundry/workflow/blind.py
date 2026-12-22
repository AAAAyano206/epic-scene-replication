from pathlib import Path
import cv2 as cv,numpy as np,sys,random,json,os
cv.setNumThreads(1)
d=Path('.runtime/foundry-rsi'); files=[Path(f) for f in sys.argv[2:]]
random.SystemRandom().shuffle(files)
key={}
for i,f in enumerate(files):
 name='item-'+str(i+1)
 key[name]=str(f)
 cap=cv.VideoCapture(str(f)); frames=[]; j=0
 while True:
  ok,im=cap.read()
  if not ok:break
  if j in [0,8,13,17,21,25,31,36,38,40,41,42,43,44,45,47,50,54,60,66,75,84,90,95]:
   im=cv.resize(im,(400,186),interpolation=cv.INTER_AREA)
   cv.putText(im,str(j),(6,16),0,.45,(242,255,255),1,cv.LINE_AA)
   frames.append(im)
  j+=1
 assert j==96
 path=d/sys.argv[1];path.mkdir(exist_ok=True)
 cv.imwrite(str(path/(name+'.jpg')),np.vstack([np.hstack(frames[n:n+4]) for n in range(0,24,4)]))
(d/(sys.argv[1]+'.key')).write_text(json.dumps(key))
