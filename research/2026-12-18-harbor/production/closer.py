"""Alternative camera above the west corner. Keep the same solver and exposure times."""
import numpy as np
from finale import smooth
import counter
def hero(s,t,ev,original=None):
    eye,aim,mm,roll=counter.hero(s,t,ev)
    k=smooth(53.78,56.24,t)*(1-smooth(59.84,62.2,t))
    if k<=0: return eye,aim,mm,roll
    j=smooth(56.42,59.27,t)
    focus=smooth(56.2,56.6,t)*(1-smooth(57.28,58.5,t))
    eye=eye*(1-k)+np.array((335.-4.*j,653.0+.55*j,8.55+j*4.3))*k
    hit1=np.array([343.3-3.0*focus,635.2+3.2*focus,1.24])
    hit2=np.array([348.45,645.35,1.18])
    aim=(1-k)*aim+k*((1-j)*hit1+j*hit2)
    return eye,aim,mm*(1-k)+(21.4+.1*j)*k,roll
