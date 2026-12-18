"""Pass above the zebra crossing so that the warehouse never masks the tow pair."""
import numpy as np
from finale import smooth
from overpass import hero as above
def hero(s,t,ev,original=None):
    eye,aim,f,r=above(s,t,ev)
    k=smooth(60.32,62.99,t)
    eye+=np.array([3.7*k,-35.4*k,19.6*k])
    yaw=smooth(60.25,62.75,t)
    aim[:2]=aim[:2]*(1-yaw)+(np.array([eye[0],646.2]))*yaw
    return eye,aim,f+.28*k,r
