"""Wheel identity overlays. Only draw contours where the source mesh is visible."""
from guide import d,load
import cv2 as cv,numpy as np
from review import font,Image,ImageDraw
q=load('identity')
video=cv.VideoCapture(str(d/'outputs/final.mp4'))
colors=['#ffb354','#40cfed','#8aea97','#f19aba']
header=Image.new('RGB',(1440,72),'#101820')
g=ImageDraw.Draw(header)
g.text((25,20),'轮位复核    /    三维投影与合成画面',font=font,fill='#eef4fa')
for k,label in enumerate(('左后轮','右后轮','左前轮','右前轮')):
    x=605+k*190
    g.rectangle((x,27,x+18,45),fill=colors[k]);g.text((x+31,20),label,font=font,fill='#eef4fa')
rows=[np.array(header)[:,:,::-1].copy()]
for n in range(96):
    ok,b=video.read();assert ok
    if n not in (16,33,40,45,53,68,80,95):continue
    y,x=np.where(q[n]>0)
    cx,cy=int((x.max()+x.min())//2),int((y.max()+y.min())//2)
    cx=np.clip(cx,360,984);cy=np.clip(cy,152,472)
    tile=b[cy-152:cy+152,cx-360:cx+360].copy()
    ids=q[n,cy-152:cy+152,cx-360:cx+360]
    for k,color in enumerate(colors,1):
        contour=cv.findContours((ids==k).astype('uint8'),cv.RETR_EXTERNAL,cv.CHAIN_APPROX_NONE)[0]
        cv.drawContours(tile,[c for c in contour if cv.contourArea(c)>12],-1,tuple(bytes.fromhex(color[1:])[::-1]),1,cv.LINE_AA)
    cv.rectangle(tile,(0,0),(172,33),(32,24,16),-1)
    cv.putText(tile,'F%02d    %.3f s'%(n,n/24),(14,22),cv.FONT_HERSHEY_SIMPLEX,.57,(243,240,237),1,cv.LINE_AA)
    if n in (16,40,53,80):left=tile
    else:rows.append(np.hstack([left,tile]))
cv.imwrite(str(d/'evidence/hubs.jpg'),np.vstack(rows),[1,95])
