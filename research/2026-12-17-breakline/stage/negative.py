"""Recompose the 64 s negative and its simultaneous B camera. No time warping."""
from pathlib import Path
import cv2 as cv
import numpy as np
import os,json,sys
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from camera.insert import CUTS
D=Path(sys.argv[1]);W,H=1536,672
cv.setNumThreads(1)
def link(p,q):
    if q.exists():q.unlink()
    os.link(p,q)
def disk(n):return f'{n:04d}.jpg'
def take(name):
    c=cv.VideoCapture(str(ROOT/'takes'/(name+'.mp4')))
    assert c.isOpened()
    while True:
        ok,img=c.read()
        if not ok:break
        yield img
    c.release()
def build():
    for d in ['joined','feature']:(D/d).mkdir(exist_ok=True)
    log=[]
    for n in range(1536):
        src=next((p/disk(n) for p in (sorted(D.glob('final[56]'))+sorted(D.glob('reel[0-9]*'))) if (p/disk(n)).is_file()),None)
        if not src:raise FileNotFoundError(f'Negative lacks frame {n}')
        link(src,D/'joined'/disk(n));link(src,D/'feature'/disk(n))
    # Keep a full beat on A between B shots. Discard both shutter boundary samples.
    keep={'pursuit':(65,93),'tail':(109,130),'spin':(143,164),
          'rush':(245,270),'axle':(282,301),'pinch':(371,404),
          'outboard':(598,612),'trap':(710,736),'snatch':(902,919),
          'sky':(931,994),'roadblock':(1007,1029),'pull':(1121,1141),
          'counter':(1352,1383)}
    for name,a,b in CUTS:
        if name not in keep:continue
        start,end=keep[name]
        assert a<start<end<b
        for i in range(start,end):
            src=D/'second'/disk(i)
            assert src.stat().st_size>4096
            link(src,D/'feature'/disk(i))
        log.append({'first':start,'end':end,'view':name})
    # Two disjoint samples, in order. The pursuing officer checks the lane,
    # then braces on the approach to the market intersection. No vehicle is reset.
    for src,stop,dest in [(9,42,315),(58,99,651)]:
        for i,im in enumerate(take('intercept')):
            if i<src:continue
            if i>=stop:break
            hh,ww=im.shape[:2];height=(ww*7)//16
            y=round(.46*(hh-height));plate=cv.resize(im[y:y+height],(W,H),interpolation=cv.INTER_LANCZOS4)
            target=D/'feature'/disk(dest+i-src);target.unlink()
            assert cv.imwrite(str(target),plate,[int(cv.IMWRITE_JPEG_QUALITY),98])
        log.append({'first':dest,'end':dest+stop-src,'view':'intercept','source_first':src})
    last=0
    for row in sorted(log,key=lambda x:x['first']):
        assert row['first']-last>=12,row
        last=row['end']
    # All the actions are in the same A-camera negative. No cut near either rollover.
    for n in list(range(180,228))+list(range(439,575))+list(range(738,830))+list(range(1031,1115))+list(range(1148,1332))+list(range(1392,1536)):
        assert (D/'feature'/disk(n)).samefile(D/'joined'/disk(n)),n
    (ROOT/'evidence'/'cut-list.json').write_text(json.dumps(sorted(log,key=lambda x:x['first']),indent=2)+'\n')
if __name__=='__main__':build()
