"""Check the second print, including cues and louver persistence in the released video."""
import cv2 as cv,numpy as np,hashlib,json
from pathlib import Path
w=Path(__file__).resolve().parents[1]
cv.setNumThreads(1)
a,b=[json.loads((w/f'logs/{n}.json').read_text()) for n in ('contact','final')]
diff=[x['shot'] for x,y in zip(a['shots'],b['shots']) if x['file']!=y['file']]
assert diff==[87,108]
assert (b['audio']['sha256']==hashlib.sha256((w/'sync/program.m4a').read_bytes()).hexdigest())
assert all(b['shots'][k-1]['repeated_output_frames']==0 for k in (86,87,88,89,108))
def cap(n):
 f=cv.VideoCapture(str(w/f'outputs/{n}.mp4'),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,1])
 assert f.isOpened() and int(f.get(7))==7200
 return f
films=cap('contact-screen'),cap('final-screen')
def compare(ids,rect,cols,name):
 frames=[];delta=[]
 for f in films:
  f.set(1,ids[0]); assert f.get(1)==ids[0]
 for i in range(min(ids),max(ids)+1):
  tiles=[]
  for f in films:
   assert f.grab()
   if i in ids:
    im=f.retrieve()[1];x,y,r,h=rect;tiles.append(im[y:y+h,x:x+r].copy())
  if i not in ids:continue
  delta.append([i,round(float(cv.absdiff(*tiles).mean()),4)])
  tile=np.vstack(tiles)
  cv.putText(tile,str(i),(6,18),cv.FONT_HERSHEY_SIMPLEX,.46,(0,0,0),3,cv.LINE_AA)
  cv.putText(tile,str(i),(6,18),cv.FONT_HERSHEY_SIMPLEX,.46,(255,255,255),1,cv.LINE_AA)
  frames.append(tile)
 assert len(frames)%cols==0
 picture=np.vstack([np.hstack(frames[k:k+cols]) for k in range(0,len(ids),cols)])
 assert cv.imwrite(str(w/f'check/{name}.jpg'),picture,[1,95])
 return delta
cues=compare([4609,4610,4626,4640,4665,4666,4682,4726],(405,483,470,117),4,'lines')
glass=compare([6307,6325,6335,6339,6343,6346,6351,6363],(165,87,438,219),4,'glass')
for c in films:c.release()
assert cues[0][1]<cues[1][1] and cues[4][1]<cues[5][1]
result=dict(shot_cache_changes=diff,print='final-screen',surrounding_crop_mae_same_ordinal=dict(cues=cues,glass=glass))
(w/'check/result.json').write_text(json.dumps(result,indent=1)+'\n')
print(result)
