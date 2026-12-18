"""A four-car trap closing too late. Remain with the pursuit after the vault clears."""
import numpy as np
from finale import smooth
def camera(s,t,events):
    i=min(len(s)-1,round(t*120));g,b,v=s[i,:3,:2]
    c=.25*(g+b)+.5*v
    if t<4.08:
        return np.r_[g+[4.15,7.25-1.24*t],.89+.12*t],np.r_[g+[0.,1.7],1.01],26.4,-.65
    if t<11.35:
        u=smooth(4.18,6.93,t);k=smooth(6.68,11.34,t)
        lead=c+(v-c)*.57
        # Pass beneath the last steel beam and emerge into the open intersection.
        eye=np.r_[lead+[4.41,-14.25],3.47]
        eye=(1-u)*eye+u*np.array([8.3-10.8*k,137.4+3.26*k,11.9-4.32*k])
        focus=(1-u)*np.r_[lead,1.25]+u*np.array([-.83+1.56*k,150.1+4.3*k,.89])
        return eye,focus,20.2+3.09*k,-.75+.91*k
    k=smooth(11.22,14.61,t)
    return np.array([8.1-4.8*k,146.65-1.5*k,1.14-.31*k]),np.array([.05,154.8,1.01]),30.5+3.1*k,1.4
