"""Crane up the north street as the second interceptor comes under the lens."""
import numpy as np
from finale import smooth
from landing import hero as early
def hero(s,t,ev,original=None):
    e,a,f,r=early(s,t,ev)
    if t<=58.55:return e,a,f,r
    k=smooth(58.55,60.45,t)
    u=smooth(59.55,64.7,t)
    # Keep the eastbound exit and the second wreck in the same landscape frame.
    end=np.array([332.+18*u,674.+13*u,21.+16*u])
    aim=np.array([345.4+25.3*u,648.95-.9*u,1.2])
    return (1-k)*e+k*end,(1-k)*a+k*aim,(1-k)*f+k*(20.-3.*u),r
