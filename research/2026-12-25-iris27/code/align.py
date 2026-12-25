"""Fit one similarity transform on the fit group only by robust multiview reprojection."""
import cv2,numpy as np,json
from pathlib import Path
import concurrent.futures as ft
cv2.setNumThreads(1)
def matches(row):
 f=row['file'];d=Path('work/pairs')
 if not (d/f).exists() or row['group']!='fit':return
 a=cv2.imread(str(d/f),0);b=cv2.imread('data/photos/'+f,0)
 dep=cv2.imread(str(d/(f+'.png')),-1)/3000
 sift=cv2.SIFT_create(2200,contrastThreshold=.008)
 u,x=sift.detectAndCompute(a,None);v,y=sift.detectAndCompute(b,None)
 m=cv2.BFMatcher().knnMatch(x,y,k=2)
 pairs=[(u[r.queryIdx].pt,v[r.trainIdx].pt)for r,s in m if r.distance<s.distance*.77]
 if len(pairs)<4:return
 src,dst=np.array(pairs).transpose(1,0,2)
 fx,fy,cx,cy=row['K'];R=np.array(row['R']);C=np.array(row['C'])
 z=dep[tuple(np.rint(src).astype(int).T[::-1])]
 p=np.stack([(src[:,0]-cx)/fx,(src[:,1]-cy)/fy,np.ones_like(z)],1)*z[:,None]@R+C
 return np.column_stack([p,dst,np.tile(np.r_[R.flatten(),C],(len(p),1))])[z>.2]
rows=json.load(open('data/cameras.json'))
with ft.ThreadPoolExecutor(4) as pool:M=np.vstack([x for x in pool.map(matches,rows)if x is not None])
X=M[:,:3];target=M[:,3:5];R=M[:,5:14].reshape(-1,3,3);C=M[:,14:17]
def transform(a):return cv2.Rodrigues(a[:3])[0],a[3:6],np.exp(a[6])
def res(a):
 B,t,k=transform(a)
 Y=(R@(k*X@B.T+t-C)[:,:,None]).squeeze(-1)
 return Y[:,:2]/Y[:,2:]*rows[0]['K'][:2]+rows[0]['K'][2:]-target
def score(a):
 err=np.linalg.norm(res(a),axis=1)
 return [int((err<4).sum()),*np.percentile(err,[10,25,50,75]).round(3).tolist()]
a=np.zeros(7);base=score(a)
for s in [30,18,8,4,2]:
 for k in range(10):
  dr=res(a);w=1/(1+(dr*dr).sum(1)/s**2)
  jac=np.stack([(res(a+step)-dr)/.00001 for step in np.eye(7)*.00001],2)
  a-=np.linalg.lstsq((jac*w[:,None,None]).reshape(-1,7),(dr*w[:,None]).ravel(),rcond=None)[0]
print(len(X),base,score(a),a)
B,t,k=transform(a)
for row in rows:
 row['R']=(np.array(row['R'])@B).tolist()
 row['C']=((np.array(row['C'])-t)@B/k).tolist()
Path('data/corrected.json').write_text(json.dumps(rows))
Path('alignment.json').write_text(json.dumps(dict(parameters=a.tolist(),base=base,new=score(a),matches=len(X)),indent=1))
