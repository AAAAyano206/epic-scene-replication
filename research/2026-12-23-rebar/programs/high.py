"""Rejected high camera, kept as a reproducible negative control."""
from pathlib import Path
import numpy as np, lens, boom
from props import a
from functools import lru_cache

@lru_cache(maxsize=1)
def setup():
    boom.install()
    eye,aim,r,tr,k=lens._rig()
    t=np.arange(len(a))
    h=np.clip((t-65.)/129.,0.,1.)
    high=1.-h*h*(3.-2.*h)
    eye[:,2]+=1.17*high
    eye[:,0]+=1.59*high
    aim[:,2]+=-.10*high
    eye[:,1]+=.48*(1.-high)-1.10*high
    # Measured pulse drives a damped displacement, not a change in playback rate.
    contact=np.minimum(1.,(a.n0+a.n1+a.n2+a.n3)/148000.)
    pulse=np.maximum(0.,np.diff(contact,prepend=0.))
    secs=t/120.
    ring=np.convolve(pulse,np.sin(42.*secs)*np.exp(-11.*secs))[:len(t)]
    eye[:,2]+=np.clip(.046*ring,-.05,.05)
    for i in t:
        z=lens._unit(aim[i]-eye[i]);x=lens._unit(np.cross(z,[0.,0.,1.]))
        r[i]=np.vstack((x,np.cross(z,x),z));tr[i]=-r[i]@eye[i]
    return eye,r,tr,k

if __name__=='__main__':
    # Reproduce the rejected early camera with the neutral material model.
    import sys, render, dolly
    stage=Path(sys.argv[1]);stage.mkdir(exist_ok=True,parents=True)
    dolly.setup=setup
    render.run('natural',120,stage,output_name='high')
