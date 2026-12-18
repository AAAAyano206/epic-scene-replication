"""Cameras on the unbroken state clock. Transitions outside of the hero shot only."""
import math,numpy as np
from finale import hero,smooth
def pursuit(s,t,events):
    q=s[min(round(t*120),len(s)-1),:3,:2]
    gold,blue,load=q
    c=.28*gold+.28*blue+.44*load
    def shot(eye,target,f,roll=0):
        return np.array(eye,float),np.array(target,float),f,roll
    def follow(x,y,z,f,roll=0,h=1.15):
        return shot((* (c+[x,y]),z),(*c,h),f,roll)
    if t<2.37:
        u=smooth(-.2,2.65,t)
        return follow(8-12*u,-29+12*u,33-20*u,27-2*u,-1.2+1.8*u)
    if t<5.3:
        return follow(-6+1.6*(t-2.37),-14.6,3.39-.66*math.sin(1.2*t),24.0,-1.13)
    if t<14:
        u=smooth(11,14,t)
        return follow(-9.9+1.85*u,-15.5,10-4*u,24-2*u,-1.9*u)
    if t<17.12:
        return shot((16.8,307.3,1.32+.42*(t-14)),(*(.6*load+.4*c),1.27),20.1,.83)
    if t<18.1:
        return follow(-16.,-6.1,10.3,24.3,-1.3)
    if 22.35<t<26.15:
        u=smooth(22.32,26.,t)
        return shot((c[0]-15.8,295.1+5*u,25.7+9.4*u),(c[0]+3.5+2.8*u,301.3,1.2),17.4,.78-.9*u)
    if t<26: return follow(-15,5,10.3,24.3)
    if t<35.5:
        return follow(-14.6,4.5,7.1,21.8,-.65)
    if t<37.6:
        return follow(10.6,-12,6.35,22.4,.9)
    if 39.9<=t<42.62:
        u=smooth(39.8,42.6,t)
        return shot((336+7*u,500-10*u,59-22*u),(340,466,0),15.1+u*2,-.86)
    if t<40.25:
        # The broken barrier crossed the first lens at 37.958 s. Track from
        # the clear west lane instead, with a brief broadside of the near truck.
        lead=.21*blue+.79*load
        return shot((333.55,335.25,.47),(lead[0],lead[1]+.94,1.26),19.7,-.85)
    if t<46:
        return follow(7.8,-12.5,12.85,20.75,.87)
    if t<48.78:
        return shot((330.75,475.6,2.1),(340.,472+min(0,t-47.75)*7,1.39),22.2,-1.21)
    if t<50.99999:
        return follow(9.45,-18.55,15.9,27,.6)
    return hero(s,t,events)
