"""Registered plates for the rigid world. No whole-frame temporal compositing."""
from scenery import D,T,Q,cv,np
from pathlib import Path
import json
cv.setNumThreads(1)
def grab(p,index=0):
 cap=cv.VideoCapture(str(p),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 if index:cap.set(cv.CAP_PROP_POS_FRAMES,index)
 ok,out=cap.read();cap.release()
 if not ok:raise ValueError((p,index))
 return out
def pan(p):
 # Track a virtual entrance pupil across the generated plate. A narrow strip
 # owns each world position. Only butt joints, no blending of adjacent times.
 film=cv.VideoCapture(str(p),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 dx=[0.];prev=None;quality=[]
 while True:
  ok,fr=film.read()
  if not ok:break
  im=cv.cvtColor(cv.resize(fr,(672,384),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY)
  if prev is not None:
   a=cv.goodFeaturesToTrack(prev,360,.012,10)
   b,st,err=cv.calcOpticalFlowPyrLK(prev,im,a,None,winSize=(21,21),maxLevel=3)
   delta=(a-b)[(st>0)&(err<25)]
   shift=float(np.median(delta[:,0]))*2 if len(delta)>12 else 0.
   dx.append(dx[-1]+shift);quality.append(len(delta))
  prev=im
 film.release()
 lo,hi=int(np.argmin(dx)),int(np.argmax(dx))
 if hi<lo:lo,hi=hi,lo
 sign=1 if dx[hi]>dx[lo] else -1
 frames=[lo]
 for i in range(lo+1,hi):
  if (dx[i]-dx[frames[-1]])*sign>185:frames.append(i)
 if abs(dx[hi]-dx[frames[-1]])>65:frames.append(hi)
 frames=sorted(frames,key=lambda i:dx[i])
 path=Q/(p.stem+'-pan.jpg')
 x0=dx[frames[0]]
 offsets=[round(dx[i]-x0)for i in frames]
 assert offsets[-1]<15000
 mat=np.zeros((768,offsets[-1]+1344,3),np.uint8)
 for j,(i,x) in enumerate(zip(frames,offsets)):
  src=grab(p,i)
  cut=0 if j==0 else max(0,672-(x-offsets[j-1])//2)
  mat[:,x+cut:x+1344]=src[:,cut:]
 cv.imwrite(str(path),mat,[cv.IMWRITE_JPEG_QUALITY,98])
 (D/'evidence'/(p.stem+'-strip.json')).write_text(json.dumps(dict(used=frames,x=offsets,median_tracked=int(np.median(quality)),source=p.name),indent=1)+'\n')
 return mat
def fracture():
 # An impact cone in laminated windscreen coordinates and smaller tempered
 # side-light pellets. This field adheres to the undeformed pane.
 rng=np.random.default_rng(529108)
 size=(768,1536)
 lines=np.zeros(size,np.uint8)
 for x,y,strands in ((238,139,46),(1172,96,36),(727,38,27)):
  for theta in rng.uniform(0,2*np.pi,strands):
   angle=theta;pt=np.array([x,y],float)
   length=int(rng.uniform(14,69))
   for j in range(length):
    angle+=rng.normal(0,.113)
    b=pt+np.array([np.cos(angle),np.sin(angle)])*rng.uniform(3.,15.)
    cv.line(lines,tuple(pt.round().astype(int)),tuple(b.round().astype(int)),int(rng.integers(128,255)),1,cv.LINE_AA)
    if rng.random()<.12:
     c=pt+np.array([np.cos(angle+.82),np.sin(angle+.82)])*rng.uniform(7.,43.)
     cv.line(lines,tuple(pt.round().astype(int)),tuple(c.round().astype(int)),145,1,cv.LINE_AA)
    pt=b
  for radius in np.geomspace(5,116,11):
   arc=np.linspace(0,2*np.pi,65)
   uv=radius*rng.uniform(.92,1.08,(65,1))*np.column_stack([np.cos(arc),np.sin(arc)])+[x,y]
   cv.polylines(lines,[uv.round().astype('i')],True,170,1,cv.LINE_AA)
 seeds=np.full(size,255,np.uint8)
 seeds[rng.integers(0,size[0],7800),rng.integers(0,size[1],7800)]=0
 _,labels=cv.distanceTransformWithLabels(seeds,cv.DIST_L2,5,labelType=cv.DIST_LABEL_PIXEL)
 edge=(cv.dilate(labels.astype('f'),None)!=labels).astype(np.uint8)*241
 grain=rng.integers(0,256,labels.max()+1,dtype=np.uint8)[labels]
 return np.dstack((grain,edge,lines))
def still(tag):
 a=cv.imread(str(D.parent/'2026-12-21-emulsion/stills'/(tag+'.png')))
 if a is None:raise FileNotFoundError(tag)
 return a
def materials():
 return {'citytex':cv.imread(str(Q/'district-pan.jpg')),'bodytex':still('patrol'),
         'bridge':cv.imread(str(Q/'river-pan.jpg')),'fracture':fracture(),
         'belly':still('frame'),'tailtex':grab(D.parent/'2026-12-21-emulsion/takes/patrol.mp4',84),
         'rearplate':still('rear'),'pavement':still('pavement')}
if __name__=='__main__':
 Q.mkdir(exist_ok=True,parents=True)
 for name in ['district','river']:
  p=D.parent/'2026-12-21-emulsion/takes'/(name+'.mp4')
  if p.exists():
   im=pan(p)
   print(name,im.shape)
