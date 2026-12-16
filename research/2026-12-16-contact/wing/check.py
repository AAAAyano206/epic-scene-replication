"""Inspect matching wing, glass, mirror and door crops from the three same-camera prints."""
from pathlib import Path
import cv2 as cv, numpy as np, json
here=Path(__file__).resolve().parent
cv.setNumThreads(1)
files=[here.parent/f/'arrival.mp4' for f in ['hinge','louvers','wing']]
caps=[cv.VideoCapture(str(p),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])for p in files]
assert all(c.isOpened() and c.get(5)==24 and c.get(7)==136 for c in caps)
rows=[[],[],[]];data=[];prev=None
for i in range(136):
 ims=[c.read()[1]for c in caps]
 assert all(im.shape==(768,1344,3)for im in ims)
 if i in [0,8,16,24,30,34,40,44]:
  for j,im in enumerate(ims):
   k=im[294:402,308:556].copy()
   cv.putText(k,str(i),(6,15),cv.FONT_HERSHEY_SIMPLEX,.5,(255,255,255),1,16)
   rows[j].append(k)
 def diff(x0,y0,x1,y1):
  return [round(float(cv.absdiff(ims[0][y0:y1,x0:x1],im[y0:y1,x0:x1]).mean()),3)for im in ims[1:]]
 step=float(cv.absdiff(prev,ims[2]).mean())if i else None
 if i:assert step>0
 data.append(dict(i=i,support=diff(350,361,397,381),door=diff(560,390,1080,540),mirror=diff(880,285,1060,410),step=step))
 prev=ims[2]
for c in caps:assert not c.read()[0];c.release()
cv.imwrite(str(here/'plate.jpg'),np.vstack([np.hstack(r[a:a+4])for a in (0,4)for r in rows]),[cv.IMWRITE_JPEG_QUALITY,97])
(here/'check.json').write_text(json.dumps(data,indent=1)+'\n')
print(np.mean([k['support']for k in data[:16]],axis=0),max(k['mirror'][1]for k in data),max(k['door'][1]for k in data))
