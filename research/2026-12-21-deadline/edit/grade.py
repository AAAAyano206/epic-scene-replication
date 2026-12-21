"""Local continuity grades, at 1344 × 768 before delivery crop."""
import cv2 as cv,numpy as np
def fix(key,p,i):
 if key=='stop':
  # The stationary side view has twice the band width of the two tracking views.
  # Extend the van's own upper paint and its panel seams down over the top of that stripe.
  x0=460
  y,x=np.mgrid[275:412,x0:1344].astype('f')
  edge=401-.026*(x-x0)+i*.07
  target=p[275:412,x0:]
  b,g,r=cv.split(target.astype('f'))
  mask=np.minimum(np.clip((r-g-16)/55,0,1),np.clip((r-b-48)/74,0,1))
  mask=cv.dilate(mask,np.ones((11,5),np.uint8))
  mask*=np.clip((x-499-i*.34+(y-310)*.19)/3,0,1)
  mask=cv.GaussianBlur(mask,(5,5),1)
  mask*=np.clip((edge-y)/3,0,1)
  donor=cv.remap(p,np.maximum(x,np.float32(517+i*.34)),249+(y-275)*.22,cv.INTER_LINEAR)
  shade=(1-(y-275)*.00021)[:,:,None]
  target[:]=np.clip(mask[:,:,None]*donor*shade+(1-mask[:,:,None])*target,0,255).astype('uint8')
 if key in ('out','pass'):
  roi=p[300:544]
  b,g,r=cv.split(roi.astype('f'))
  a=cv.GaussianBlur(np.clip((r-g-51)/65,0,1)*np.clip((r-b-82)/74,0,1),(7,7),1.5)
  roi[:,:,1]=np.clip(g+(.285*r-g)*a*.81,0,255).astype('uint8')
 if key=='hit' and i>19:
  # Reduce the green cast in the motion-blurred background while retaining the cruiser.
  v=p[:564,706:]
  b,g,r=cv.split(v.astype('f'))
  k=np.minimum(1,(i-19)/8)*np.clip((np.minimum(r,g)-b-3)/15,0,1)
  k=cv.GaussianBlur(k,(23,23),6)
  color=cv.merge((g*.87+42,g*.81+36,g*.75+34))
  v[:]=np.clip(v*(1-k[:,:,None])+color*k[:,:,None],0,255).astype('uint8')
 return p
