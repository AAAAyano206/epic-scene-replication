"""Location unit. Crane gantries follow the working quay and never move with the vehicles."""
from math import sin,cos,pi
import numpy as np,os
from finale import smooth

def set_dress():
    from street import street
    from stage import load
    import bpy
    rng=np.random.default_rng(1741)
    col=bpy.data.collections.new('Railhead');bpy.context.scene.collection.children.link(col)
    palette=[('Red oxide',(.21,.047,.018)),('Crane',(.65,.28,.029)),('Sill blue',(.035,.098,.15)),
             ('Verdigris',(.028,.114,.08)),('Faded green',(.047,.17,.128)),('Blue',(.032,.085,.19)),
             ('Tin',(.144,.161,.173)),('Charcoal',(.025,.029,.031)),('Pale',(.645,.66,.61)),('Red lamp',(.89,.016,.008))]
    mats=[load.steel(k,c,.43,.52,True,5 if k=='Red lamp' else 0) for k,c in palette]
    parts=[([],[]) for m in mats]
    def bay(origin,turn,length,posts):
        def b(i,x,y,z,w,d,h):
            if turn:x,y,w,d=y,-x,d,w
            street._box_faces(parts[i],(x+origin[0],y+origin[1],z),(w,d,h))
        for side in (-1,1):
            for ix,y in enumerate(np.arange(5.,length-3.,6.29)):
                if os.getenv("OPEN_CROSS") and turn and y<24.:continue
                if any(abs(y-j)<4.6 for j in posts):continue
                x=side*11.24
                for level in range(rng.integers(1,4)):
                    z=1.28+2.57*level
                    m=rng.choice([0,2,3,4,5,6])
                    b(m,x,y,z,2.4,6.1,2.49)
                    for j in np.arange(-2.9,2.95,.22):b(m,x-1.21*side,y+j,z,.07,.071,2.38)
                    for d in (-1,1):
                        for c in [-.96,-.19,.19,.96]:b(6,x+c,y+d*3.07,z,.037,.044,2.31)
                        b(7,x,y,z+d*1.225,2.445,6.14,.06)
                        b(8,x-.67,y+d*3.076,z+.72,.22,.031,.18)
        for j,y in enumerate(posts):
            top=12.55+j*.35
            for side in (-1,1):
                x=side*10.3
                b(7,x,y,.52,1.48,5.21,1.04)
                for dy in (-1.74,1.74):
                    b(1,x,y+dy,top/2,.81,.84,top)
                    b(1,0,y+dy,top,29.,.98,1.76)
                    b(7,0,y+dy,top-.93,29.2,.86,.139)
                    for t in np.arange(0,top,.86):b(6,x-.48*side,y+dy,t,.1,.69,.049)
                for t in (3.,8.,top):b(1,x,y,t,.79,4.09,.5)
                for z in np.arange(1.4,3.,.43):
                    b(7,x,y-1.75,z,.838,.874,.16)
                b(9,x,y-2.33,top-.81,.46,.33,.34)
            b(1,4.,y,top-1.25,3.,4.8,1.43)
            b(2,4.,y,top-2.32,2.17,2.22,1.33)
            for dx in (-1.,1.):b(7,4.+dx,y,top-3.1,.05,.05,2.99)
            b(6,4.,y,top-4.58,2.5,.47,.25)
    bay((0,0),False,258.,[29.,92.,154.,226.])
    bay((0,300),True,325.,[51.,159.,241.,299.])
    for i,m in enumerate(mats):street._mesh_object('Quay '+str(i),*parts[i],m,col)

def shot(s,t,events):
    i=min(len(s)-1,round(t*120))
    g,b,v=s[i,:3,:2];c=(g+b)*.235+v*.53
    def cam(p,z,a,h,mm,roll=0):return np.r_[p,z],np.r_[a,h],mm,roll
    if t<6.3:
        k=smooth(.16,5.26,t)
        return cam(c+[-4.+8*k,-33.+12*k],36.-12*k,c+[1.,6.],1.2,27.-2.7*k,.75-.84*k)
    if t<10.65:
        # Follow the inside of the yellow truck while the opposite pair of headlights climbs into view.
        return cam(v+[5.52,-6.25],1.53+.24*(t-6.85),.3*v+.7*g,1.08,22.2,-1.36)
    if t<17.15:
        k=smooth(11.,16.,t)
        return cam([-9.4+5.34*k,308.4+2.6*k],16.8+7.4*k,c,1.22,22.1+.4*k,.66-1.9*k)
    if t<26.5:
        k=smooth(18.,24.7,t)
        return cam(c+[-16,4.-7*k],5.3+2.4*k,c,1.13,21.6,.5-k)
    if t<31.09:
        k=smooth(26.23,31.,t)
        return cam(c+[-24.+5.7*k,-4.+6.6*k],28.6-10*k,c+[4.,0.],1.3,23.1+3.2*k,-1.33+1.9*k)
    if t<36.92:
        return cam(c+[-15.,-1.43],3.48,c,1.24,21.78,1.)
    return cam(c+[4,-18],10.,c,1.14,26.3,-.1)
