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
def market(state,t,ev):
    g,b,v=state[round(t*120),:3,:2]
    c=.3*g+.3*b+.4*v
    k=smooth(42.86,49.52,t)
    return np.r_[c+[8.21-12.52*k,-11.6-5.17*k],54.74-37.15*k],np.r_[c+[-.44,1.55-3.23*k],1.12],21.72+2.37*k,-1.2+1.92*k
def bleed(state,t,ev):
    g,b,v=state[round(t*120),:3,:2]
    c=.29*g+.29*b+.42*v
    k=smooth(32.9,36.7,t)
    return np.r_[c+[-16.5-1.71*k,3.8-4.4*k],6.35+4.23*k],np.r_[c,1.27],23.72-1.37*k,.7-.99*k
