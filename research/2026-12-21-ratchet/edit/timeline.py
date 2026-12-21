"""Inspect synchronized landmarks and plate the control and tests in time order."""
from review import read,media,ev
from PIL import Image,ImageDraw,ImageFont
import numpy as np,cv2,sys
keys=sys.argv[1:]
check=[0,14,17,25,35,41,52,75,95]
w,h=360,167
im=Image.new('RGB',(146+len(check)*(w+4),58+(h+5)*len(keys)),'#11161d')
dr=ImageDraw.Draw(im)
ft=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf',23)
for j,i in enumerate(check):
 dr.text((146+j*(w+4),15),f'F{i:02}    {i/24:.3f} s',fill='#e7ebf0',font=ft)
for row,key in enumerate(keys):
 y=54+row*(h+5)
 dr.text((16,y+64),{'p':'REF','g':'GREY'}.get(key,key.upper()),fill='#9ed9ff',font=ft)
 for i,f in enumerate(read(media(key))):
  if i in check:
   tile=cv2.resize(f,(w,h),interpolation=cv2.INTER_AREA)[:,:,::-1]
   im.paste(Image.fromarray(tile),(146+check.index(i)*(w+4),y))
im.save(ev/'timeline.jpg',quality=94,subsampling=0)
