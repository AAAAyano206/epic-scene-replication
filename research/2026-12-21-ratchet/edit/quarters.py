"""Side-panel detail sheet. Registration is for review only, never for the moving image."""
from review import media,ev,read
import numpy as np
from PIL import Image,ImageDraw,ImageFont
import cv2 as cv,sys
keys=sys.argv[1:];times=[27,34,40,46,54,67,82,95]
w,h=324,222
board=Image.new('RGB',(122+(w+3)*len(times),42+(h+4)*len(keys)),(17,23,30))
draw=ImageDraw.Draw(board)
font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf',18)
for j,i in enumerate(times):draw.text((124+j*(w+3),10),f'F{i}     {i/24:.3f} s',font=font,fill='white')
for row,key in enumerate(keys):
 y=42+row*(h+4)
 draw.text((9,y+93),key.upper(),font=font,fill='#b7dded')
 for f,im in enumerate(read(media(key))):
  if f not in times:continue
  # Follow a broad patch around the red rear lamps. Avoid the orange drums.
  roi=im[205:595,325:910]
  b,g,r=cv.split(roi.astype('f'))
  mask=(r>55)&(r>1.34*g)&(r>1.3*b)&(g<b*1.36+5)
  cy,cx=np.nonzero(mask)
  a=int(np.median(cx))+325 if len(cx)>25 else 585
  c=int(np.median(cy))+205 if len(cx)>25 else 420
  x=max(0,min(1344-498,a-177));top=max(0,min(624-342,c-214))
  crop=cv.resize(im[top:top+342,x:x+498],(w,h),interpolation=cv.INTER_AREA)
  board.paste(Image.fromarray(crop[:,:,::-1]),(122+times.index(f)*(w+3),y))
board.save(ev/'quarter-panel.jpg',quality=95,subsampling=0)
