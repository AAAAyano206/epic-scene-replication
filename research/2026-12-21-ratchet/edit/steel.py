"""Shade only the parts of the two projected strands that survived the D occlusion pass."""
from pathlib import Path
import cv2 as cv
import numpy as np
root=Path(__file__).resolve().parents[1]
idx=np.load(root.parent/'2026-12-21-fourway/evidence/ids.npz')['ids']
def glint(im,T,i):
 mask=np.zeros(im.shape[:2],np.uint8)
 visible=idx[i]==5
 rgb=np.zeros_like(im)
 counts=[]
 for k in range(2):
  screen=T['rope_px'][i,k]
  good=T['rope_visibility'][i,k]==1
  load=float(np.clip(T['solver_tension_n'][i,k]/40000,0.,1.))
  a=np.zeros_like(mask)
  b=np.zeros_like(mask)
  for j in np.flatnonzero(good[1:]&good[:-1]):
   x,y=screen[j:j+2]
   vec=y-x
   normal=np.array([vec[1],-vec[0]])/max(.0001,np.linalg.norm(vec))
   if normal[1]>0:normal*=-1
   # Subpixel offset of a narrow overcast sky reflection above the cable centre.
   for layer,off,level,r in [(a,0,192,3),(b,.75,150+load*39,1)]:
    xy=np.rint((np.array([x,y])+off*normal)*16).astype('int32')
    cv.line(layer,tuple(xy[0]),tuple(xy[1]),int(level),r,cv.LINE_AA,4)
  a[~visible]=0;b[~visible]=0
  counts.append(int(np.count_nonzero(a)))
  region=a>0
  if region.any():
   lit=b[region,None].astype('f')/255
   rgb[region]=np.clip((1.-lit)*np.array([32,28,22])+lit*np.array([220,208,195]),0,255).astype('uint8')
   np.maximum(mask,a,out=mask)
 where=mask>0
 blend=(mask[where,None].astype('f')/255)*.83
 im[where]=((1-blend)*im[where]+blend*rgb[where]).astype('uint8')
 return counts
