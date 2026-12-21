"""Shot-local measurements only. Camera motion, optical effects and object motion can all contribute."""
from sequence import *
import numpy as np,cv2 as cv
cv.setNumThreads(1)
def measure(f,table):
 cap=cv.VideoCapture(str(f),cv.CAP_FFMPEG,[cv.CAP_PROP_N_THREADS,2])
 out=[];cv.setRNGSeed(71)
 for r in table:
  n=r['last']-r['start']
  prev=None;energy=[];flow=[];angles=[];jumps=[];dx=[];support=[]
  for i in range(n):
   ok,img=cap.read();assert ok
   im=cv.cvtColor(cv.resize(img,(672,312),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY)[:263,:]
   edge=cv.Laplacian(im,cv.CV_32F)
   energy.append(np.mean(np.abs(edge)))
   if prev is not None:
    jumps.append(cv.absdiff(im,prev).mean())
    p=cv.goodFeaturesToTrack(prev,350,.012,8,blockSize=7)
    aff=None
    if p is not None and len(p)>6:
     q,status,err=cv.calcOpticalFlowPyrLK(prev,im,p,None,winSize=(21,21),maxLevel=3)
     ix=(status.ravel()==1)&(err.ravel()<35)
     if ix.sum()>6:
      x=p[ix].reshape(-1,2);y=q[ix].reshape(-1,2)
      aff,fit=cv.estimateAffinePartial2D(x,y,ransacReprojThreshold=2.25)
    if aff is not None:
     delta=aff @ np.array([336,132,1])-[336,132]
     dx.append(delta);angles.append(np.arctan2(aff[1,0],aff[0,0])*57.3)
     flow.append(np.median(np.linalg.norm(y-x,axis=1)))
     support.append(fit.sum()/len(p))
    else:
     dx.append([0,0]);angles.append(0.);flow.append(0.);support.append(0)
   prev=im
  def perc(x,p):return round(float(np.percentile(x,p)),2)
  out.append(dict(shot=r['key'],frames=n,edge_p10=perc(energy,10),edge_p50=perc(energy,50),flow_p50=perc(flow,50),flow_p95=perc(flow,95),accel_p95=perc(np.linalg.norm(np.diff(dx,axis=0),axis=1),95),rotation_p95=perc(np.abs(angles),95),change_peak=perc(jumps,100),peak_frame=int(np.argmax(jumps)+1),fit_p50=perc(support,50)))
 assert not cap.read()[0];cap.release()
 return out
if __name__=='__main__':
 for tag,f,tbl in [('previous',PREV/'outputs/passage.mp4',json.loads((PREV/'evidence/selection.json').read_text())['edit']),('current',D/'outputs/tandem.mp4',rows())]:
  if not f.exists():continue
  results=measure(f,tbl)
  with (D/'evidence'/f'{tag}.tsv').open('w')as out:
   w=csv.DictWriter(out,results[0],delimiter='\t',lineterminator='\n');w.writeheader();w.writerows(results)
