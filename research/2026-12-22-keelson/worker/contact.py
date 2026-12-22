"""Contact review. All rows show the same physical window, with no optical registration."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
import cv2 as cv
import numpy as np,os
from review import stream,root,ev,b
cv.setNumThreads(1)
def review():
    ids=np.load(b/'fitted/ids-24.npz')['ids']
    rows=['light','memory','retake','coherent']
    labels=['Light','Memory','Retake','Coherent']
    times=[16,27,38,40,44,49,60,79,94]
    panel=Image.new('RGB',(4*390,60+len(times)*236),'#101417')
    draw=ImageDraw.Draw(panel)
    font=ImageFont.truetype(os.environ.get('FONT','/System/Library/Fonts/STHeiti Medium.ttc'),22)
    for col,k in enumerate(rows):
        draw.text((col*390+16,15),labels[col],font=font,fill='#f1ebdb')
        for i,img in enumerate(stream(k)):
            if i not in times:continue
            y,x=np.where(ids[i]==4)
            # Include the earlier C3 position; neither magnify nor recenter individual takes.
            cx=int(np.clip((x.min()+x.max())/2-72,320,1344-320))
            cy=int(np.clip((y.min()+y.max())/2+16,190,624-190))
            crop=img[cy-190:cy+190,cx-320:cx+320]
            a=col*390+2;b0=60+times.index(i)*236
            panel.paste(Image.fromarray(cv.resize(crop,(386,229),interpolation=cv.INTER_AREA)[:,:,::-1]),(a,b0))
            if col==0:
                draw.rectangle((a,b0,a+65,b0+31),fill='#101417')
                draw.text((a+4,b0+2),'f%02d'%i,font=font,fill='#ffc780')
    panel.save(ev/'contact.jpg',quality=94)
if __name__=='__main__':review()
