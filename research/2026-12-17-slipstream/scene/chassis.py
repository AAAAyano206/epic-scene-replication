"""Fixed mechanical fittings in the deforming car frame. Metres, forward is +Y."""
import math
import numpy as np
from harbour import Geometry

def drivetrain():
    g=Geometry()
    iron=(.224,.215,.207)
    salt=(.397,.402,.391)
    pipe=(.459,.414,.348)
    steel=(.32,.324,.316)
    rubber=(.109,.104,.093)
    nut=(.50,.474,.423)
    def tube(a,b,r,col=steel,n=14,end=None):
        a=np.asarray(a);b=np.asarray(b);z=b-a;z=z/np.linalg.norm(z)
        x=np.cross(z,[0,1,0] if abs(z[2])>.92 else [0,0,1]);x/=np.linalg.norm(x)
        y=np.cross(z,x)
        t=np.arange(n+1)*(math.tau/n);c=np.outer(np.cos(t),x)+np.outer(np.sin(t),y)
        p=a+r*c;q=b+(r if end is None else end)*c
        for u in range(n):g.quad([p[u],p[u+1],q[u+1],q[u]],col,45)
        for i in range(1,n-1):
            g.quad([p[0],p[i],p[i+1],p[i+1]],col,45)
            g.quad([q[0],q[i+1],q[i],q[i]],col,45)
    def run(x,y,z,xx,yy,zz,r,col):tube((x,y,z),(xx,yy,zz),r,col)
    def box(x,y,z,w,h,d,c):g.box((x,y,z),(w,h,d),c,45)
    def bolt(x,y,z):tube((x,y,z),(x,y,z-.013),.012,nut,6)
    # The upper floor closes the chassis but leaves space for the suspension.
    box(0,0,.485,1.36,4.21,.135,iron)
    for side in (-1,1):
        s=side
        box(s*.608,0,.362,.096,4.16,.154,iron)
        box(s*.607,0,.282,.117,4.07,.018,steel)
        for i in range(-8,9):
            bolt(s*.603,i*.225,.275)
        # Aluminium heat shields, shaped pipes, clamps and silencers.
        box(s*.37,.02,.379,.36,2.16,.052,salt)
        for y in np.arange(-.99,1.06,.118):
            box(s*.37,y,.343,.337,.023,.023,steel)
        path=[(.282,1.30,.323),(.338,.93,.286),(.414,.66,.264),(.414,-.78,.267),(.37,-1.05,.301),(.37,-1.3,.388),(.377,-1.66,.363),(.44,-1.892,.308),(.44,-2.182,.30)]
        for (x,y,z),(u,v,w) in zip(path,path[1:]):run(s*x,y,z,s*u,v,w,.039,pipe)
        for y,h,r in ((.417,.395,.081),(-.494,.357,.089),(-1.922,.342,.095)):
            x=s*(.414 if y>-1. else .445);z=.286 if y>-1. else .327
            tube((x,y-h*.5,z),(x,y+h*.5,z),r,pipe,20)
            for f in [-.43,.43]:
                run(x,y+h*f-.014,z,x,y+h*f+.014,z,r+.006,salt)
        tube((s*.44,-2.19,.30),(s*.44,-2.09,.30),.061,salt,24)
        tube((s*.44,-2.191,.30),(s*.44,-2.16,.30),.049,rubber,24)
        for i in [-1,1]:
            y=1.47 if i==1 else -1.43
            run(s*.13,y,.34,s*.88,y,.36,.045,steel)
            for x in [.238,.29,.667,.724]:
                run(s*(x-.041),y,.346,s*(x+.042),y,.346,.068,rubber)
                for off in [-.027,0,.027]:run(s*(x+off),y,.346,s*(x+off+.010),y,.346,.075,iron)
            for a in [-1.,1.]:
                run(s*.346,y+a*.257,.327,s*.798,y,.308,.034,iron)
                box(s*.35,y+a*.26,.319,.114,.086,.06,iron)
                bolt(s*.35,y+a*.26,.291)
            run(s*.568,y-.169,.32,s*.613,y-.126,.548,.041,steel)
            for a in range(5):tube((s*.6,y-.16,.332+a*.031),(s*.6,y-.16,.348+a*.031),.070,rubber)
        for dx in [.061,.096]:
            run(s*(.603-dx),-.956,.276,s*(.603-dx),.906,.276,.007,salt)
    for y in [-1.83,-1.119,-.68,.219,1.12,1.864]:
        box(0,y,.323,1.213,.091,.072,iron)
        box(0,y,.281,1.213,.112,.016,steel)
        for x in [-.57,-.209,.209,.57]:bolt(x,y,.273)
    # Gear cases with concentric flanges, shaft and structural pan.
    run(0,-1.36,.267,0,1.41,.267,.053,iron)
    for y in [-1.432,1.47]:
        tube((-.121,y,.323),(.121,y,.323),.144,steel,22)
        for j in [-1,1]:
            x=.125*j
            tube((x-.014,y,.323),(x+.014,y,.323),.15,iron,24)
            for t in np.arange(12)*math.pi/6:
                yy=y+math.cos(t)*.13;z=.323+math.sin(t)*.13
                tube((x,yy,z),(x*1.175,yy,z),.013,nut,6)
    for y in [-1.084,-.526,.042,.61,1.154]:
        run(0,y-.038,.267,0,y+.038,.267,.071,steel)
        run(0,y,.267,0,y+.015,.267,.075,nut)
    for y,h,w in [(1.823,.491,.77),(.691,.74,.528),(-.176,.413,.36),(-1.865,.37,.519)]:
        box(0,y,.263,w,h,.119,iron)
        box(0,y,.203,w+.022,h+.019,.016,steel)
        for x in np.linspace(-w*.417,w*.417,7):box(x,y,.188,.027,h*.82,.021,steel)
        for a in [-1,1]:
            for b in [-1,1]:bolt(w*.47*a,y+b*h*.445,.193)
    return g.finish()

def trim_interior():
    g=Geometry()
    cloth=(.144,.139,.131);leather=(.10,.103,.112);pvc=(.233,.233,.226)
    # Segmented headliner, cross-bows, sun shades, central mirror and rear bench.
    for y in np.arange(-1.935,.55,.112):
        g.box((0,y,1.79),(1.655,.113,.049),cloth,40)
    for s in (-1,1):
        for y in np.arange(-1.90,.55,.16):
            g.box((s*.828,y,1.754),(.079,.163,.073),pvc,40)
        g.box((s*.457,.484,1.737),(.519,.208,.034),leather,40)
        g.line((s*.301,-1.625,1.235),(s*.301,-1.625,1.47),.021,pvc,42)
        g.line((s*.48,-1.625,1.235),(s*.48,-1.625,1.47),.021,pvc,42)
        g.box((s*.391,-1.59,1.441),(.345,.157,.196),leather,40)
        g.box((s*.41,-1.646,1.042),(.74,.178,.672),cloth,40)
        for j in range(8):
            x=s*(.103+.084*j)
            g.box((x,-1.547,1.026),(.081,.046,.56),leather,40)
        for z in (1.313,1.599):
            g.line((s*.886,-.68,z),(s*.886,-.68,z+.115),.028,pvc,42)
        g.box((s*.838,-1.46,.735),(.075,.88,.755),leather,40)
        g.box((s*.728,-.094,1.72),(.034,.275,.041),pvc,40)
        for x in [-.11,.11]:
            g.line((s*.72,-.094+x,1.716),(s*.764,-.094+x,1.78),.024,pvc,40)
    g.box((0,-1.374,.64),(1.481,.58,.209),leather,40)
    g.line((0,.484,1.755),(0,.436,1.663),.027,leather,40)
    g.box((0,.437,1.659),(.258,.053,.089),leather,40)
    for x in [-.398,.335]:
        g.line((x-.228,.764,1.191),(x+.067,.737,1.249),.014,(.085,.088,.093),40)
        g.line((x-.317,.733,1.228),(x+.316,.728,1.265),.014,(.074,.075,.082),40,.021)
    return g.finish()

def driver_details():
    """Lens, metal rims and temples move with the human, not the car cage."""
    g=Geometry()
    for s in [-1,1]:
        mount=np.array([-.47+s*.035,-.060,1.398])
        def loop(i,r):
            u=math.cos(i*math.pi/22);v=math.sin(i*math.pi/22)
            return mount+np.array([s*.029*r*u,+.003*(1.-u*u)-.014*r*u,.0169*r*v*(1.+.14*u)+.002*u])
        for i in range(44):
            g.quad([mount,loop(i,1.),loop(i+1,1.),mount],(.10,.13,.155),46)
            g.quad([loop(i,.94),loop(i,1.09),loop(i+1,1.09),loop(i+1,.94)],(.09,.08,.069),41)
        g.line(loop(1,1.),(-.47+s*.079,-.178,1.39),.005,(.118,.112,.097),41)
        g.line((-.47+s*.026,-.063,1.42),(-.47+s*.074,-.087,1.405),.004,(.085,.072,.063),41)
    # Raised knitted collar, joined across the garment material seam.
    for j in range(64):
        def edge(k,z,a,b):
            t=k*math.pi/32
            return (-.47+a*math.cos(t),-.18+b*math.sin(t),z-.011*math.sin(t))
        rings=[(1.226,.119,.102),(1.258,.092,.086),(1.286,.077,.076),(1.292,.073,.072),(1.292,.061,.06)]
        for part,(a,b) in enumerate(zip(rings,rings[1:])):
            ink=(.091,.116,.132) if part==2 or j%4==1 else (.054,.074,.092)
            g.quad([edge(j,*a),edge(j+1,*a),edge(j+1,*b),edge(j,*b)],ink,41)
    # Woven webbing over the jacket is skinned with the chest and meets the B-post guide.
    web=[(-.763,-.435,1.514),(-.681,-.170,1.273),(-.641,-.092,1.234),(-.574,-.058,1.167),
         (-.488,-.054,1.063),(-.359,-.067,.905),(-.244,-.047,.764),(-.208,-.104,.651)]
    for a,b in zip(web,web[1:]):
        d=np.array([.019,0.,.014]);a=np.array(a);b=np.array(b)
        g.quad([a-d,a+d,b+d,b-d],(.076,.074,.069),41)
        g.line(a+d,b+d,.0024,(.265,.272,.266),41)
    g.line((-.484,-.053,1.402),(-.456,-.053,1.402),.005,(.159,.154,.147),41)
    return g.finish()
