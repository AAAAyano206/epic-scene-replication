"""Reproject the camera's nominal left-door plane for inspection only. No delivery pixels move."""
from review import ev,media,read,root
import numpy as np,cv2
from PIL import Image,ImageDraw,ImageFont
import sys
T=np.load(root.parent/'2026-12-21-ratchet/track/control.npz')
feedback=np.load(root/'suspension/correction.npz')
keys=sys.argv[1:]
times=[33,38,42,46,55,67,78,92]
w,h=338,130
plane=np.array([[-.908,-1.86,.45],[-.908,1.13,.45],[-.908,1.13,-.50],[-.908,-1.86,-.50]])
dest=np.float32([[0,0],[w,0],[w,h],[0,h]])
canvas=Image.new('RGB',(153+(w+4)*len(keys),62+(h+4)*len(times)),(12,20,26))
ft=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf',21)
draw=ImageDraw.Draw(canvas)
for j,k in enumerate(keys):
 x=153+(w+4)*j
 draw.text((x,20),k.upper(),font=ft,fill='#cfe0f0')
 for f,img in enumerate(read(media(k))):
  if f not in times:continue
  P=plane.copy()
  shift=np.zeros(3)
  if k in ('coupled','impact','dense','surface','steel','light','plate','frame'):
   angles=feedback['roll_rad'][5*f,(P[:,1]>0).astype(int)^1]
   cs,sn=np.cos(angles),np.sin(angles)
   P[:,0],P[:,2]=cs*P[:,0]+sn*P[:,2],-sn*P[:,0]+cs*P[:,2]
   shift[0]=feedback['body_x_m'][5*f]
  world=P@T['object_rotation'][f,3].T+T['object_world'][f,3]+shift
  clip=np.column_stack([world,np.ones(4)])@T['camera_matrix'][f].T
  source=np.float32(clip[:,:2]/clip[:,3:4]*[672,-312]+[672,312])
  warp=cv2.getPerspectiveTransform(source,dest)
  tile=cv2.warpPerspective(img,warp,(w,h),flags=cv2.INTER_CUBIC)
  y=62+times.index(f)*(h+4)
  canvas.paste(Image.fromarray(tile[:,:,::-1]),(x,y))
  draw.text((15,y+36),f'F{f:02}',font=ft,fill='#fff3d8')
  draw.text((15,y+68),f'{f/24:.3f} s',font=ft,fill='#9ec3d4')
canvas.save(ev/'left-door.jpg',quality=95,subsampling=0)
