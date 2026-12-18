"""A separate inspection of the 9th patrol, from the gap between the two lanes."""
import numpy as np
def hero(s,t,ev,original=None):
    q=s[round(t*120)]
    return np.array([340.5,644.89,.246]),np.r_[.59*q[12,:2]+.41*np.array([347.6,645.9]),.59+max(0.,q[12,2])*.45],38.,-.01
