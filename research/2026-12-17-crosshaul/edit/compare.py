"""Compare the source frame and composite at the same instant, before the final grade."""
from cut import cv,root,read_cut,repair,threaded,ascent,underpass,hit,side_pass,diverge,np
CUES={'mass':22,'bend':17,'sweep':27,'pivot':22,'divide':45,'ram':26,'escape':26,'pinch':41}
def frame_at(n,ix):
    c=cv.VideoCapture(str(root/'takes'/(n+'.mp4')))
    for j in range(ix+1):
        ok,f=c.read()
        assert ok
    c.release()
    return f
def show(f,n,i,label,y):
    tile=cv.resize(f[y:y+624],(564,262),interpolation=cv.INTER_AREA)
    tile=cv.copyMakeBorder(tile,0,22,0,0,cv.BORDER_CONSTANT,value=(21,22,24))
    cv.putText(tile,f"{n}  /  {i}    {label}",(6,278),0,.46,(224,221,211),1,cv.LINE_AA)
    return tile
rows=[]
for shot in read_cut():
    n=shot['clip']
    if n not in CUES:continue
    i=max(int(shot['in']),min(int(shot['out'])-1,CUES[n]))
    y=int(shot['top'])
    f=frame_at(n,i)
    if n=='pivot':after=diverge(f,i)
    elif n=='bend':after=side_pass(f,i)
    elif n=='divide':after=threaded(f,i)
    elif n=='ram':after=hit(f,i)
    elif n=='escape':after=ascent(f,i)
    elif n=='pinch':after=cv.flip(f,1)
    else:after=repair(n,i,f)
    assert not np.array_equal(after,f),n
    rows.append(np.hstack([show(f,n,i,'H3',y),show(after,n,i,'COMPOSITE',y)]))
cv.imwrite(str(root/'evidence'/'rig-final.jpg'),np.vstack(rows),[cv.IMWRITE_JPEG_QUALITY,95])
