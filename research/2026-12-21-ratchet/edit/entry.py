"""Look at the approach, including frames between supplied start and first contact."""
import json
from review import ev,media,read
from PIL import Image,ImageFont,ImageDraw
import numpy as np,cv2
labels=['c3','d','pulse','shell','bind','reprise','street','match','final','ratchet']
times=[0,1,2,4,6,9,14,17]
w,h=312,145
im=Image.new('RGB',(125+(w+3)*len(times),44+(h+4)*len(labels)),'#111820')
d=ImageDraw.Draw(im)
font=ImageFont.truetype('/System/Library/Fonts/Supplemental/Arial Bold.ttf',18)
for j,i in enumerate(times):d.text((140+j*(w+3),10),f'F{i:02}    {i/24:.3f} s',font=font,fill='white')
diag={}
for row,key in enumerate(labels):
 y=44+row*(h+4);d.text((12,y+65),key.upper(),font=font,fill='#a4d3f2')
 lum=[]
 for i,f in enumerate(read(media(key))):
  if i>17:break
  # upper left street, where the street front changes to bright sky in reprise
  lum.append(round(float(cv2.cvtColor(f[:80,:260],cv2.COLOR_BGR2GRAY).mean()),2))
  if i in times:
   tile=cv2.resize(f,(w,h),interpolation=cv2.INTER_AREA)
   im.paste(Image.fromarray(tile[:,:,::-1]),(125+times.index(i)*(w+3),y))
 diag[key]={'luma':lum,'largest_change':round(float(abs(np.diff(lum)).max()),2)}
im.save(ev/'entry.jpg',quality=93,subsampling=0)
(ev/'entry.json').write_text(json.dumps(diag,indent=2)+'\n')
