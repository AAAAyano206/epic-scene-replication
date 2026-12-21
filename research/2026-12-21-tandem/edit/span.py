"""Reproject the fixed bridge structure from the start of the H3 take.
The trucks, reflections, vault, cables and moving carriageway are decoded at time i.
The railings are longitudinal, the cross beam is transverse, the river a ground plane.
"""
import cv2 as cv,numpy as np
def build(frame):
 # Only the clean strip of deck before the trucks can be seen between deck and towers.
 background=frame.copy()
 y,x=np.mgrid[:768,:1344].astype('f')
 # Erase the original convoy from the static layer. The centre is occluded by the live layer.
 for yy in range(248,768):
  l=max(0,round(676-.75*(yy-134)))
  r=min(1344,round(676+.75*(yy-134)))
  background[yy,l:r]=cv.resize(frame[238:243,625:718],(r-l,1))[0]
 def composite(p,i):
  z=i/72
  keys=np.array([[0,673,255],[10,671,253],[15,670,254],[25,669,261],[35,665,275],[45,660,289],[55,660,297],[65,660,301],[74,660,309],[83,659,321]],'f').T
  center,roof=[np.interp(i,keys[0],k)for k in keys[1:]]
  # Distance from the camera to the transverse beam. The bank is much farther away.
  # Work with separate transverse and distant planes. The skyline stays behind the
  # tower cutout. Reproject the beam, tower and piers together, with no flow interpolation.
  def plane(scale,img):
   return cv.remap(img,674+(x-674)*scale,134+(y-134)*scale,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
  near=1-.154*z
  distant=1-.091*z
  env=plane(near,background)
  end=134+104/near
  # Pin the skyline to the far edge of the girder, above the parapet.
  sky=cv.remap(background,674+(x-674)*distant,238+(y-end)*distant,cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)
  boundary=(((x-674)*near<-82)|((x-674)*near>86))&(y<end)
  env[boundary]=sky[boundary]
  # Camera drift compensation applies only to the live stream. No repeated frames.
  target=255+z*20
  u=x+np.float32(center-674);v=y+np.float32(roof-target)
  moving=cv.remap(p,u,v,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
  halfwidth=98-7*z+.62*np.maximum(y-target,0)
  matte=np.minimum(np.clip((halfwidth-np.abs(x-674))/14,0,1),np.clip((y-target+14)/11,0,1))[:,:,None]
  return np.clip(env*(1-matte)+moving*matte,0,255).astype('uint8')
 return composite
