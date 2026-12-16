"""Wet approach, flat crown and descending nose. Coordinates match scene/harbour.py."""
import numpy as np


def deck(x,y):
    if x < -6.33 or x > -4.44 or y < 227.1 or y > 236.5:
        return 0.,0.,0.
    if y<=232.5:
        t=(y-227.1)/5.4
        u=max(0.,min(1.,(-4.44-x)/.72))
        a=t*t*(3.-2.*t)
        b=u*u*(3.-2.*u)
        return .006+.90*a*b,-.90*a*6.*u*(1.-u)/.72,.90*b*6.*t*(1.-t)/5.4
    if x > -5.12:
        return 0.,0.,0.
    if y<=234.5:
        return .9-.005*(y-232.5),0.,-.005
    return .89-.439*(y-234.5),0.,-.439


def contact(vertices):
    # Endpoints of a long part can straddle the crest. Include the four long edges.
    if len(vertices)==8 and np.ptp(vertices[:,1])>.48:
        a=vertices[[0,1,4,5]]
        b=vertices[[2,3,6,7]]
        vertices=np.vstack((vertices,*[a+(b-a)*t for t in (.125,.25,.375,.50,.625,.75,.875)]))
    below=float(vertices[:,2].min())
    dx=dy=0.
    for x,y,z in vertices:
        h,sx,sy=deck(x,y)
        if z-h<below:
            below=z-h
            dx,dy=sx,sy
    return below,dx,dy
