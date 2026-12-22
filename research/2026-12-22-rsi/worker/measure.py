"""Pilot only. Fixed image windows and RAFT track local coherence, never certify force or identity."""
from pathlib import Path
import json,sys,hashlib,csv
import cv2 as cv,numpy as np
cv.setNumThreads(1)
d=Path(__file__).resolve().parents[1]
def sha(p):
 with open(p,'rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def flow_at(m,p):
 return cv.remap(m,((p-.25)/6).astype('f').reshape(-1,1,2),None,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE).reshape(-1,2)
def track(flow,box,start,stop):
 x,y,w,h=box
 a,b=np.meshgrid(np.arange(x,x+w,5),np.arange(y,y+h,5));src=np.column_stack([a.ravel(),b.ravel()]).astype('f')
 keep=np.ones(len(src),bool);p=src.copy();rows=[]
 for frame in range(start,stop):
  f=flow_at(flow[frame,0],p);p+=f
  err=np.linalg.norm(flow_at(flow[frame,1],p)+f,axis=1)
  keep&=(err<2.5)&(p[:,0]>0)&(p[:,0]<1344)&(p[:,1]>0)&(p[:,1]<624)
  if keep.mean()<.45:break
  X=np.column_stack([src[keep],np.ones(keep.sum())]);Y=p[keep]
  fit=X @ np.linalg.lstsq(X,Y,rcond=None)[0]
  rows.append([frame+1,round(float(np.percentile(np.linalg.norm(Y-fit,axis=1),90)),4),round(float(keep.mean()),4)])
 return dict(samples=len(rows),expected=stop-start,retained=round(float(keep.mean()),4),px=round(float(np.median([r[1] for r in rows])),4) if len(rows)==stop-start else None,frames=rows)
def run(r,name,fp):
 ev=d/r/'evidence'; prev=d.parent/'2026-12-22-keelson'
 if r=='g0':
  movie=(prev/'outputs'/(name+'.mp4')) if name!='light' else d.parent/'2026-12-22-negative/outputs/final.mp4'
  meta=prev/'evidence'/(name+'-flow.json')
 else:
  movie=d/r/'outputs'/(name+'.mp4');meta=ev/(name+'-flow.json')
 source=sha(movie);assert source==json.loads(meta.read_text())['source_hash']
 flow=np.load(fp)['grid'].astype('f')/32
 assert flow.shape==(95,2,104,224,2)
 windows=dict(rear=((419,335,77,35),36,45),landing=((354,324,151,67),40,55),slide=((749,345,68,33),60,95),plate=((300,354,102,33),60,95))
 tracks={k:track(flow,*args) for k,args in windows.items()}
 cap=cv.VideoCapture(str(movie)); pts=[]; center=[]
 for i in range(96):
  ok,im=cap.read();assert ok
  if 40<=i<=55:
   roi=im[480:553,399:836]
   b,g,red=cv.split(roi.astype('f'));m=(red>155)&(g>76)&(red>1.14*g)&(g>b*1.1)
   y,x=np.where(m);center.append([i,None if len(x)<5 else int(np.median(x)+399),len(x)])
  if i in [36,40,60]:
   for box,s,e in windows.values():
    if i==s:
     x,y,w,h=box;cv.rectangle(im,(x,y),(x+w,y+h),(45,210,230),2)
   pts.append(cv.resize(im,(448,208),interpolation=cv.INTER_AREA))
 cap.release()
 cv.imwrite(str(ev/(name+'-boxes.jpg')),np.hstack(pts))
 jumps=[abs(a[1]-b[1]) for a,b in zip(center,center[1:]) if a[1]!=None and b[1]!=None]
 result=dict(sha256=source,flow_sha256=sha(fp),windows=windows,tracks=tracks,bright_centers=center,missing=sum(c[1]==None for c in center),max_jump=max(jumps,default=None))
 (ev/(name+'-probe.json')).write_text(json.dumps(result,indent=1)+'\n')
 print(name,[v['px'] for v in tracks.values()],result['missing'],result['max_jump'])
if __name__=='__main__':run(*sys.argv[1:])
