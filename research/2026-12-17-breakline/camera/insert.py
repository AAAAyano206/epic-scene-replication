"""Secondary unit photography in the master clock. Intervals are half-open.
All contacts remain in the uninterrupted primary camera.
"""
import numpy as np

# name, first frame, last frame (excluded). The interval 850..889 is the H3 reaction.
CUTS=[('hitch',37,60),('pursuit',64,94),('tail',108,136),('spin',142,165),
      ('rush',244,273),('axle',280,307),('flare',315,342),('pinch',368,406),
      ('outboard',597,628),('closing',657,696),('trap',706,737),('snatch',901,930),
      ('sky',930,995),('roadblock',997,1031),('pull',1120,1142),('counter',1351,1384)]
def mode(frame):
    for label,first,last in CUTS:
        if first<=frame<last:return label,(frame-first)/(last-first)
    return None,0
def position(row,offset):
    a=row[3];c,s=np.cos(a),np.sin(a)
    x,y,z=offset
    return row[:3]+[c*x-s*y,s*x+c*y,z]
def camera(state,t):
    ix=int(np.clip(round(t*120),0,len(state)-1));s=state[ix];name,u=mode(round(t*24))
    def p(j,*v):return position(s[j],v)
    if name=='hitch':return p(2,-2.94,1.1,.44),p(2,-1.31,2.2,.54),30.,-2.
    if name=='pursuit':return p(3,.59,2.58,1.17),p(2,-.84,0,1.31),38.,.67
    if name=='tail':
        # Back down the road from the skidding vault. The two pursuing units appear together.
        return p(2,-1.91+3.82*u,-3.71,1.04-.46*u),p(3,3.15,-1.52,.80),32.,2.04-3.1*u
    if name=='flare':
        # Police lightbar anchored in foreground, target 16 metres ahead.
        return p(3,-.46,-1.66,1.73),p(2,-.95,0,1.06),43.-8.35*u,-1.2
    if name=='trap':
        return np.array([4.70,746.2,1.38]),np.array([1.9,s[1,1]+1.7,1.10]),53.-28*u,.42
    if name=='roadblock':
        return np.array([-9.87,1066.91,.90]),np.array([-.79,s[2,1],1.09]),64.-18*u,.11
    if name=='spin':return p(1,2.65,-2.09+1.31*u,.43),p(1,.91,-1.32,.46),25.,-4.3
    if name=='rush':
        y=state[round(10.89*120),2,1]+6.71
        return np.array([-5.47,y,.36]),np.array([-2.28,y-3.8+7.3*u,.82]),18.,1.26
    if name=='axle':return p(0,-2.93,2.55-1.7*u,.55),p(0,-.95,1.45,.58),27.,3.24
    if name=='pinch':return p(2,2.28,-.77,1.49),p(3,1.34,0,1.17),28.,-1.46
    if name=='outboard':return p(1,-1.18,-2.6,.651),p(2,1.34,1.32,.94),26.,1.31
    if name=='closing':return p(4,-.69,2.69,.913),p(2,.29,0,1.15),38.+7.*u,.72
    if name=='snatch':
        y=state[round(38.51*120),2,1]
        return np.array([11.28,y,.49]),np.array([4.06,y-8.33+17.19*u,1.2]),23.,.61
    if name=='sky':
        origin=s[2,1]
        return np.array([-17.7+24.*u,origin-112.+27.*u,164.-28.*u]),np.array([4.8,origin+17.,0.]),20.,-2.+u*3.
    if name=='block':return p(1,.53,2.65,1.17),np.array([.21,1068.,1.17]),57.+23*u,-.45
    if name=='pull':return p(0,-2.03,-3.17,.28),p(0,-.93,-1.84,.48),22.,1.32
    if name=='counter':return p(11,-.55,2.69,1.04),p(2,-.17,0,1.43),40.,-.62
    raise ValueError((name,t))
if __name__=='__main__':
    import sys
    print(','.join(str(i) for _,a,b in CUTS for i in (range(a,b) if 'all' in sys.argv else [a,(a+b)//2,b-1])))
