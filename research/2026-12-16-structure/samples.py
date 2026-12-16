from pathlib import Path
import sys,cv2,numpy as np
w=Path(__file__).resolve().parent
cv2.setNumThreads(1)
for k in sys.argv[1:]:
 p=Path(k) if k.endswith('.mp4') else w/'outputs'/(k+'.mp4')
 cap=cv2.VideoCapture(str(p),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,1])
 n=int(cap.get(7));assert n>11
 tiles=[]
 for f in np.linspace(0,n-1,12,dtype=int):
  cap.set(1,int(f));ok,im=cap.read();assert ok
  r=cv2.resize(im,(384,round(im.shape[0]*384/im.shape[1])),interpolation=cv2.INTER_AREA)
  cv2.rectangle(r,(0,0),(50,23),(0,0,0),-1)
  cv2.putText(r,str(f),(3,18),0,.62,(242,242,242),1,cv2.LINE_AA);tiles.append(r)
 cap.release()
 cv2.imwrite(str(w/'shots'/(p.stem+'.jpg')),np.vstack([np.hstack(tiles[j:j+3])for j in range(0,12,3)]))
