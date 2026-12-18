"""Low residual wheel-well vapour on the two consequence cameras; world-space, fixed seed."""
import cv2 as cv,numpy as np
from pathlib import Path
D=Path(__file__).resolve().parents[1]
pose=np.load(D/'solve/physics/state.npz')['state'][-1,[11,12]]
rng=np.random.default_rng(4517)
age=rng.uniform(-9,5,630)
noise=rng.normal(0,1,(630,3))
def fog(im,fr,tag):
    u=(fr-1452)/84
    t=u*3.5
    if tag=='left':
        c=np.array([342.-6.*u,640.+4.*u,12.-3.*u]);a=np.array([314.+2.*u,642.,1.1]);lens=31.-3.*u
    else:
        c=np.array([316.34-1.93*u,640.15-1.14*u,3.33-1.33*u]);a=np.array([302.+3.*u,635.47,1.03]);lens=33.-6.*u;t+=3.5
    axis=(a-c)/np.linalg.norm(a-c);right=np.cross(axis,[0,0,1.]);right/=np.linalg.norm(right)
    up=np.cross(right,axis)
    f=lens*672/36
    m=np.zeros((294,672),'f')
    for j,row in enumerate(pose):
        if j==1 and tag=='right':continue
        age0=age[j::2]+t;active=(age0>0)&(age0<4.3)
        z=age0[active]
        # The first vehicle is in front of the pursuit car. Avoid writing over the latter.
        o=np.array([row[0]-np.sin(row[3])*1.54,row[1]+np.cos(row[3])*1.54,.84])
        xyz=o+noise[j::2][active]*(.07+z[:,None]*.126)+z[:,None]*[.39,-.083,.59]
        view=xyz-c
        depth=view @ axis
        xy=np.stack([336.+f*(view @ right)/depth,147.-f*(view @ up)/depth],axis=1)
        rad=f*(.088+z*.174)/depth
        for (x,y),r,q in zip(xy,rad,z):
            if r<1 or not (-r<x<672+r and -r<y<294+r):continue
            s=max(3,int(r*1.9))
            l=max(0,int(x)-s);h=min(672,int(x)+s);b=max(0,int(y)-s);top=min(294,int(y)+s)
            yy,xx=np.ogrid[b:top,l:h]
            m[b:top,l:h]+=np.exp(-((xx-x)**2+(yy-y)**2)/(r*r*.59))*(.044*(1-q/4.3)*min(1,q*5))
    alpha=cv.resize(1-np.exp(-m),(1344,588))[:,:,None]
    return (im+(np.array([168,168,162],dtype='f')-im)*alpha).astype('uint8')
