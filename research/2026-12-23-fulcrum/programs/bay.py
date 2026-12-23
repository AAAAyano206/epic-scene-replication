"""Restore immobile architectural lines by reusing Coast's camera path and clean plate."""
from functools import lru_cache
from pathlib import Path
import numpy as np,cv2 as cv,depth
from depth import ease,X,Y
from support import C,camera,D
@lru_cache(None)
def second_unit():
    import sys
    sys.path.insert(0,str(C/'programs'))
    import coast
    cap=cv.VideoCapture(str(coast.src));cap.set(1,45);mid=cap.read()[1];cap.set(1,95);last=cap.read()[1];cap.release()
    return coast.plate(last,mid)
def apply(i,frame,strength=1.0):
    take=depth.apply(i,frame,strength)
    if i<=37:return take
    l,t,r,b,wx,wy,fx,fy,deck,pipe,pipey,mid=depth.controls(i)
    phase=ease((i-34)/37)*strength
    zoom=1-.395*phase
    left=1370+(l-1370)*zoom
    top=169+(t-169)*zoom
    right=1370+(r-1370)*zoom
    bottom=169+(b-169)*zoom
    # Coast's moving guardrail extends under the occluded vault up to the pier.
    # Static bridge and far lamp posts use the camera's old projection.
    cam=camera[i]['camera_m']
    u=np.clip(1-X/1320,0,1)
    z=1/(1+(cam-3.1)*u/21.)
    far=cv.remap(second_unit(),1320+(X-1320)*z,197+(Y-197)*z,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
    far=cv.GaussianBlur(far,(5,3),1.1)
    # Unchanged original everywhere except behind the receding convoy.
    orig=frame[:360].astype('f')
    recover=ease((X-l+76)/69)*ease((Y-t+32)/28)
    add=orig+(far-orig)*recover[:,:,None]
    # Extend only as far down as the existing skyline of the near car.
    edge=np.interp(X[0],[0,l-120,pipe-2,wx-50,wx+50,fx+45,fx+65,1344],[200,204,pipey-12,mid-10,mid-4,mid-3,308,309])
    for x,y,w,h in [(wx,wy,54,88),(fx,fy,39,78)]:
        dx=abs(X[0]-x)
        edge=np.where(dx<w,np.minimum(edge,y-5+h*(1-np.sqrt(np.maximum(0,1-(dx/w)**2)))),edge)
    keep=ease((edge[None,:]-Y+3)/8)
    # Leave the foreground tyres, vault body and tow cars untouched.
    protect=ease((X-left+9)/9)*ease((Y-top+12)/11)*ease((right+7-X)/6)*ease((bottom+8-Y)/8)
    cab=ease((X-right+9)/10)*ease((Y-137)/22)
    alpha=ease((i-37)/15)*keep*(1-protect)*(1-cab)
    alpha*=ease((239-Y)/30)
    # Keep the original bridge over the entire sky. Do not restore part of the old vault.
    sky=ease((X-r-26)/50)*ease((155-Y)/33)
    add=add+(orig-add)*sky[:,:,None]
    take[:360]=np.clip(take[:360]+(add-take[:360])*alpha[:,:,None],0,255).astype('u1')
    # Keep one entire distant bridge above the trucks.
    cover=ease((X-np.maximum(1095,right+6))/21)*ease((147-Y)/12)
    take[:360]=np.clip(take[:360]+cover[:,:,None]*(orig-take[:360]),0,255).astype('u1')
    return take
