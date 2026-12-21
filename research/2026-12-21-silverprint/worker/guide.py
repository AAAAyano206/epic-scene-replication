"""Construct only the *conditioning* streams. None are pasted into a delivery."""
from pathlib import Path
import sys, subprocess as sp, numpy as np, cv2 as cv
cv.setNumThreads(1)
root=Path(__file__).resolve().parents[1]
old=root.parent/'2026-12-21-fourway'
cache=Path(sys.argv[1]);cache.mkdir(parents=True,exist_ok=True)
ctrl=np.load(root.parent/'2026-12-21-ratchet/track/control.npz')
labels=np.load(old/'evidence/ids.npz')['ids']
steps=ctrl['event_display_frame']
tokens=ctrl['police_keypoints_px']
cues, weights=[],[]
def circle(dst,xy,r,v):
 if np.isfinite(xy).all():cv.circle(dst,tuple(np.round(xy/3).astype(int)),r,v,-1)
def paint(i):
 # Label dilation tolerates wheel lift and camera-registration mismatch.
 ground=np.zeros((208,448),np.uint8)
 ids=labels[i,1::3,1::3]
 fields=[]
 for k,amount in enumerate([71,85,116,158],1):
  surface=(ids==k).astype(np.uint8)
  if not np.any(surface): continue
  outline=cv.morphologyEx(surface,cv.MORPH_GRADIENT,np.ones((9,9),np.uint8))
  ground=np.maximum(ground,np.maximum(surface*round(.54*amount),outline*amount))
 for j in range(2):
  projected=ctrl['rope_px'][i,j]/3
  visible=np.isin(ctrl['rope_visibility'][i,j],[1,3])
  tension=ctrl['solver_tension_n'][i,j]
  for q in range(36):
   if visible[q] and visible[q+1]:
    cv.line(ground,tuple(np.rint(projected[q]).astype(int)),tuple(np.rint(projected[q+1]).astype(int)),int(112+88*min(1.,tension/60000)),5)
 for k,(frame,pts) in enumerate(zip(steps,([1,2,4],[3,5],[0,2,4],[0],[0,2,3,4,5]))):
  if abs(i-int(frame))<=3:
   for t in pts:circle(ground,tokens[i,t],22,255)
 # Exterior of the impacted region after separation is kept under positional guidance.
 if i>=17:circle(ground,tokens[i,1],15,192)
 return cv.copyMakeBorder(cv.GaussianBlur(ground,(11,11),3),24,24,0,0,cv.BORDER_CONSTANT)
for i in range(96):weights.append(paint(i))
weights.extend([weights[-1]]*11)
np.savez_compressed(cache/'object.npz',condition=np.array(weights))
