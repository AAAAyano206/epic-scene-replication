"""Compile two disjoint deformation fields for the H3 spatial-temporal grid."""
from pathlib import Path
import hashlib,json,sys
import numpy as np
import cv2 as cv
cv.setNumThreads(1)
D=Path(__file__).resolve().parents[1];F=D.parent/'2026-12-22-foundry'
def data(fp):return np.load(fp,allow_pickle=False)
g=data(F/'geometry/target.npz');o=data(F/'geometry/occlusion.npz')
a=data(F/'g12/programs/panels.npz');h=data(F/'g13/programs/history.npz')
k=data(D.parent/'2026-12-22-keelson/physics/hold-input.npz')
xyz=g['local_xyz'];cf=a['confidence'];xy=a['xy']
assert np.array_equal(g['physics_tick'],np.arange(96)*5)
assert np.max(np.abs(xyz[31:42,22:]-xyz[31,22:]))<1.e-5
assert np.max(np.abs(xyz[47:,8:22]-xyz[47,8:22]))<1.e-5
# Two boundaries of the painted side after first contact. Interpolate along
# physical longitudinal arc, not a screen-space bounding box.
def sample(line,u):
 s=np.linspace(0,1,len(line));return np.array([np.interp(u,s,x) for x in line.T])
def door(i,u,v):
 return (1-v)*sample(xy[i,3],u)+v*sample(xy[i,0],u)
# Tracked lower framed glass silhouette of the G10 plate, not a visible roof panel.
marks=np.array([[39,728,412,837,370,765,488],[41,698,408,831,374,754,510],
 [44,636,438,815,399,681,527],[48,575,446,803,390,616,519],
 [54,541,444,789,383,585,517],[61,518,445,795,379,564,508],
 [68,502,439,790,375,555,499],[75,515,438,809,393,566,498],
 [84,543,450,810,391,578,510],[95,565,460,830,406,615,522]])
def rail(i,u,v):
 origin,end,foot=np.array([np.interp(i,marks[:,0],s) for s in marks.T[1:]]).reshape(3,2)
 return origin+(end-origin)*u*(1-.71*v)+(foot-origin)*v
def binat(t,point):
 x,y=np.floor((point+[0,72])/32).astype(int)
 assert 0<=x<42 and 0<=y<24
 return t*1008+y*42+x
def lookup(t,point):
 p=(point+[0,72])/32-.5
 x,y=np.floor(p).astype(int);dx,dy=p-[x,y]
 assert 0<x<41 and 0<y<23
 q=t*1008+42*y+x
 return [q,q+1,q+42,q+43],[(1-dx)*(1-dy),dx*(1-dy),(1-dx)*dy,dx*dy]
def knots(p):
 s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(p,axis=0),axis=1))]
 return s/s[-1]
def center(row):
 y,x=divmod(row%1008,42)
 return np.array([x*32+16,y*32-56])
def make():
 result={}
 def write(code,part,t,i,vid,u,v,q,src,donor,avoid,gain,force,mm):
  row=binat(t,q)
  rr,ww=lookup(src,donor+center(row)-q)
  key=(code,row);merit=gain*np.exp(-np.linalg.norm(center(row)-q)/32.)
  if key in result and result[key][0]>=merit:return
  result[key]=(merit,dict(rows=int(row),part=part,stamp=i,vertex=vid,peer=rr,weight=ww,other=int(binat(t,avoid)),
                       gain=float(gain),source=src,force=float(force),mm=float(mm),uv=[float(u),float(v)]))
 for t in [9,10,11]:
  i=round(3.4*t); j=27 if t==9 else 31;anchor=8 if t==9 else 9
  assert h['freeze'][i,3] and h['freeze'][j,3]
  # Re-use the exact same physical crease anchor after unload. Do not feed
  # accumulating predicted damage back into the next instant.
  for l,u in enumerate(knots(xyz[31,22:])):
   vid=22+l
   weight=min(cf[i,3].mean(),cf[j,3].mean())
   for v in [-.27,.12,.53,.87]:
    q=door(i,u,v)
    write('door',3,t,i,vid,u,v,q,anchor,door(j,u,v),door(i,u,1.64),
          weight*(.68+.32*float(o['score'][i,vid])),0,0)
 # Per-side longitudinal compression follows the physical vertex histories.
 for t in range(12,22):
  i=round(t*3.4); R=k['rotation'][5*i]
  for l,u in enumerate(knots(xyz[39,8:15])):
   ids=np.array([8+l,15+l]);before=xyz[39,ids];after=xyz[i,ids]
   travel=(after-before) @ R.T
   prev=xyz[max(39,i-3),ids]
   speed=np.linalg.norm(after-prev,axis=1).max()/.14
   for v in [.12,.42,.74]:
    # Near / far roof rails, in the body frame. No roof pixels copied from CG.
    r=.8 if v<.5 else .35
    dv=r*travel[0]+(1-r)*travel[1]
    px=1120/np.clip(g['depth'][i,ids].mean(),7,18)
    shift=np.array([dv[0]+.24*dv[1],-dv[2]])*px
    shift=np.clip(shift,-20,20)
    load=np.clip(speed,0,1)
    mm=1000*np.linalg.norm(dv)
    if h['roof_history_m'][i]<=0 or mm<3:continue
    q=rail(i,u,v)
    # Move the hidden support strip but pin its road boundary. Source V is
    # sampled in this very time block, not on the earlier upright vehicle.
    gain=np.clip((mm/130)*(.63+.37*load),.14,1.)
    write('roof',4 if v>.5 else 0,t,i,int(ids[int(v>.5)]),u,v,q,t,q-shift*(1-.38*v),rail(i,u,-.38),gain,load,mm)
 return result
def build(folder,sets):
 r=make()
 assert len(r)==len(set(key[1] for key in r))
 for name,flags in sets.items():
  entries=[x[1] for (branch,row),x in sorted(r.items()) if branch in flags]
  z={key:np.asarray([x[key] for x in entries],dtype='i8' if key in ('rows','peer','stamp','part','other','vertex','source') else 'f4') for key in entries[0]}
  assert np.allclose(z['weight'].sum(1),1) and len(np.unique(z['rows']))==len(entries)
  np.savez_compressed(folder/(name+'.attn.npz'),**z)
  log=dict(flags=flags,counts={str(i):int((z['stamp']==i).sum()) for i in np.unique(z['stamp'])},
           rows=len(entries),parts=np.bincount(z['part'],minlength=6).tolist(),mm=[float(z['mm'].min()),float(z['mm'].max())])
  print(name,log)
  (folder/(name+'-map.json')).write_text(json.dumps(log,indent=1)+'\n')
def proof(folder):
 cap=cv.VideoCapture(str(F/'g10/programs/motion.mp4'));out=[]
 r=make()
 for t in range(72):
  ok,im=cap.read();assert ok
  if t not in (31,34,37,41,44,48,51,61):continue
  for (_,row),(_,x) in r.items():
   if x['stamp']!=t:continue
   b=center(row).astype(int)
   color=(60,212,247) if x['part']==3 else (200,235,80)
   cv.rectangle(im,tuple(b-15),tuple(b+15),color,1)
   cv.putText(im,str(x['vertex']),tuple(b+[-9,4]),0,.37,color,1,cv.LINE_AA)
  crop=im[150:560,320:990].copy()
  cv.putText(crop,'F'+str(t),(12,29),0,.8,(255,255,255),2,cv.LINE_AA);out.append(crop)
 cap.release()
 cv.imwrite(str(folder/'bindings.jpg'),np.vstack([np.hstack(out[i:i+2]) for i in range(0,8,2)]))
if __name__=='__main__':
 folder=D/'first/evidence'
 build(folder,dict(door=['door'],roof=['roof'],both=['door','roof']))
 proof(folder)
