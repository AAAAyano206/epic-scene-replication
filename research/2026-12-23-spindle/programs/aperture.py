"""Paired optical motion at the sill and lower corners. This is not a calibrated crush depth."""
import cv2 as cv, numpy as np,json,sys
from projection import D
from contact import anchor,track
cv.setNumThreads(1)
def patch(a,b,rect):
    x,y,w,h=map(int,rect)
    m=np.zeros_like(a)
    cv.rectangle(m,(x,y),(x+w,y+h),255,-1)
    p=cv.goodFeaturesToTrack(a,180,.006,4,mask=m,blockSize=5)
    if p is None:return None
    kw=dict(winSize=(19,19),maxLevel=3)
    q,s,e=cv.calcOpticalFlowPyrLK(a,b,p,None,**kw);back,r,_=cv.calcOpticalFlowPyrLK(b,a,q,None,**kw)
    keep=(s[:,0]>0)&(r[:,0]>0)&(np.linalg.norm(back[:,0]-p[:,0],axis=1)<.9)&(e[:,0]<19)
    if keep.sum()<6:return None
    v=(q-p)[keep,0];med=np.median(v,0)
    return {'n':int(keep.sum()),'dx':round(float(med[0]),3),'dy':round(float(med[1]),3),'spread':round(float(np.median(abs(v[:,1]-med[1]))),3)}
def pair(first,second):
    ca,cb=[cv.VideoCapture(str(D/'outputs'/(key+'.mp4'))) for key in (first,second)]
    rows=[]
    for i in range(96):
        a,b=[cv.cvtColor(c.read()[1],cv.COLOR_BGR2GRAY) for c in (ca,cb)]
        if i<39 or i>75:continue
        x,y=anchor(i);s=track(i)[0]
        def read(dx,dy,w,h):return patch(a,b,(x+s*dx,y+s*dy,w*s,h*s))
        deck=read(-245,-215,345,123)
        sill=read(121,-184,153,88)
        near=read(96,-83,116,64)
        body=read(-238,-135,292,68)
        measure=None if not (near and sill) else round(sill['dy']-near['dy'],3)
        rows.append(dict(frame=i,rear_deck=deck,door_sill=sill,near_window=near,tail_light=body,relative_y=measure))
    (D/'evidence'/(first+'-'+second+'-roof.json')).write_text(json.dumps(rows,indent=1)+'\n')
    for start,end in [(39,42),(43,48),(49,56),(57,75)]:
        r=[z for z in rows if start<=z['frame']<=end]
        def stats(seq):return (len(seq),round(float(np.median(seq)),2)) if seq else (0,None)
        print(first,second,start,end,*[stats([z[k]['dy'] for z in r if z[k]]) for k in ['rear_deck','door_sill','near_window']],stats([z['relative_y'] for z in r if z['relative_y'] is not None]))
if __name__=='__main__':pair(*sys.argv[1:3])
