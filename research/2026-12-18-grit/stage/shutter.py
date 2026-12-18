"""Single-frame exposure integration for already edited 24p plates, reset at each cut."""
import cv2 as cv,numpy as np
y,x=np.indices((588,1344),dtype=np.float32)
def expose(im,neighbour):
    # No neighbouring RGB samples are blended. Read only the local motion tangent.
    def small(a):
        return cv.cvtColor(cv.resize(a,(448,196),interpolation=cv.INTER_AREA),cv.COLOR_BGR2GRAY)
    p=small(im);q=small(neighbour)
    flow=cv.calcOpticalFlowFarneback(p,q,None,.5,4,17,3,5,1.2,0)
    # Reject disoccluded contours and flow failures before increasing the shutter.
    v,u=np.indices(p.shape,dtype=np.float32)
    predicted=cv.remap(q,u+flow[:,:,0],v+flow[:,:,1],cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    err=cv.GaussianBlur(cv.absdiff(p,predicted),(5,5),1.2)
    k=np.minimum(.51,4./np.maximum(1,np.linalg.norm(flow,axis=2)))*np.clip(1.-err/47.,0.,1.)
    delta=cv.resize(cv.GaussianBlur(flow*k[:,:,None].astype('f'),(5,5),1.),(1344,588))
    dx,dy=cv.split(delta)
    def smear(t):
        return cv.remap(im,x+t*dx,y+t*dy,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    inner=cv.addWeighted(smear(.5),.5,smear(-.5),.5,0)
    outer=cv.addWeighted(smear(1.),.5,smear(-1.),.5,0)
    return cv.addWeighted(im,.27,cv.addWeighted(inner,.59,outer,.41,0),.73,0)
