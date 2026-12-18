"""A separate low inspection camera, excluded from the hero master."""
import numpy as np
def hero(s,t,ev,original=None):
    q=s[round(t*120)]
    lead=q[12,:2]
    return np.r_[lead+[-2.73,6.85],.28],np.r_[lead+[-.74,.23],.57],32.,.15
