"""Decompose the actual additive guidance into coefficients on the same image and its low band."""
import ast,json
from pathlib import Path
import numpy as np,cv2
cv2.setNumThreads(1)
D=Path(__file__).resolve().parents[1]
def read_schedule():
 tree=ast.parse((D/'worker/constraint.py').read_text())
 for x in ast.walk(tree):
  if not isinstance(x,ast.Assign) or not isinstance(x.targets[0],ast.Name):continue
  if x.targets[0].id=='schedule':weights=np.array(ast.literal_eval(x.value))
  if x.targets[0].id=='field_mix' and isinstance(x.value,ast.Subscript):mix=ast.literal_eval(x.value.value)
 return weights,mix
def pool(a,axis,n):
 size=a.shape[axis]
 b=np.moveaxis(a,axis,0)
 return np.moveaxis(np.stack([b[(i*size)//n:((i+1)*size+n-1)//n].max(0) for i in range(n)]),0,axis)
def maps(path,name):
 records=[json.loads(x) for x in (D/'g1/evidence'/(name+'.ndjson')).read_text().splitlines()]
 shape=next(r['shape'] for r in records if r['event']=='encoded')
 data=[]
 for k in ['identity','contact','damage']:
  with np.load(path) as z:a=z[k]
  for axis,n in enumerate(shape):a=pool(a,axis,n)
  a=a.astype(float)/255
  box=lambda x:cv2.boxFilter(x,-1,(3,3),normalize=False,borderType=cv2.BORDER_CONSTANT)
  v=.84*a+.16*np.stack([box(m)/box(np.ones_like(m)) for m in a])
  log=next(r for r in records if r['event']=='field' and r['name']==k)
  assert abs(log['mean']-v.mean())<1e-5 and abs(log['peak']-v.max())<1e-5
  data.append(v)
 return np.stack(data)
def coeff(m):
 w,glob=read_schedule();out=[]
 for step in range(14):
  a,b,c=m*w[:,step,None,None,None]
  mix=glob[step]*(1-.5*np.maximum(a,np.maximum(b,c)).clip(0,1))
  gain=.96*(1-mix)/np.maximum(1.,a+b+c)
  out.append([mix+gain*(a+b+c),-gain*(.35*a+.08*b+.59*c)])
 return np.array(out)
def summary(dt):
 return dict(mean=float(dt.mean()),p99=float(np.quantile(dt,.99)),peak=float(dt.max()),fraction_gt_001=float((dt>.01).mean()),fraction_gt_005=float((dt>.05).mean()))
if __name__=='__main__':
 parent=coeff(maps(D.parent/'2026-12-22-keelson/inputs/gates.npz','ref')); report={}
 for var,n in [('rear','a'),('load','b'),('damage','c')]:
  delta=np.abs(parent-coeff(maps(D/'g1/inputs'/var/'gates.npz',n))).sum(1)
  # Bins overlapping frames 36..55, central lower rectangle. Diagnostic only.
  report[var]=dict(all=summary(delta),event_crop=summary(delta[:,10:17,10:22,7:30]))
  print(var,report[var]['event_crop'])
 (D/'g1/evidence/influence.json').write_text(json.dumps(report,indent=2)+'\n')
