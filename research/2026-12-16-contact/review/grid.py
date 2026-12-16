"""Inspect generated sources without upconverting cadence, at key ordinals or equal intervals."""
import cv2 as cv,numpy as np,sys,argparse
from pathlib import Path
cv.setNumThreads(1)
ap=argparse.ArgumentParser()
ap.add_argument('dest',type=Path)
ap.add_argument('images',type=Path,nargs='+')
ap.add_argument('--columns',type=int,default=3)
ap.add_argument('--width',type=int,default=410)
ap.add_argument('--sample',type=int,default=12)
ap.add_argument('--frames',type=str)
ap.add_argument('--crop',type=str)
a=ap.parse_args()
def frames(p):
 if p.suffix in {'.png','.jpg','.webp'}:
  yield cv.imread(str(p)),p.stem
  return
 c=cv.VideoCapture(str(p),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
 count=int(c.get(7))
 assert count>0,p
 idx=[int(t) for t in a.frames.split(',')] if a.frames else np.linspace(0,count-1,a.sample).round().astype(int)
 print(p.name,int(c.get(3)),int(c.get(4)),count,c.get(5),flush=True)
 for i in range(count):
  if not c.grab():raise RuntimeError(i)
  if i in idx:yield c.retrieve()[1],p.stem+' '+str(i)
 c.release()
tiles=[]
for p in a.images:
 for f,txt in frames(p):
  if a.crop:
   x,y,w,h=map(int,a.crop.split(','));f=f[y:y+h,x:x+w]
  tile=cv.resize(f,(a.width,round(f.shape[0]*a.width/f.shape[1])),interpolation=cv.INTER_AREA)
  for width,val in [(3,(0,0,0)),(1,(255,255,255))]:
   cv.putText(tile,txt,(6,18),cv.FONT_HERSHEY_SIMPLEX,.48,val,width,cv.LINE_AA)
  tiles.append(tile)
while len(tiles)%a.columns:tiles.append(np.zeros_like(tiles[0]))
assert cv.imwrite(str(a.dest),np.vstack([np.hstack(tiles[j:j+a.columns]) for j in range(0,len(tiles),a.columns)]),[1,94])
