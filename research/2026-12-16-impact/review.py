import sys,cv2, numpy as np
from pathlib import Path
p=Path(__file__).parent
for name in sys.argv[1:]:
 path=p/'outputs'/(name+'.mp4');cap=cv2.VideoCapture(str(path),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1]);n=int(cap.get(cv2.CAP_PROP_FRAME_COUNT));assert n>0
 imgs=[]
 for i in sorted(set(np.linspace(0,n-1,16,dtype=int))):
  cap.set(cv2.CAP_PROP_POS_FRAMES,int(i));ok,img=cap.read();assert ok
  img=cv2.resize(img,(320,180),interpolation=cv2.INTER_AREA);cv2.rectangle(img,(0,0),(44,24),(15,15,15),-1);cv2.putText(img,str(i),(3,17),0,.5,(255,255,255),1,16);imgs.append(img)
 cv2.imwrite(str(p/'shots'/(name+'.jpg')),np.vstack([np.hstack(imgs[i:i+4]) for i in range(0,16,4)]))
