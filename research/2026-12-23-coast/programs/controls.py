"""Transport D2 control maps with the foreground projection; no stale contacts in screen space."""
from pathlib import Path
import cv2 as cv,numpy as np,sys,json,hashlib
from coast import path,root,VX,VY
cv.setNumThreads(1)
prior=root.parent/'2026-12-22-stanchion/retake'
ev=root/'evidence'
base=root.parent/'2026-12-22-foundry/g10/programs/gates.npz'
def project(i,x,y):
 s=path(i)[2]
 return (x+.5-VX/32)*s+VX/32-.5,(y+.5-(VY+72)/32)*s+(VY+72)/32-.5
def row(i,r):
 t,y,x=r//1008,r//42%24,r%42
 u,v=project(i,x,y)
 return t*1008+int(round(v))*42+int(round(u))
def make():
 z=dict(np.load(prior/'evidence/coupled.attn.npz'))
 seen={}
 for k in range(len(z['rows'])):
  t=int(z['stamp'][k]);r=int(z['rows'][k]);key=row(t,r)
  if t>44:
   new=key
   # Preserve continuous donor offsets relative to a quantized target cell.
   weights=z['weight'][k];peer=z['peer'][k]
   offx=weights@(peer%42)-r%42;offy=weights@(peer//42%24)-r//42%24
   s=path(t)[2];x=new%42+s*offx;y=new//42%24+s*offy
   a,b=np.floor([x,y]).astype(int);x-=a;y-=b
   assert 0<=a<41 and 0<=b<23
   z['rows'][k]=new;z['peer'][k]=z['source'][k]*1008+42*b+a+np.array([0,1,42,43])
   z['weight'][k]=[(1-x)*(1-y),x*(1-y),(1-x)*y,x*y]
   z['other'][k]=row(t,z['other'][k])
  if key not in seen or z['gain'][k]>z['gain'][seen[key]]:seen[key]=k
 pick=sorted(seen.values());z={k:a[pick] for k,a in z.items()}
 assert np.allclose(z['weight'].sum(1),1) and len(set(z['rows']))==len(pick)
 np.savez_compressed(ev/'glide.attn.npz',**z)
 print('control cells',len(pick),'door',int((z['part']==3).sum()))
 with np.load(base) as f:
  maps={k:f[k].copy() for k in ('identity','contact','damage')}
 for k,a in maps.items():
  for i in range(45,107):
   s=path(min(i,95))[2];M=np.float32([[s,0,VX*(1-s)/3],[0,s,(72+VY)*(1-s)/3]])
   a[i]=cv.warpAffine(a[i],M,(448,256))
 np.savez_compressed(ev/'glide.npz',**maps)
 return z
z=make()
def field(i,dy,dx):
    row=z['rows'][i]
    t,y,x=row//1008,row//42%24,row%42
    j,k=2*y+dy,2*x+dx
    door=z['part'][i]==3
    u,v=z['uv'][i]
    w=z['weight'][i]
    r=z['peer'][i]
    if door:
        # Bilinear anchor backprojection. Fractional offset is shared by
        # four corners of the same body patch. Never recurse on a new crease.
        sy=j+2*(w@(r//42%24)-y)
        sx=k+2*(w@(r%42)-x)
        strength=.85*z['gain'][i]
    else:
        # The road edge cannot travel down. Inverse-sample the moving
        # shoulder above it. Use an explicit depth proxy at this view.
        factor=np.clip(1.04-v-(dy-.5)*.28,0,1)
        sy=j-min(1.,z['mm'][i]*.092/16)*factor
        sx=k
        strength=(.55+.35*z['force'][i])*z['gain'][i]
    a,b=np.floor([sy,sx]).astype(int)
    assert 0<=a<47 and 0<=b<83
    src=z['source'][i]*4032+a*84+b
    Y,X=sy-a,sx-b
    return dict(dst=t*4032+j*84+k,donor=src+np.array([0,1,84,85]),weight=[(1-Y)*(1-X),(1-Y)*X,Y*(1-X),Y*X],
                part=z['part'][i],vertex=z['vertex'][i],gain=strength,stamp=z['stamp'][i])
cells=[field(i,dy,dx) for i,p in enumerate(z['part']) for dy in range(2) for dx in range(2)]
arrays={k:np.asarray([c[k] for c in cells],dtype='f4' if k in ('weight','gain') else 'i8') for k in cells[0]}
assert len(set(arrays['dst']))==len(cells) and np.allclose(arrays['weight'].sum(1),1)
np.savez_compressed(ev/'glide.material.npz',**arrays)
print('material',len(cells))
