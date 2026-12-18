"""Hold both lateral slides before chasing the trucks out over the zebra crossing."""
from gantry import hero as previous
from finale import smooth
import numpy as np
def hero(s,t,ev,original=None):
    e,a,f,r=previous(s,t,ev)
    weight=smooth(56.55,58.23,t)*(1-smooth(59.92,62.11,t))
    y=smooth(57.9,60.46,t)
    eye=np.array([339.8+.95*y,667.6+6.*y,21.2+6.*y])
    aim=np.array([337.8+.6*y,639.67+6.95*y,1.4])
    return e+(eye-e)*weight,a+(aim-a)*weight,f+(19.4-f)*weight,r
