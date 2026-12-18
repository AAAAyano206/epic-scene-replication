"""Preserve screen direction from the north turn through the broken gate."""
import numpy as np
from finale import smooth
def turn(state,t,ev):
    g,b,v=state[round(t*120),:3,:2]
    focus=.34*g+.31*b+.35*v
    k=smooth(33.6,40.45,t)
    return np.r_[focus+[-2.7+5.5*k,-15.75+1.67*k],26.73-7.54*k],np.r_[focus+[.1,-1.39*k],1.13],23.5-4.18*k,-.92+1.6*k
def chase(state,t,ev):
    x,y=state[round(t*120),3,:2]
    k=smooth(1.06,5.31,t)
    return np.array([x+7.9-2.15*k,y+12.6-4.35*k,4.62-3.57*k]),np.array([x+.69,y-1.41,.98]),30.+2.9*k,-1.2+2.47*k
