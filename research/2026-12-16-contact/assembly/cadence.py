"""Compare each frame of both viewing extracts to the exact decoded feature ordinal."""
from pathlib import Path
from edition import timed,file as version,captions,programme
import cv2 as cv,json,numpy as np
w=Path(__file__).resolve().parents[1]
d=w/'outputs'
cv.setNumThreads(1)
def video(n):
 c=cv.VideoCapture(str(d/version(n+'.mp4')),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
 assert c.isOpened()
 return c
def frame(c):
 ok,f=c.read();assert ok
 return cv.resize(f,(448,210),interpolation=cv.INTER_AREA)
def difference(a,b):return float(cv.absdiff(a,b).mean())
src=video('contact');src.set(1,4536);assert src.get(1)==4536
a,h,b=map(video,['action','half','compare'])
samples=[];errs=[];prev=None;gain=[];dupes=[];cuts=[]
for k in range(496):
 f=frame(src);t=frame(a);l=frame(h);r=frame(h)
 good,x=b.read();assert good
 new=cv.resize(x[480:],(448,210),interpolation=cv.INTER_AREA)
 errors=list(map(lambda x:difference(f,x),[t,l,r,new]))
 errs.append(errors);dupes.append(difference(l,r))
 if prev is not None:
  diff=difference(prev,f)
  if diff>1.5:
   gain.append([difference(prev,img)-err for img,err in zip((t,l,r,new),errors)])
 if k in (0,22,44,48,65,66,80,90,93,103,113,160,223,224,238,249,269,270,289,331,366,390,411,495):
  cv.putText(t,str(4536+k),(8,21),cv.FONT_HERSHEY_SIMPLEX,.57,(0,0,0),3,cv.LINE_AA)
  cv.putText(t,str(4536+k),(8,21),cv.FONT_HERSHEY_SIMPLEX,.57,(255,255,255),1,cv.LINE_AA)
  samples.append(t)
 if k in [0,65,66,90,103,223,224,269,270,495]:cuts.append([k]+errors)
 prev=f
for c in [a,h,b]:assert not c.read()[0];c.release()
src.release()
cv.imwrite(str(w/'review'/version('window.jpg')),np.vstack([np.hstack(samples[j:j+4]) for j in range(0,len(samples),4)]),[1,95])
e=np.array(errs);gap=np.array(gain)
stats=dict(range_inclusive=[4536,5031],n=496,columns=['action','half_even','half_odd','comparison_lower'],mean_absolute_byte_error=e.mean(axis=0).tolist(),maximum=e.max(axis=0).tolist(),pairs_mae_max=max(dupes),tested_distinct_pairs=len(gap),wins_over_previous=(gap>0).sum(axis=0).tolist(),edges=cuts)
(w/'logs'/version('cadence.json')).write_text(json.dumps(stats,indent=1)+'\n')
print({k:v for k,v in stats.items() if k not in ['edges']})
assert (e[:,:3].max()<2.2) and e[:,3].max()<4.7
assert np.all(gap>0)
