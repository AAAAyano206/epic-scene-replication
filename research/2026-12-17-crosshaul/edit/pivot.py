"""Re-route the long shot after the independent edit review. Use before cropping."""
import cv2 as cv
import numpy as np
# yellow hitch, blue hitch, original line pair near the truck, and at vault, yellow attachment
P=np.array([
[194,309,417,325,433,333,665,447,515],
[194,305,417,317,429,327,660,435,508],
[181,298,415,311,427,317,645,413,477],
[166,289,409,305,428,308,630,384,449],
[121,270,386,291,413,293,673,366,429],
[102,259,377,282,404,284,708,346,405],
[93,253,352,275,381,276,678,325,375],
[91,246,309,267,342,269,617,307,353],
],float)

def diverge(f,i):
    assert 0<=i<=70
    t=i/10
    j=int(t)
    ax,ay,bx,by,sx,sy,ex,ey,outer=P[j]*(1-t+j)+P[min(j+1,7)]*(t-j)
    crop=f[200:550,:760].copy()
    y0,y1=sy-200,ey-200
    # Use the local dark/light transitions on the vault to clamp the two tips to the physical edge.
    def edge(y):
        xx=np.arange(int(ex)-27,int(ex)+27)
        s=crop[round(y)-3:round(y)+4,xx].mean(axis=(0,2))
        v=np.argmax(s[:-5]-s[5:])
        return int(xx[v]+2) if s[v]-s[v+5]>20 else int(ex)
    mid=edge(y1)
    bottom=edge(outer-200)
    # Remove the old close pair in a tapered band. Both stripes move over misty grey pavement.
    X=np.arange(int(sx),mid)
    u=(X-sx)/(max(mid-sx,1))
    center=y0+(y1-y0)*u+6*u*(1-u)
    radius=np.interp(t,[0,3,5,7],[17,15,13,11])
    a=np.rint(center-(8+(radius-8)*u)).astype(int)
    b=np.rint(center+(9+(radius-9)*u)).astype(int)
    for q in range(0,39):
        y=a+q
        idx=y<=b
        w=((y[idx]-a[idx]+1)/(b[idx]-a[idx]+2))[:,None]
        crop[y[idx],X[idx]]=crop[a[idx]-1,X[idx]]*(1-w)+crop[b[idx]+1,X[idx]]*w
    overlay=crop.copy()
    for xa,ya,xz,yz in [(ax,ay-200,bottom,outer-200),(bx,by-200,mid,y1-4)]:
        u=np.linspace(0.,1.,120)
        pts=np.column_stack([xa+(xz-xa)*u,ya+(yz-ya)*u+14*u*(1-u)])
        for offset,c,w in [(0,(25,27,25),3),(-.82,(164,172,177),1)]:
            pp=np.rint((pts+[0,offset])*16).astype("int32")
            cv.polylines(overlay,[pp],False,c,w,cv.LINE_AA,shift=4)
    opacity=np.interp(t,[0,3,7],[.62,.50,.38])
    dst=f.copy()
    dst[200:550,:760]=cv.addWeighted(overlay,opacity,crop,1-opacity,0)
    return dst
