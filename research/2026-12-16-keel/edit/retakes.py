"""Compare earlier dailies to the final negative. Requires the pass4 directory, not part of the release."""
from pathlib import Path
import cv2 as cv,numpy as np,sys
cv.setNumThreads(1)
r=Path(__file__).resolve().parents[1]
def get(root,name,i):
    cap=cv.VideoCapture(str(root/'screen'/(name+'.mp4')))
    cap.set(cv.CAP_PROP_POS_FRAMES,i)
    ok,a=cap.read()
    assert ok and int(cap.get(cv.CAP_PROP_POS_FRAMES))==i+1
    cap.release()
    return a
def contact(old):
    pictures=[]
    for take,n,x,y,w,h in [('window',68,100,0,920,460),('native',1320,660,210,1152,576),('native',1440,620,160,1152,576)]:
        rows=[]
        for path,desc in [(old,'04'),(r,'06')]:
            a=get(path,take,n)[y:y+h,x:x+w]
            assert a.shape[:2]==(h,w)
            a=cv.resize(a,(832,416),interpolation=cv.INTER_AREA)
            text='PASS '+desc+'    '+take.upper()+'    '+str(n).zfill(4)
            pad=np.full((34,832,3),20,dtype='uint8')
            cv.putText(pad,text,(15,23),cv.FONT_HERSHEY_SIMPLEX,.51,(230,230,230),1,cv.LINE_AA)
            rows.append(np.vstack([pad,a]))
        pictures.append(np.hstack(rows))
    cv.imwrite(str(r/'evidence/retakes.jpg'),np.vstack(pictures),[cv.IMWRITE_JPEG_QUALITY,96])
if __name__=='__main__':contact(Path(sys.argv[1]))
