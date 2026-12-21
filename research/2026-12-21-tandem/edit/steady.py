"""Camera corrections only, without compositing temporal neighbours or altering cadence."""
from sequence import *
import cv2 as cv,numpy as np
cv.setNumThreads(1)
# Keep a horizon / cab reference, or the middle of the grille in the moving-car shots.
rects={'clasp':(530,167,1197,514),'wheel':(345,50,1287,583),'mic':(230,89,1147,591),
 'pinch':(190,257,1174,641),'bait':(425,78,910,570),'turn':(127,115,968,489),
 'hit':(0,34,1344,340),'lead':(94,62,1250,540),'out':(434,127,1280,684)}
def delta(old,img,rect):
 x,y,u,v=rect
 mask=np.zeros_like(img);mask[y:v,x:u]=255
 p=cv.goodFeaturesToTrack(old,400,.016,12,mask=mask,blockSize=7)
 if p is None or len(p)<14:return np.zeros(2)
 q,status,e=cv.calcOpticalFlowPyrLK(old,img,p,None,winSize=(25,25),maxLevel=3)
 good=(status.ravel()==1)&(e.ravel()<20)
 if good.sum()<13:return np.zeros(2)
 a,b=p[good].reshape(-1,2),q[good].reshape(-1,2)
 aff,fit=cv.estimateAffinePartial2D(a,b,ransacReprojThreshold=2.4)
 if aff is None or fit.sum()<len(p)*.29:return np.zeros(2)
 mid=np.array([(x+u)/2,(y+v)/2])
 d=aff @ np.r_[mid,1]-mid
 return d if np.linalg.norm(d)<32 else np.zeros(2)
def track(r):
 cap=cv.VideoCapture(str(path(r)),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2]);cap.set(1,r['first'])
 prev=None;pos=[np.zeros(2)]
 for i in range(r['first'],r['end']):
  ok,im=cap.read();assert ok
  gray=cv.cvtColor(im,cv.COLOR_BGR2GRAY)
  if prev is not None:pos.append(pos[-1]+delta(prev,gray,rects[r['key']]))
  prev=gray
 cap.release()
 raw=np.array(pos)
 smooth=cv.GaussianBlur(raw,(1,13),2.35,borderType=cv.BORDER_REFLECT)
 shift=np.clip(.76*(smooth-raw),-9,9)
 return np.round(shift,2)
def render(p,xy):
 x,y=xy
 if abs(x)<.08 and abs(y)<.08:return p
 return cv.warpAffine(p,np.float32([[1,0,x],[0,1,y]]),(1344,768),flags=cv.INTER_LANCZOS4,borderMode=cv.BORDER_REFLECT_101)
if __name__=='__main__':
 cv.setRNGSeed(64)
 tracks={}
 selected=sys.argv[1:]
 for r in rows():
  k=r['key']
  if k not in selected:continue
  shifts=track(r)
  print(k,np.abs(shifts).max(axis=0),np.std(shifts,axis=0).round(2))
  tracks[k]=dict(first=r['first'],clip=r['clip'],xy=shifts.tolist())
 (D/'edit/camera.json').write_text(json.dumps(tracks,ensure_ascii=False)+'\n')
