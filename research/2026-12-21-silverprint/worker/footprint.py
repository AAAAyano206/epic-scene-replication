"""Object support for the third pass. Extend the front-right wheel cue over the finite curb."""
import cv2 as cv
import sys
import numpy as np
from pathlib import Path
cv.setNumThreads(1)
R=Path(__file__).resolve().parents[1]
p=Path(sys.argv[1])
source=np.load(p/'object.npz')['condition']
ids=np.load(R.parent/'2026-12-21-fourway/evidence/ids.npz')['ids']
t=np.load(R.parent/'2026-12-21-ratchet/track/control.npz')
wheel=[i for i,k in enumerate(t['police_keypoint_names']) if str(k).startswith('wheel_r')]
assert len(wheel)==2,wheel
for i in range(96):
 dst=source[i,24:-24,:]
 label=ids[i,1::3,1::3]
 front=np.zeros_like(dst)
 for k,v in [(1,120),(2,155),(3,191),(4,230)]:
  front[label==k]=v
 if 5<=i<=28:
  # Expose part of the road both before the front tyre and behind the rear tyre.
  for j in wheel:
   point=t['police_keypoints_px'][i,j]/3
   if np.all(np.isfinite(point)):
    cv.ellipse(front,tuple(np.rint(point+[0,10]).astype(int)),(39,16),-35,0,360,241,-1)
 support=cv.dilate(front,cv.getStructuringElement(cv.MORPH_ELLIPSE,(11,11)))
 np.maximum(dst,cv.GaussianBlur(support,(19,19),4),out=dst)
source[96:]=source[95]
np.savez_compressed(p/'footprint.npz',condition=source)
