from pathlib import Path
import cv2 as cv,numpy as np,sys,json
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1]
Q=D.parents[1]/'.runtime/parallax'
def load(path,ids):
 c=cv.VideoCapture(str(path),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 assert int(c.get(7))==690
 out=[]
 for i in range(690):
  assert c.grab()
  if i in ids:out.append(c.retrieve()[1])
 c.release();return out
def title(raw,t):
 im=cv.resize(raw,(426,198),interpolation=cv.INTER_AREA)
 for color,width in [((5,5,5),3),((220,248,255),1)]:cv.putText(im,t,(7,19),0,.5,color,width,cv.LINE_AA)
 return im
ids=[5,78,124,178,225,349,560]
files=[D/'outputs/guide-120.mp4']+sorted((D/'takes').glob('variant-?.mp4'))
allviews=[load(f,ids)for f in files]
for j in [0,1]:
 part=range(4) if not j else range(4,len(ids))
 out=np.vstack([np.hstack([title(seq[i],f'{f.stem} {ids[i]}')for f,seq in zip(files,allviews)])for i in part])
 cv.imwrite(str(D/f'evidence/variants-{j+1}.jpg'),out,[cv.IMWRITE_JPEG_QUALITY,96])
cv.imwrite(str(Q/'detail.jpg'),np.vstack([np.hstack([cv.resize(seq[j][r:r+220,c:c+430],(300,154),interpolation=cv.INTER_AREA) for seq in allviews])for j,r,c in [(1,195,480),(3,310,530),(6,260,426)]]))
