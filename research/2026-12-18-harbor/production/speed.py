"""Maintain the pickup, wheel and paint identities during sub-second transitions."""
import numpy as np,os
from finale import smooth
from works import camera as base
def build():
    from stage import load
    from street import street as st
    from works import install
    import bpy
    install()
    if os.getenv('ANGLE')=='bogie':
        from quay import yard
        yard()
        return
    rng=np.random.default_rng(330)
    col=bpy.data.collections.new('Brick store and tram line');bpy.context.scene.collection.children.link(col)
    mats=[load.steel(k,rgb,r,m,True,e) for k,rgb,r,m,e in [
        ('Shale',(.049,.063,.068),.43,.61,0),('Ochre',(.45,.195,.052),.47,.26,0),
        ('Silicate',(.24,.249,.201),.39,.57,0),('Milled oak',(.153,.083,.035),.36,.53,0),
        ('Satin glazing',(.066,.093,.129),.145,.39,.067),('Burnt brick',(.183,.062,.032),.74,.07,0),
        ('Teal grey',(.047,.117,.109),.43,.24,0),('Cream',(.60,.53,.46),.65,.12,0),
        ('Signal',(.91,.055,.011),.3,.22,4.6),('Lamp',(.97,.78,.44),.27,.27,4.7)]]
    parts=[([],[]) for _ in mats]
    def wall(cx,cy,dx,dy,length,kind):
        nx,ny=-dy,dx
        def b(i,x,y,z,w,d,h):st._box_faces(parts[i],(cx+x*dx+y*nx,cy+x*dy+y*ny,z),(w,d,h) if dx else (d,w,h))
        for j in range(length):
            x=4.6*j
            b(kind,x,-.12,7.4,4.59,.23,14.8)
            b(3,x-2.16,.05,7.33,.32,.42,14.9)
            b(2,x,.13,14.88,4.64,.65,.34)
            for z in [6.,9.35,12.7]:
                b(4,x,.1,z,3.54,.2,2.35)
                for k in [-1.7,-.85,0,.85,1.7]:b(0,x+k,.25,z,.064,.1,2.35)
                for k in [-1.13,0,1.13]:b(0,x,.22,z+k,3.58,.09,.074)
                b(2,x,.25,z-1.26,3.88,.47,.12)
            b(0,x,.072,2.3,3.84,.18,4.)
            b(6,x,.51,4.31,4.21,1.05,.169)
            for z in np.arange(.49,4.26,.24):b(6,x,.19,z,3.8,.066,.094)
            b(9,x,.38,4.076,1.37,.052,.065)
            b(7,x+1.,.221,2.51,.55,.04,.38)
    wall(18.,315.6,0,1,7,5)
    wall(17.2,318.1,1,0,24,5)
    wall(108.,282.,-1,0,20,6)
    wall(17.9,193.,0,1,20,5)
    wall(322.2,280.,0,-1,16,5)
    wall(358.,316.,0,1,22,5)
    wall(358.,318.,1,0,18,6)
    for y in (327.,362.):
        for x in (329.,351.):
            for dy in (-1.42,1.42):
                st._box_faces(parts[3],(x,y+dy,4.13),(.51,.51,8.26))
                st._box_faces(parts[3],(340.,y+dy,8.51),(25.3,.41,1.14))
                for xx in np.arange(329.,352.,1.2):st._box_faces(parts[1],(xx,y+dy,8.51),(.103,.531,1.19))
        st._box_faces(parts[0],(340.,y,8.33),(25.,2.82,.182))
    for j,m in enumerate(mats):
        if parts[j][0]:st._mesh_object('Lock works '+str(j),*parts[j],m,col)
def shot(s,t,events):
    n=min(len(s)-1,round(t*120));q=s[n]
    def body(car,x,y,z):
        sn,cs=np.sin(q[car,3]),np.cos(q[car,3])
        return np.r_[q[car,:2]+[x*cs-y*sn,x*sn+y*cs],z]
    if os.getenv('ANGLE')=='bogie':
        if t<2.78:
            return body(0,-2.5,15.2,1.31+.11*t),body(0,-3.61,1.3,1.04),32.05,-.6
        return body(0,3.15,.35,.42),body(0,1.,1.61,.46),31.,-1.82
    if os.getenv('ANGLE')=='abrasion':
        k=smooth(27.68,30.7,t)
        if t<31.8:return body(1,-3.65+.44*k,1.35,.6),body(1,-1.,1.65,.748),29.5,-.45
        return body(1,-3.2,3.5,.93),body(1,-.8,1.,.67),21.6,.32
    return base(s,t,events)
