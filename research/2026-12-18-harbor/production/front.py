"""The first interceptor from the adjoining lane. Review only."""
import numpy as np
def hero(s,t,ev,original=None):
    p=s[round(t*120),11]
    return np.array([333.35,630.54,.39]),np.r_[.75*p[:2]+.25*np.array([343.8,633.1]),.84+max(0.,p[2])*.61],29.,-.23
