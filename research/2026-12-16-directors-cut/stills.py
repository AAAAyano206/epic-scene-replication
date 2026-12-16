"""Decode the actual V6 delivery. Extract the in, middle and last display frames of every edit."""
import cv2,numpy as np,json,hashlib,sys
from pathlib import Path
b=Path(__file__).resolve().parent;prev=b.parent/'2026-12-16-pickup';cache=b.parents[1]/'.runtime/director'
dest=b/'outputs/frames';dest.mkdir(parents=True,exist_ok=True);cache.mkdir(parents=True,exist_ok=True)
cv2.setNumThreads(1)
def read(p):return json.loads(p.read_text())
rows=read(prev/'edit.json');film=prev/'outputs/pickup-screen.mp4'
with film.open('rb') as src:assert hashlib.file_digest(src,'sha256').hexdigest()==read(prev/'logs/release.json')['release']['sha256']
def save(path,im,q=89):assert cv2.imwrite(str(path),im,[cv2.IMWRITE_JPEG_QUALITY,q])
cap=cv2.VideoCapture(str(film),cv2.CAP_FFMPEG,[cv2.CAP_PROP_N_THREADS,2])
clock=0;coll=[];spec=[]
for num,r in enumerate(rows,1):
 assert clock==r['at']
 sample=[];idx=[0,r['frames']//2,r['frames']-1]
 for j in range(r['frames']):
  assert cap.grab()
  if j in idx:
   ok,im=cap.retrieve();assert ok
   sample.append(cv2.resize(im,(480,225),interpolation=cv2.INTER_AREA))
 save(dest/f'{num:03}.jpg',np.hstack(sample))
 thumb=cv2.resize(sample[1],(296,139),interpolation=cv2.INTER_AREA)
 cv2.rectangle(thumb,(0,0),(47,22),(0,0,0),-1)
 cv2.putText(thumb,str(num),(4,17),0,.55,(100,235,255),1,16);coll.append(thumb)
 spec.append([x+clock for x in idx])
 clock+=r['frames']
 if len(coll)==25 or num==139:
  while len(coll)%5:coll.append(np.zeros_like(coll[0]))
  save(cache/f'board-{num}.jpg',np.vstack([np.hstack(coll[k:k+5]) for k in range(0,len(coll),5)]))
  print(num,flush=True);coll=[]
assert not cap.grab() and clock==7200
cap.release();(b/'evidence/frames.json').write_text(json.dumps(spec))
