"""Show the opening join and a sequence of registered police details, without image warping."""
import cv2 as cv,numpy as np
from measure import movies,d,s
cv.setNumThreads(1)
ids=np.load(s/'ids.npz')['ids']
P=movies()
def stills(series,ticks,center,out):
    rows=[]
    for label in series:
        cap=cv.VideoCapture(str(P[label]));freq=cap.get(cv.CAP_PROP_FPS)
        frames=[]
        for n in ticks:
            index=int(np.rint(n*freq/24))
            while cap.get(cv.CAP_PROP_POS_FRAMES)<index:assert cap.grab()
            ok,img=cap.read();assert ok
            if center:
                y,x=np.where(ids[(n*5+2)//4]==4)
                cx,cy=(x.max()+x.min())//2,(y.max()+y.min())//2
                cy=int(np.clip(cy,136,488))
                img=img[cy-136:cy+136,cx-216:cx+216]
            else:img=cv.resize(img,(510,237),interpolation=cv.INTER_AREA)
            img=cv.copyMakeBorder(img,26,1,1,1,cv.BORDER_CONSTANT,value=(27,21,17))
            cv.putText(img,'%s   %03d   %.3fs'%(label,index,index/freq),(10,18),cv.FONT_HERSHEY_SIMPLEX,.54,(215,236,241),1,cv.LINE_AA)
            frames.append(img)
        cap.release()
        rows.append(np.hstack(frames))
    cv.imwrite(str(d/'evidence'/(out+'.jpg')),np.vstack(rows),[cv.IMWRITE_JPEG_QUALITY,95])
stills(['direct','lock','finish','trim'],[0,1,5],False,'opening')
stills(['plate','direct','lock','trim'],[25,34,37,40],True,'roof')
stills(['plate','direct','lock','trim'],[43,49,71,95],True,'wheels')
