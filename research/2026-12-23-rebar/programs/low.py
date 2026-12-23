"""Alternate physical camera. Uninterrupted four seconds, no cuts into the master."""
import sys,numpy as np
from pathlib import Path
import render,dolly,lens
from props import a
def mount():
    eye,r,tr,k=dolly.setup()
    t=np.arange(len(a))
    x=lens._smooth(a.x[:,None].astype(float),16).ravel()
    y=lens._smooth(a.y[:,None].astype(float),11).ravel()
    eye[:,0]=x+3.44
    eye[:,1]=y-6.70
    eye[:,2]=.52+.25*np.exp(-((t-145)/62)**2)
    k[:,0,0]=k[:,1,1]=1140.
    for i in t:
        aim=np.array([x[i]-.63,y[i]-.64,.77+.40*np.exp(-((i-151)/65)**2)])
        z=lens._unit(aim-eye[i]);right=lens._unit(np.cross(z,[0.,0.,1.]))
        r[i]=np.vstack((right,np.cross(z,right),z));tr[i]=-r[i]@eye[i]
    return eye,r,tr,k
if __name__=='__main__':
    eye,r,tr,k=mount()
    stage=Path(sys.argv[1]);stage.mkdir(exist_ok=True,parents=True)
    np.savez_compressed(stage/'low.npz',eye=eye,rotation=r,translation=tr,K=k)
    render.run('support',120,stage)
    (stage/'support.mp4').replace(stage/'low.mp4')
