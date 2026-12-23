"""Third pair. Ground the departing vault and attach a shutter-integrated friction glow."""
import numpy as np,cv2 as cv
from pathlib import Path
import contact,depth
from contact import track,ease,anchor,source
from support import D,C,camera
def shadow(i,im):
    if i<41:return im
    l,t,r,b,wx,wy,fx,fy,*_=depth.controls(i)
    zoom=1.-.395*ease((i-34)/37)
    left=1370+(l-1370)*zoom;right=1370+(r-1370)*zoom
    bottom=169+(b-169)*zoom
    y,x=np.mgrid[146:350,380:1344].astype('f')
    width=right-left
    u=(x-left)/width
    v=y-bottom+6*zoom*(u-.5)
    shade=np.exp(-((u-.5)/.55)**6)
    patch=im[146:350,380:].astype('f')
    # Hold out near tyres and deck. Warm smears under the yellow truck
    # and the block are projected into the ground, not carried by the car.
    safe=ease((x-fx-20)/38)+ease((np.minimum(wy,fy)-y-4)/27)
    w=np.clip(safe,0,1)*ease((i-41)/16)
    smoke=np.exp(-((u-.66)/.67)**4-(v/16)**2)
    occlusion=shade*(.56*np.exp(-((v-1.)/4.5)**2)+.21*np.exp(-((v-2.)/12)**2))
    reflection=.22*np.exp(-((u-.37+.0017*v)/.48)**6)*ease(v/8)*np.exp(-(v/42)**2)
    rgb=patch*(1.-(occlusion+reflection)[:,:,None])
    rgb+=np.float32([15,14,12])*smoke[:,:,None]
    im[146:350,380:]=np.clip(patch+w[:,:,None]*(rgb-patch),0,255).astype('u1')
    return im
def scrape(i,frame):
    s,close,roll,up,force=track(i)
    patches=source(i,s)
    a=frame.astype('f')
    rng=np.random.default_rng(2158+i)
    for j,((x,y),f) in enumerate(zip(patches,force)):
        # No flash when unloaded. Most energy comes from the trailing rail.
        if f<500:continue
        rate=camera[i]['body_mps']/14.
        hot=(1-np.exp(-f/6700))*[.63,.98,.62,.46][j]*rate**.7
        lo,hi=max(0,int(x-236*s)),int(x+62*s)
        head=int(y-37*s);tail=min(624,int(y+118*s))
        Y,X=np.mgrid[head:tail,lo:hi].astype('f')
        u=(X-x)/s;v=(Y-y+2)/s
        rolloff=(y-197)/(1450-x)
        # Directional wet reflection from underneath the loaded pillar.
        ray=v+rolloff*u
        reflection=np.exp(-((u+50)/71)**2-(ray/9)**2)*ease((5-u)/23)
        reflection*=.7+.3*cv.GaussianBlur(rng.random(u.shape,dtype='f'),(9,3),1)
        core=np.exp(-(u/16)**2-((v+.06*u)/3.3)**2)
        light=.5*reflection+.56*np.exp(-(u/28)**2-(v/9)**2)+1.25*core
        a[head:tail,lo:hi]+=hot*light[:,:,None]*np.float32([118,204,255])
    return np.clip(a,0,255).astype('u1')
def bend(i,a):
    # Upper and lower pillar shift relative to the trimmed opening. The outer
    # door skin is left alone, unlike an all-body vertical scale.
    if i<40:return a
    s,close,roll,up,f=track(i)
    x,y=anchor(i)
    l=int(x-24*s);r=int(x+335*s);t=int(y-244*s);b=int(y+8)
    Y,X=np.mgrid[t:b,l:r].astype('f')
    u=(X-x)/s
    h=(y-Y)/s
    centre=155-16*ease((i-44)/11)
    surface=h-.58*(u-120)
    mask=np.exp(-((u-centre)/100)**4)*ease((surface-1)/47)*ease((181-surface)/95)
    bend=close*mask
    # Local buckle crest follows the deformation, persistent after unloading.
    out=cv.remap(a,X+bend*.32,Y-bend*.99,cv.INTER_CUBIC)
    a[t:b,l:r]=out
    return a
