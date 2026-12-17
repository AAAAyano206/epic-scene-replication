"""Wet viaduct and port in metres. The windows, steel trusses and piles are physical occluders."""
import numpy as np,math
from math import sin,cos,pi
from random import Random
bluegrey=(.29,.335,.356)
steel=(.515,.558,.562)
night=(.097,.132,.158)
paint=(.80,.561,.097)
concrete=(.443,.487,.496)
rust=(.374,.195,.142)
white=(.83,.854,.825)
gold=(1.,.79,.43)
class Geometry:
    def __init__(self):
        self.faces=[]
    def quad(self,points,col,tag=20):
        self.faces.append((points,col,tag))
    def box(self,c,d,col=steel,tag=20,axis=None):
        x,y,z=c
        if axis is None:
            a,b,h=d[0]/2,d[1]/2,d[2]/2
            v=((x-a,y-b,z-h),(x+a,y-b,z-h),(x+a,y+b,z-h),(x-a,y+b,z-h),(x-a,y-b,z+h),(x+a,y-b,z+h),(x+a,y+b,z+h),(x-a,y+b,z+h))
        else:
            v=(np.array([(-1,-1,-1),(1,-1,-1),(1,1,-1),(-1,1,-1),(-1,-1,1),(1,-1,1),(1,1,1),(-1,1,1)])*(np.array(d)*.5) @ axis+np.array(c)).tolist()
        for q in [(3,2,1,0),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)]:
            self.quad([v[i]for i in q],col,tag)
    def line(self,a,b,d,col=steel,tag=20,thick=None):
        along=np.subtract(b,a)
        l=np.linalg.norm(along)
        if l<1e-4:return
        along/=l
        side=np.cross(along,[0,1,0] if abs(along[2])>.93 else [0,0,1])
        side/=np.linalg.norm(side)
        self.box(np.add(a,b)*.5,(d,thick or d,l),col,tag,np.array([side,np.cross(along,side),along]))
    def finish(self):
        faces=self.faces
        p=np.array([f[0]for f in faces],dtype='f')
        n=np.cross(p[:,1]-p[:,0],p[:,3]-p[:,0])
        n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],.000001)
        codes=np.asarray([[*f[1],f[2]]for f in faces],'f')
        t=np.hstack([n,codes])
        bundle=np.concatenate((p,np.broadcast_to(t[:,None,:],(len(t),4,7))),axis=2)
        ind=(np.arange(len(p),dtype='i')[:,None]*4+np.array([0,1,2,0,2,3],'i')).ravel()
        self.faces.clear()
        return bundle.reshape(-1,10),ind

def split(y,road):
    # Tangent to the off ramp after a continuous steering transition.
    t=max(0.,y-road['fork'])
    bend=road['ease']
    def curve(v):return v*v*.5/bend if v<bend else v-.5*bend
    return road['slope']*(curve(t)-curve(max(0.,t-75.)))
def build(road):
    g=Geometry();box=g.box;line=g.line;quad=g.quad
    rng=Random(1530)
    rampX,rampR,y0,y1=road['ramp']
    rampH=road['height']
    # Layer tags are material roles, and have no dependency on shot length.
    quad([(-41,-310,0),(245,-310,0),(245,920,0),(-41,920,0)],steel,21)
    quad([(-2200,-1950,-8.5),(2000,-1950,-8.5),(2000,2480,-8.5),(-2200,2480,-8.5)],bluegrey,22)
    # Wet concrete nose and crash wall. Separate expanded joints and reflector studs.
    def ramp(x,y):
        def smooth(z):
            t=max(0.,min(1.,z))
            return t*t*(3.-2.*t)
        h=rampH*smooth((y-y0)/(y1-y0))*smooth((rampR-x)/.72)
        return x,y,h+.006
    for i in range(32):
        a=y0+(y1-y0)*i/32;b=y0+(y1-y0)*(i+1)/32
        for k in range(12):
            c=rampX+(rampR-rampX)*k/12;d=rampX+(rampR-rampX)*(k+1)/12
            quad([ramp(c,a),ramp(d,a),ramp(d,b),ramp(c,b)],paint,24)
        quad([(rampX,a,0.),(rampX,b,0.),ramp(rampX,b),ramp(rampX,a)],paint,23)
    for k in range(12):
        c=rampX+(rampR-rampX)*k/12;d=rampX+(rampR-rampX)*(k+1)/12
        quad([(c,y1,0.),(d,y1,0.),ramp(d,y1),ramp(c,y1)],paint,23)
    # Following the six-axis solver's finite wall and two-metre taper.
    for x in (rampX,-5.12):
        quad([(x,y1,.0),(x,234.5,.0),(x,234.5,.89),(x,y1,.9)],paint,23)
        quad([(x,234.5,.0),(x,236.5,.0),(x,236.5,.012),(x,234.5,.89)],paint,23)
    for ya,yb,za,zb in [(y1,234.5,.9,.89),(234.5,236.5,.89,.012)]:
        quad([(rampX,ya,za),(-5.12,ya,za),(-5.12,yb,zb),(rampX,yb,zb)],paint,23)
    # Delineators sit alongside the nose. No invisible extension through the roll path.
    for j in range(3):
        y=y0+1.1+j*1.8
        box((rampX-.04,y,.16+j*.13),(.06,.17,.057),(.97,.6,.11),25)
    left=road['left'];right=road['right']
    for side in [-1,1]:
        def rail(y):return (left if side<0 else right+split(y,road))
        for i in range(-42,158):
            y=i*4.
            a=rail(y);b=rail(y+4)
            line((a,y,-.1),(b,y+4,-.1),.41,concrete,26,.5)
            for height,width,depth,col in [(.25,.116,.099,bluegrey),(.442,.091,.113,steel),(.794,.139,.119,steel)]:
                line((a,y,height),(b,y+4,height),width,col,20,depth)
            box((a,y,.38),(.117,.165,.87),bluegrey)
            box((a,y,.173),(.275,.267,.252),concrete,26)
            if i%3==0:box((a-side*.057,y,.743),(.07,.12,.102),(.928,.526,.128),25)
            if i%8==2 and (y<road['fork'] or side<0) and not (side<0 and 115.<y<314.):
                # Lamps are outside the driving envelope.
                x=a+side*.39
                box((x,y,4.24),(.119,.119,8.63),(.32,.356,.379))
                box((x,y,.62),(.205,.205,1.19),(.24,.242,.234))
                line((x,y,8.42),(x-side*1.65,y,9.18),.097)
                box((x-side*1.75,y,9.18),(.91,.363,.114),night)
                box((x-side*1.75,y,9.095),(.77,.316,.065),gold,27)
        # genuine depth to the bridge deck, with beams and supports
        for i in range(-5,19):
            y=i*27.
            x=rail(y+13.5)-side*.35
            box((x,y+13.5,-.64),(.78,27.,.85),concrete,26)
            box((x-side*1.3,y,-4.69),(1.52,2.21,8.3),concrete,26)
    # Separation island, a second guardrail and delineators only outside the traffic lane.
    for i in range(200):
        y=road['fork']+i*3.
        sep=split(y,road);sep2=split(y+3,road)
        if sep<6.4:continue
        for a,b in [(3.63,3.63),(sep-2.61,sep2-2.61)]:
            line((a,y,.061),(b,y+3,.061),.281,concrete,26,.28)
            line((a,y,.49),(b,y+3,.49),.156,steel,20,.158)
            box((a,y,.29),(.1,.15,.575),steel)
            if i%2==0:box((a,y,.617),(.114,.07,.079),gold,25)
    # Continuous quay foundation. Reproduce survey RNG for each bank instead of floating piers.
    # The minimum waterward x of the set is 47 m. Fender piles extend below the water surface.
    for side in [-1.,1.]:
        def waterfront(y):
            return side*(41.6+2.15*sin(y*.027)+2.05*cos(y*.058)+(9 if side>0 and y>145 else 0))
        for yy in range(-260,661,10):
            x=waterfront(yy);xx=waterfront(yy+10)
            for zz,sz,w,mat in [(-7.33,3.85,1.9,35),(-5.41,.34,2.05,26),(-8.20,.31,2.01,35)]:
                line((x,yy,zz),(xx,yy+10,zz),w,(.263,.283,.294),mat,sz)
            q=(x+xx)*.5
            box((q+side*22.,yy+5,-7.81),(44.,10.03,4.62),(.235,.246,.254),35)
            for sy in (1.,7.3):
                xx1=waterfront(yy+sy)
                box((xx1-side*.965,yy+sy,-7.43),(.44,.72,3.55),(.067,.078,.079),35)
            if yy%30==0:
                box((x,yy,-5.0),(.48,1.22,.63),(.654,.406,.084),35)
                box((x,yy,-4.7),(.7,1.45,.16),(.784,.461,.117),35)
        for y in (-144.,-11.,67.,125.,296.,377.):
            tug(g,side*(abs(waterfront(y))-4.7),y,side)
    arcades(g)
    # Photogrammetric facades/terminals are now rendered by the trained district.
    for side in [-1.,1.]:
        for y in [-102,-18,78,132,202,343,417]:
            if rng.random()<.81:
                reach=rng.uniform(72.,96.)
                crane(g,side*(reach+39. if y==202 else reach),y,side,rng)
    # Both photographed buildings stand on the existing quay. Extend their
    # visible returns beyond the edge of the camera survey and close the roof.
    for side,bank,y0,length,cap in [(-1.,49.,220.,126.36,16.14),(1.,57.,245.,202.74,10.18)]:
        for dz,span,col in [(0.,2.1,(.19,.206,.202)),(.32,1.76,(.323,.326,.31)),(.53,1.38,(.154,.17,.174))]:
            box((side*(bank+6.1),y0,cap+dz),(12.1+span*1.7,length+.72,.28),col,26)
        for end in [-1.,1.]:
            pos=y0+end*(length*.5-.61)
            box((side*(bank+6.5),pos,(cap-5.44)*.5),(14.6,1.65,cap+5.54),(.29,.286,.277),26)
            box((side*(bank-.94),pos,(cap-5.28)*.5),(.81,1.32,cap+5.19),(.235,.239,.229),26)
        for a in np.arange(-length*.5+5.,length*.5-2.,17.):
            box((side*(bank+3.97),y0+a,cap+.66),(2.13,4.38,1.38),steel)
            box((side*(bank+3.91),y0+a,cap+1.31),(2.48,4.57,.08),night)
    return g.finish()
def crane(g,x,y,s,rng):
    steelblue=rng.choice([(.171,.253,.292),(.223,.339,.382),(.426,.236,.173)])
    line=g.line;box=g.box
    W=11.8;h=rng.uniform(22.,27.);p=rng.uniform(11.,17.)
    for d in (-1,1):
        for side in (-1,1):
            base=(x+side*W,y+d*5.8,-5.4)
            top=(x+side*W*.73,y+d*3.8,h)
            line(base,top,1.27,steelblue,20,1.05)
            line((base[0],base[1],-4.6),(top[0],y-d*3.8,h),.315,steelblue)
            box((base[0],base[1],-4.1),(2.74,2.46,2.71),night)
        line((x-s*45.,y+d*3.,h),(x+s*23.,y+d*3.,h),1.19,steelblue,20,1.71)
        line((x-s*7.,y+d*3.,h),(x-s*5.,y+d*3.,h+p),.872,steelblue)
        line((x+s*7.,y+d*3.,h),(x-s*5.,y+d*3.,h+p),.621,steelblue)
        for u in [-44,-36,-19,13,21]:
            line((x-s*5.,y+d*3.,h+p),(x+s*u,y+d*3.,h+.9),.112,night)
        line((x-s*26.,y+d*.71,h-1.),(x-s*26.,y+d*.71,h-12.41),.092,night)
        for j in range(-10,6):
            a=x+j*4.25
            line((a,y+d*3.,h+.85),(a+4.25,y+d*3.,h+.85),.096,steel)
    box((x-s*26.,y,h-12.46),(4.3,2.11,.65),(.622,.392,.175))
    box((x,y,h),(W*2.4,8.3,1.45),steelblue)
    box((x+6*s,y,h+3.1),(8.6,7,4.4),(.693,.693,.651))
    box((x-s*12,y,h-2.4),(3.1,3.7,3.),steelblue)
    box((x-s*12,y,h-2.25),(3.2,3.74,1.02),night)
    line((x-s*5.,y-3.,h+p),(x-s*5.,y+3.,h+p),.915,steelblue)
    box((x-s*5.,y,h+p+.37),(1.,.87,.67),(.913,.257,.109),27)

def tug(g,x,y,side):
    # Small harbour tugs moored against the fenders.
    body=(.113,.134,.142);cream=(.721,.729,.711)
    shiplen=9.+2.5*cos(y)
    g.box((x,y,-8.14),(4.78,shiplen*1.86,1.65),body,35)
    for i in range(10):
        w=4.69*(1.-(i/10.)**2)
        g.box((x,y+shiplen*.93+.32*i,-8.06), (w,.34,1.49),body,35)
    for s in (-1.,1.):
        g.box((x+s*2.38,y,-7.87),(.124,shiplen*1.8,.21),rust,25)
        g.box((x+s*1.83,y,-7.22),(.095,shiplen*1.45,.39),steel)
    g.box((x,y+1.6,-6.34),(3.5,4.68,2.24),cream)
    g.box((x,y+1.3,-5.19),(3.82,4.12,.74),night)
    g.box((x,y+1.3,-4.72),(4.18,4.52,.26),cream)
    g.box((x,y-1.1,-3.13),(.14,.14,3.47),cream)
    g.box((x,y-1.1,-2.09),(1.99,.21,.17),cream)
    for k in (-1.04,1.04):
        g.box((x+k,y-2.06,-5.71),(.46,.68,3.52),night)
        g.box((x+k,y-2.06,-4.46),(.48,.7,.34),rust,25)

def arcades(g):
    """Bridge the measured ground levels to the fictional channel. Concrete arcades and warehouse bays."""
    levels=[(-400,-2.6),(-170,-2.2),(-70,-1.3),(3,2.9),(69,6.12),(146,4.76),(226,4.45),(295,2.6),(335,1.39),(379,-2.25),(680,-2.6)]
    ys,zs=zip(*levels)
    rnd=Random(6842)
    for s,b in [(-1,66.),(1,77.)]:
        start=b-8.
        for y in range(-396,678,12):
            h=np.interp(y,ys,zs);x=s*start
            g.box((x+s*72.,y,(h-10.)*.5),(144.,12.08,h+10.),(.212,.242,.256),35)
            g.box((x,y,h),(.73,12.10,.43),(.418,.420,.401),26)
            g.box((x+s*.28,y,h+.48),(.37,12.02,.76),(.32,.327,.316),35)
            for a in (-5.82,-2.,2.,5.82):
                g.box((x-s*.34,y+a,(h-5.6)*.5),(.79,.53,h+5.6),(.35,.352,.346),26)
            for a in (-4.,0.,4.):
                g.box((x-s*.04,y+a,(h-6.6)*.5),(.12,3.31,h+4.03),(.086,.108,.119),20)
                for off in (-.5,.5,1.5):
                    if h>off-2:g.box((x-s*.23,y+a,h-2.09-off),(.14,3.36,.13),(.24,.247,.244),20)
            if y%36==0:
                g.line((x,y,h),(x,y,h+5.72),.116,steel)
                g.box((x,y,h+5.7),(.81,.21,.13),steel)
            if -150<y<400 and rnd.random()<.45:
                for i in range(rnd.randint(1,3)):
                    paintbox=rnd.choice([(.315,.21,.169),(.224,.267,.262),(.225,.309,.347),(.306,.328,.339)])
                    g.box((x-s*4.2,y-.52,-4.23+i*2.42),(2.4,10.62,2.38),paintbox,28)
        for center,span,top,warm in [(-65,26,10,0),(74,21,11,1),(173,27,9,0),(245,32,12,1),(322,30,9,0)]:
            if s<0:center+=39.
            z=np.interp(center,ys,zs)
            face=s*(start+1.9)
            tint=(.377,.266,.208) if warm else (.367,.382,.372)
            g.box((face+s*5,center,z+.5*top),(10,span,top),tint,26)
            g.box((face+s*4.97,center,z+top),(10.85,span+.35,.39),(.217,.232,.235),20)
            for j in range(int(span/3.2)):
                yy=center-span*.5+1.7+3.2*j
                g.box((face-s*.083,yy-1.41,z+top*.5),(.24,.19,top),tint,26)
                for zz in np.arange(z+1.84,z+top-.6,3.25):
                    g.box((face-s*.11,yy,zz),(.31,2.1,1.82),(.126,.17,.195),20)
                    for gap in [-.98,0,.98]:g.box((face-s*.32,yy+gap,zz),(.135,.069,1.95),steel,20)
                    g.box((face-s*.25,yy,zz-.976),(.51,2.36,.17),(.55,.54,.49),26)
                    g.box((face-s*.267,yy,zz+.345),(.17,2.08,.087),steel,20)
