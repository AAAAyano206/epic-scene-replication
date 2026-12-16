import glob,cv2,numpy as np
cv2.setNumThreads(1)
rows=[]
for n in ('press','roll','scrape','quay'):
 row=[]
 for suf in ('','-b','-c'):
  key=n+suf
  a=cv2.imread(key+'.png');im=cv2.resize(a,(412,235),interpolation=cv2.INTER_AREA) if a is not None else np.zeros((235,412,3),np.uint8)
  cv2.putText(im,key,(10,25),0,.75,(0,255,255),2);row.append(im)
 rows.append(np.hstack(row))
cv2.imwrite('picks.jpg',np.vstack(rows))
