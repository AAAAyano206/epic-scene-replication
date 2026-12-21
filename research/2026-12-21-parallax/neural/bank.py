"""Use only project-generated imagery as photographic targets. No film frames."""
from pathlib import Path
import cv2 as cv,numpy as np,json,hashlib
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1]
base=D.parent
Q=D.parents[1]/'.runtime/parallax/neural'
Q.mkdir(exist_ok=True,parents=True)
files=[base/'2026-12-21-crosshaul-recut/takes'/f'{n}.mp4'for n in ('weight','rush','ambush','squeeze','forked','cutpost','rim')]+[base/'2026-12-21-emulsion/takes'/f'{n}.mp4'for n in ('patrol','district','river')]
a=np.load(Q.parent/'masks.npy',mmap_mode='r')
np.savez_compressed(Q/'layers.npz',layers=a)
records=[];idx=0
with (Q/'target.rgb').open('wb')as out:
 for f in files:
  cap=cv.VideoCapture(str(f),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
  n=int(cap.get(7));assert n>15,f
  ids=np.linspace(3,n-4,12,dtype=int)
  for i in range(n):
   if not cap.grab():break
   if i in ids:
    pic=cap.retrieve()[1];h,w=pic.shape[:2]
    out.write(cv.resize(pic[round(h*.095):round(h*.905)],(672,312),interpolation=cv.INTER_AREA)[:,:,::-1].tobytes());idx+=1
  cap.release()
  records.append(dict(path=str(f.relative_to(base)),indices=ids.tolist(),sha256=hashlib.sha256(f.read_bytes()).hexdigest()))
assert idx==120
(D/'evidence/targets.json').write_text(json.dumps(records,indent=1)+'\n')
