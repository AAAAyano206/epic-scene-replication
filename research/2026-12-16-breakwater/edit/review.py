"""Check the delivered video, not just the simulation. All timestamps are input presentation order."""
from pathlib import Path
import cv2 as cv, hashlib,json,numpy as np,sys
cv.setNumThreads(1)
base=Path(__file__).resolve().parents[1]
ev=base/'evidence';screen=base/'screen';out=base/'outputs'
def scan(p):
    video=cv.VideoCapture(str(p))
    video.set(cv.CAP_PROP_BUFFERSIZE,1)
    results=[];previous=None;hasher=hashlib.sha256()
    while True:
        ok,bgr=video.read()
        if not ok:break
        im=cv.cvtColor(cv.resize(bgr,(480,225),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY)
        h=hashlib.sha256(im).hexdigest()
        results.append((h,float(cv.absdiff(im,previous).mean())if previous is not None else 0.))
        previous=im
    video.release()
    t=np.asarray([r[1] for r in results])
    return dict(count=len(t),different=len(set(r[0]for r in results)),consecutive_equal=sum(u[0]==v[0]for u,v in zip(results,results[1:])),
                average_abs_luma_delta=float(np.mean(t[1:])),peak_delta=float(t.max()),peak_at=int(t.argmax()))
def sheet(p,indices,w,columns,dest):
    rows=(len(indices)+columns-1)//columns;h=round(w*15/32)
    grid=np.zeros((rows*h,columns*w,3),'uint8')
    cap=cv.VideoCapture(str(p))
    n=-1
    for j,i in enumerate(indices):
        while n<i:assert cap.grab();n+=1
        ok,x=cap.retrieve();assert ok
        a,b=divmod(j,columns);z=cv.resize(x,(w,h),interpolation=cv.INTER_AREA)
        cv.putText(z,f'{i:04d}',(11,21),0,.5,(1,1,1),3,cv.LINE_AA)
        cv.putText(z,f'{i:04d}',(11,21),0,.5,(228,243,244),1,cv.LINE_AA)
        grid[h*a:h*(a+1),w*b:w*(b+1)]=z
    cap.release()
    cv.imwrite(str(dest),grid,[cv.IMWRITE_JPEG_QUALITY,93])
if __name__=='__main__':
    indices=[0,120,142,179,305,670,890,966,1030,1103,1128,1150,1198,1223,1250,1293,1362,1439,1467,1512,1622,1781,1990,2149]
    for take in ['native','detail']:
        sheet(screen/(take+'.mp4'),indices,448,3,ev/(take+'.jpg'))
    if (out/'breakwater.mp4').exists():
        sheet(out/'breakwater.mp4',[0,500,1050,1640,2136,2464,2928,3460,4013,4500,4601,4602,4627,4760,4806,4830,4861,4904,5031,5032,5466,6064,6590,7145],416,3,ev/'print.jpg')
    sources=[screen/'native.mp4',screen/'exposure.mp4',screen/'detail.mp4']
    if (out/'slow.mp4').exists():sources.append(out/'slow.mp4')
    report={str(p.relative_to(base)):scan(p)for p in sources}
    log=(screen/'engine.txt').read_text()
    assert log.count('ngx=0x1')==2150 and log.count('reset=1')==1
    report['engine']=dict(successes=2150,history_resets=1)
    (ev/'motion.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)
