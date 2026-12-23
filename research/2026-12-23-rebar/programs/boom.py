"""Road plane, depth and control maps share this exact pose. Slight offset
toward port to see the left doors, with bounded travel at each impact."""
import numpy as np
import lens
from props import a,D
from functools import lru_cache
@lru_cache(maxsize=1)
def install():
    eye,aim,rots,trans,ks=lens._rig()
    ticks=np.arange(len(a))
    ease=np.clip((ticks-105)/210,0.,1.)
    ease=ease**2*(3.-2.*ease)
    eye[:,0]-=1.95-.89*ease
    zoom=np.interp(ticks,[0,75,155,240,325,479],[.74,1.,1.,.82,.79,.90])
    zoom=lens._smooth(zoom[:,None],28).ravel()
    ks[:,0,0]*=zoom;ks[:,1,1]*=zoom
    eye[:,1]+=.4+.78*ease
    eye[:,2]=1.24+.24*ease
    aim[:,0]+=.53-.60*ease-1.08*np.maximum(1.-ticks/76.,0.)**2
    aim[:,2]+=.065
    impulse=np.minimum((a.side+a.n0+a.n1+a.n2+a.n3)/100000,1.)
    time=ticks/120.
    excursion=np.convolve(impulse,.015*np.sin(time*34)*np.exp(-time*13))[:len(ticks)]
    eye[:,2]+=excursion
    aim[:,2]-=excursion*.19
    for i in ticks:
        forward=lens._unit(aim[i]-eye[i]);right=lens._unit(np.cross(forward,[0,0,1]))
        rots[i]=np.vstack((right,np.cross(forward,right),forward))
        trans[i]=-rots[i]@eye[i]
    return eye,rots,trans,ks
if __name__=='__main__':
    eye,r,t,k=install()
    np.savez_compressed(D/'evidence/camera.npz',eye=eye,rotation=r,translation=t,K=k)
