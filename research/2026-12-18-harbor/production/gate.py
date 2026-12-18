"""Mechanical movement of the two lock gates and the narrow, single-vehicle inspection spur."""
import numpy as np,math
from finale import smooth
def build():
    from stage import load
    import bpy
    anchor=load.link('Bonded depot',None,None,(170.,331.,0))
    iron=load.steel('Oxide',(.03,.055,.053),.34,.68,True)
    aqua=load.steel('Flaked green',(.031,.106,.101),.42,.48,True)
    matte=load.steel('Dry granite',(.295,.289,.28),.75,.19,True)
    silver=load.steel('Bare rod',(.21,.21,.193),.41,.65,True)
    orange=load.steel('Wear orange',(.68,.179,.028),.29,.44,True)
    light=load.steel('Amber warning',(.999,.19,.005),.28,.22,False,7.3)
    white=load.steel('Off-white',(.71,.71,.638),.49,.32)
    red=load.steel('Closed',(.99,.008,.004),.34,.27,False,6.8)
    def b(root,m,p,size,bev=.012):return load.shape('Lock rail',p,size,m,root,bev)
    def text(root,word,x,y,z,size,mat):
        font=bpy.data.curves.new('Industrial','FONT')
        font.body=word;font.size=size;font.align_x='CENTER';font.align_y='CENTER';font.extrude=.004
        font.materials.append(mat)
        ob=load.link('Metal lettering',font,root,(x,y,z));ob.rotation_euler.x=math.pi/2
    for side in [-1.,1.]:
        post=side*8.95
        b(anchor,matte,(post,0,3.63),(.83,1.54,7.26),.05)
        b(anchor,iron,(post,-.81,4.64),(.84,.14,2.31))
        for i in range(3):
            b(anchor,[red,iron,iron][i],(post,-.92,5.32-.65*i),(.49,.15,.436),.087)
        for i in range(6):
            b(anchor,[iron,orange][i%2],(post,-.795,.22+.39*i),(.816,.06,.376))
        for j in range(5):
            x=(9.69+j)*side
            b(anchor,matte,(x,0,.47),(.98,1.63,.94),.041)
            b(anchor,iron,(x,.34,2.81),(.14,.125,5.1))
            for h in np.arange(1.14,5.44,.34):b(anchor,silver,(x,.41,h),(1.,.036,.036))
        panel=load.link('Sliding leaf',None,anchor)
        for k in range(40):
            x=side*(k+.5)*.223
            b(panel,aqua,(x,0,1.84),(.221,.12+(k%2)*.066,3.52),.007)
            b(panel,iron,(x,0,4.46),(.041,.045,1.998))
        for z in [.23,2.72,3.58,4.96,5.43]:
            b(panel,iron,(side*4.45,-.09,z),(8.93,.24,.147))
        for j in range(7):b(panel,iron,(side*1.45*j,-.097,2.78),(.127,.27,5.46))
        for j in range(13):b(panel,orange if j%2 else white,(side*(j+.53)*.68,-.252,1.11),(.64,.03,.142))
        b(panel,orange,(side*.16,-.13,2.78),(.178,.31,5.45))
        text(panel,'03',side*2.84,-.275,1.88,1.1,white)
        for f in range(454,688,4):
            panel.location.x=side*(8.18*(1-smooth(19.2,26.24,f/24))+.073)
            panel.keyframe_insert('location',frame=f)
        for f in [0,687,1200]:
            panel.location.x=side*(8.253 if f==0 else .073)
            panel.keyframe_insert('location',frame=f)
        for xx in [post,side*7.88]:
            b(anchor,light,(xx,-.31,7.24),(.254,.254,.26))
    b(anchor,iron,(0,0,6.42),(19.06,1.49,1.03),.029)
    text(anchor,'CUSTOMS    /    03',0,-.76,6.42,.563,white)
    for y in [-.2,.2]:b(anchor,silver,(0,y,.009),(26.,.06,.018))
    # A reserved maintenance corridor on the left, with a measured 3.2 m clear opening.
    service=load.link('Maintenance branch',None,None,(302.,300.,0))
    for y in [6.37,9.83]:
        b(service,matte,(0,y,.4),(.81,.64,.8),.04)
        b(service,orange,(0,y,1.8),(.263,.26,3.6))
        for i in range(5):b(service,white,(0,y,.58+i*.5),(.272,.269,.138))
    b(service,iron,(0,8.1,3.53),(.16,4.19,.74))
    for k in range(10):b(service,[white,orange][k%2],(-.09,6.37+.38*k,3.28),(.061,.38,.137))
    for x in range(-4,19,2):
        b(service,matte,(x,6.34,.356),(1.96,.51,.712),.051)
        b(service,orange,(x,6.34,.746),(1.88,.215,.076))
    for y in [6.37,9.83]:b(service,red,(0,y,4.),(.178,.183,.27))
def shot(s,t,ev):
    if t<23.3:
        k=smooth(18.76,23.26,t)
        return np.array([165.+4*k,302.+13*k,7.1-3*k]),np.array([170.,331.,2.47]),28.-6*k,.32
    if t<26.82:
        k=smooth(23.32,26.76,t)
        return np.array([175.5-3.5*k,321.+1.7*k,1.37+.61*k]),np.array([169.6,331.,2.67]),23.5,-.6
    if t<31.:
        k=smooth(27.2,29.65,t)
        return np.array([166.+4*k,318.-5*k,2.6+3*k]),np.array([170.,331.,3.87]),24.8,.12
    k=smooth(31.8,36.18,t)
    return np.array([271.+20.4*k,302.+4*k,5.1-3.75*k]),np.array([302.,306.+2*k,1.6]),32.7-10.4*k,-.67
