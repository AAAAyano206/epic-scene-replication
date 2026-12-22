"""Compare the motion seen in preview encodes to motion after generation.
RAFT vectors are measured in source pixels, sampled every 6 pixels.
"""
from pathlib import Path
import hashlib,sys,json
import cv2 as cv,numpy as np
cv.setNumThreads(1)
D=Path(__file__).resolve().parent;E=D/'evidence'
F=D.parent/'2026-12-22-foundry'
sys.path.insert(0,str(F/'worker'))
from measure import flow_at
def field(root,n):
 f=Path(root)/'test'/(n+'-flow.npz')
 meta=json.loads((E/(n+'-flow.json')).read_text())
 video=Path(root)/(n+'.mp4') if n.endswith('-in') else D/'outputs'/(n+'.mp4')
 assert meta['source_hash']==hashlib.sha256(video.read_bytes()).hexdigest()
 return np.load(f)['grid'].astype('f')/32
def score(before,after,window):
 a,b,x,y,w,h=window
 u,v=np.meshgrid(np.arange(x,x+w,6),np.arange(y,y+h,6))
 pts=np.c_[u.ravel(),v.ravel()].astype('f')
 rows=[]
 for i in range(a,b):
  ok=np.ones(len(pts),bool)
  flow=[]
  for c in (before,after):
   delta=flow_at(c[i,0],pts);end=pts+delta
   ok&=(np.linalg.norm(delta+flow_at(c[i,1],end),axis=1)<2.5)&(end[:,0]>0)&(end[:,1]>0)&(end[:,0]<1344)&(end[:,1]<624)
   flow.append(delta)
  mag=np.linalg.norm(flow[1]-flow[0],axis=1)
  rows.append([i,round(float(ok.mean()),4)]+([round(float(np.percentile(mag[ok],p)),4) for p in (50,90)] if ok.mean()>=.45 else [None,None]))
 valid=[s for s in rows if s[-1] is not None]
 return dict(valid=len(valid),total=b-a,median_p50_p90=np.median(np.array(valid)[:,2:],axis=0).round(4).tolist() if valid else None,frames=rows)
if __name__=='__main__':
 windows={'old_door':[31,38,647,217,222,125],'landing':[39,55,360,382,478,146],'slide':[56,95,306,328,492,146],'street':[31,95,1012,156,272,382]}
 scores={'windows':windows}
 for n in ['plain','flat','depth','shell']:
  x=field(sys.argv[1],n+'-in');y=field(sys.argv[1],n)
  scores[n]={k:score(x,y,w) for k,w in windows.items()}
  print(n,[s['median_p50_p90'] for s in scores[n].values()])
 (E/'trajectory.json').write_text(json.dumps(scores,allow_nan=False,indent=1)+'\n')
