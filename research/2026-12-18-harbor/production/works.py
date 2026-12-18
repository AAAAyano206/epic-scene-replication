"""Location dressing and cameras for the continuous industrial escape."""
import numpy as np,math,os
from finale import smooth
def install():
    import bpy
    from street import street as st
    from stage import load
    from mathutils import Vector
    rng=np.random.default_rng(618)
    col=bpy.data.collections.new('Industrial branch');bpy.context.scene.collection.children.link(col)
    mats=[load.steel(k,rgb,r,m,True,e) for k,rgb,r,m,e in [
        ('Oil stain',(.049,.057,.069),.48,.33,0),('Yellow paint',(.58,.32,.063),.42,.18,0),
        ('Conduit',(.24,.252,.254),.39,.57,0),('Old steel',(.123,.063,.035),.36,.53,0),
        ('Reinforced concrete',(.217,.205,.179),.71,.11,0),('Rose brick',(.224,.09,.036),.68,.02,0),
        ('Station green',(.057,.092,.062),.43,.17,0),('Cream',(.46,.456,.395),.65,.12,0),
        ('Signal',(.91,.055,.011),.3,.22,4.6),('Practical',(.97,.78,.44),.27,.27,4.7)]]
    parts=[([],[]) for _ in mats]
    def box(i,x,y,z,w,d,h):st._box_faces(parts[i],(x,y,z),(w,d,h))
    def drum(i,x,y,z,r,h,n=32):
        v,f=parts[i];a=len(v)
        for k in [0,1]:
            for j in range(n):
                w=2*math.pi*j/n
                v.append((x+r*math.cos(w),y+r*math.sin(w),z+h*k))
        for j in range(n):
            k=(j+1)%n
            f.append((a+j,a+k,a+k+n,a+j+n))
        f.append(tuple(a+n+k for k in range(n)))
    for side in [1,-1]:
        for y in np.arange(155.,259.,5.5):
            x=side*11.8
            box(5,x,y,2.72,.43,5.48,5.45)
            box(4,x,y,5.52,.47,5.5,.15)
            box(0,x-.29*side,y,3.68,.16,4.9,2.52)
            for z in np.arange(2.51,5.06,.45):box(6,x-.4*side,y,z,.087,5.,.058)
            for j in np.arange(-2.39,2.5,.55):box(6,x-.39*side,y+j,3.7,.086,.04,2.63)
            box(4,x,y-2.58,2.8,.84,.35,5.6)
            if rng.random()<.5:box(9,x-.56*side,y,5.09,.081,1.17,.071)
        for x in np.arange(24.,311.,6.4):
            if 135<x<195:continue
            y=300.+11.64*side
            box(4,x,y,.79,6.25,.51,1.58)
            for dx in np.arange(-3.,3.,.79):box(1 if dx>0. else 0,x+dx,y-side*.246,1.22,.78,.028,.18)
            for z in [1.72,2.41,3.15]:box(0,x,y,z,6.42,.046,.046)
            for dx in [-3.,0.]:box(2,x+dx,y,2.23,.066,.066,1.98)
            if x<106:
                box(6,x,y,4.15,6.38,.11,5.3)
                for z in [2.58,5.36]:box(0,x,y-side*.14,z,6.42,.055,.186)
    for x in [191.5,200.,208.5,217.,225.5,234.,242.5,251.,259.5,268.,276.5,285.]:
        h=15.8+2.85*int(x>233.)
        drum(4,x,284.,0.,4.18,h)
        for z in np.arange(1.,h,1.99):drum(2,x,284.,z,4.2,.067)
        drum(2,x,284.,h,4.25,.25)
        drum(6,x,284.,h+.26,3.66,.52)
        for dx in [-.24,.24]:box(2,x+dx,288.22,h/2,.065,.067,h)
        for z in np.arange(0.,h,.32):box(2,x,288.23,z,.52,.061,.036)
        box(6,x,284.,h+.96,8.55,1.4,.44)
        if x<226.:box(8,x,284.,h+1.39,.28,.28,.24)
    for x in [189.,230.,274.]:
        for y in (289.1,310.9):
            for ix in [-.95,.95]:
                box(3,x+ix,y,3.55,.267,.36,7.1)
                box(4,x+ix,y,.45,.74,.79,.89)
            for z in np.arange(1.13,7,.63):box(3,x,y,z,2.16,.2,.092)
        for dx in (-1.04,1.04):
            box(6,x+dx,300,7.2,.29,22.29,.45)
            box(3,x+dx,300,8.79,.13,22.3,.16)
            for y in range(289,312):box(6,x+dx,y,7.98,.12,.12,1.78)
        for dx in [-.51,0,.51]:box(2,x+dx,300.,7.51,.414,24.63,.43)
        for y in [294.,306.]:box(9,x,y,6.96,1.65,.18,.06)
    for i,m in enumerate(mats):
        if parts[i][0]:st._mesh_object('Pump works '+str(i),*parts[i],m,col)

def camera(s,t,ev):
    n=min(len(s)-1,round(t*120));q=s[n]
    g,b,v=q[:3,:2];c=.27*(g+b)+.46*v
    def point(e,z,tr,h,mm,roll=0):
        return np.r_[e,z],np.r_[tr,h],mm,roll
    def body(car,x,y,z):
        sn,cs=np.sin(q[car,3]),np.cos(q[car,3])
        return np.r_[q[car,:2]+[x*cs-y*sn,x*sn+y*cs],z]
    if t<10.25:
        k=smooth(5.,10.26,t)
        return point(c+[5.3-9.*k,-24.+6.*k],19.3-13*k,c+[0.,2.],1.34,23.4+1.4*k,.55-.7*k)
    if t<13.9:
        return point(v+[4.41,-6.4],.89+.11*(t-10.7),.62*v+.38*g,1.11,21.3,-1.96)
    if t<20.88:
        k=smooth(14.3,20.85,t)
        return point([-6.1+13.76*k,305.9+1.57*k],18.+9.8*k,c,1.22,24.4-3.8*k,.66-.75*k)
    if t<23.2:
        return point(c+[21.,1.48*(22.1-t)],1.95,.54*b+.46*g,1.08,35.4,-.32)
    if t<26.44:
        k=smooth(23.15,26.4,t)
        return point(c+[-13.,-3.47+4.38*k],8.21-4.21*k,c,1.33,21.18,-.67+k)
    if t<29.1:
        return point(c+[6.1,-9.05],2.16,c,1.33,17.43,1.32)
    if t<32.9:
        k=smooth(29.12,32.9,t)
        return point(c+[-16.6,3.75-6.5*k],2.31+1.78*k,c,1.39,21.2,1.19-1.24*k)
    if t<36.6 and not os.getenv('PLANT_LIFT'):
        return point(c+[-11.5,-3.8],1.32+.53*(t-33.),c,1.36,18.97,-.65)
    if t<43.3:
        k=smooth(36.07,43.3,t)
        return point([331.-3.2*k,289.76+13.65*k],21.76+12.*k,c,1.26,22.66-3.52*k,-1.44+1.4*k)
    return point(c+[3.15,24.45],1.48,.48*b+.52*g,1.22,39.2,-.34)
