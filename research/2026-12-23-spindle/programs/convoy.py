"""Single inverse map for the existing photographed far layer, metres to parallax."""
import cv2 as cv,numpy as np
cv.setNumThreads(1)
def soft(t):
    a=np.clip(t,0.,1.);return a*a*(3.-2*a)
# Image observations on the actual input (already projected once). Each row is
# frame, visible left edge of vault, leading police wheel crest x,y, top of deck.
keys=np.array([[40,480,840,185,239],[50,678,877,210,255],[55,750,902,205,247],
 [60,878,927,199,243],[65,955,956,205,245],[70,996,980,206,245],[74,1026,992,206,245],
 [84,1079,1021,212,245],[95,1125,1068,216,244]],'f')
def apply(i,f,gap):
    if i<=40 or gap<=0:return f.copy()
    assert f.shape==(624,1344,3) and np.isfinite(gap)
    left,wx,wy,h=[np.interp(i,keys[:,0],r) for r in keys.T[1:]]
    # A continuous invertible transport to the escape lane. Keep a safe depth
    # buffer while the wheel occludes the block. Do not stamp a second face.
    rate=soft((i-68)/17)*gap/(gap+84.)
    if not rate:return f.copy()
    x0=max(0,int(left-230));Y,X=np.mgrid[0:320,x0:1344].astype('f')
    newleft=left+(1343-left)*rate
    fixed=wx+37
    # Piecewise affine inverse with ordered knots and vertical architectural
    # lines. Keep the visible sliver of road between the wheel and the vault.
    U=np.interp(X,[x0,fixed,newleft,1343],[x0,fixed,left,1343]).astype('f')
    low=np.clip((X-fixed)/max(newleft-fixed,1),0,1)
    V=Y+(Y-170.)*rate/(1.-rate)*low
    # Sample the uncovered area from ahead on the same road. The static
    # architecture is never sampled through the police wheel.
    broad=np.interp(X,[x0,newleft,1343],[x0,left,1343]).astype('f')
    guard=soft((Y-wy+22)/19.)
    U=broad+(U-broad)*guard
    V=Y+(Y-170)*rate/(1-rate)*np.clip((X-x0)/(newleft-x0),0,1)
    keep=soft((294-Y)/66.)*soft((Y-119)/20.)*soft((X-left+13)/12.)
    keep*=1.-soft((Y-wy+13)/13.)*soft((fixed-X+12)/15.)
    warped=cv.remap(f,U,V,cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
    # Recover open roadway and sky between foreground and far layer. Patch
    # from a strip to the left of the original vault, excluding the wheel.
    b=np.clip(left-10-(newleft-X)*.11,0,1343).astype('f')
    clear=cv.remap(f,b,np.minimum(Y,wy-4).astype('f'),cv.INTER_LINEAR)
    asphalt=cv.remap(f,(1200+.14*(X-left)).astype('f'),np.clip(253+(Y-221)*.91,248,320).astype('f'),cv.INTER_LINEAR)
    h=soft((Y-203)/12.)[:,:,None]
    fill=clear*(1-h)+asphalt*h
    alpha=soft((newleft-X-3)/10.)*soft((newleft-left)/20.)*soft((X-left+8)/12.)
    warped=warped+(fill-warped)*alpha[:,:,None]
    out=f.copy();roi=out[:320,x0:]
    roi[:]=np.clip(roi+(warped.astype('f')-roi)*keep[:,:,None],0,255).astype('u1')
    return out
