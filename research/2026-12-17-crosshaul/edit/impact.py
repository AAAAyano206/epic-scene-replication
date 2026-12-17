"""Offscreen tow ends, followed by a brief damped kick at contact."""
import cv2 as cv
import numpy as np

# Screen-space x of the far corner at row 516, checked every five frames.
CORNER=[332,326,274,281,271,261,249,230,216,206,214,206,189,165,143,132,126,115,107,105,98]
def hit(f,i):
    x=int(np.interp(i,np.arange(len(CORNER))*5,CORNER))
    line=f[498:541]
    g=cv.cvtColor(line,cv.COLOR_BGR2GRAY)
    xs=np.arange(x-30,x+30)
    diff=np.mean(g[16:21,xs-3].astype(float)-g[16:21,xs+4],axis=0)
    x=int(xs[np.argmax(diff)]) if diff.max()>36 else x
    ret=f.copy()
    cable=ret.copy()
    for k in (0,1):
        origin=(x-1-6*k,516-16*k)
        y=501-44*k+6*np.sin(.42*i+k)*np.exp(-max(0,i-5)*.068)
        p=np.array([origin,(0,y)]).round().astype('int32')
        for offset,c,width in [(0,(26,30,29),4-k),(-1,(139,141,146),1)]:
            cv.line(cable,p[0]+[0,offset],p[1]+[0,offset],c,width,cv.LINE_AA)
    ret=cv.addWeighted(cable,.61,ret,.39,0)
    t=max(i-5,0)
    e=np.exp(-.14*t)
    # A fixed 3% overscan keeps the camera motion inside the image.
    m=cv.getRotationMatrix2D((672,384),.39*e*np.sin(t*1.6),1.03)
    m[0,2]+=14*e*np.sin(t*1.41)
    m[1,2]+=10*e*np.sin(t*1.79)
    return cv.warpAffine(ret,m,(1344,768),flags=cv.INTER_CUBIC)
