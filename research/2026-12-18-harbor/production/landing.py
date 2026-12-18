"""Stay inside the junction while tracking the two otherwise separate landing zones."""
import numpy as np
from finale import smooth
import closer,counter
def hero(s,t,ev,original=None):
    e,a,f,r=closer.hero(s,t,ev)
    e0,a0,f0,r0=counter.hero(s,t,ev)
    k=smooth(55.,56.6,t)*(1-smooth(60.,61.85,t))
    # Retain height for the side of the blue truck at maximum separation.
    # The crane retreats without outrunning the road corridor.
    e+=np.array([1.0,4.,4.45])*k
    first=smooth(56.53,57.18,t)*(1-smooth(57.27,58.77,t))
    a+=np.array([-2.4,2.,0.])*first
    return e,a,f-.49*first,r
