"""World-space steel vault, roadside barrier, tow cables and impulse debris."""
from pathlib import Path
import numpy as np
D=Path(__file__).resolve().parents[1]
E=D.parent/'2026-12-23-spindle/free/evidence'
a=np.genfromtxt(E/'states.csv',delimiter=',',names=True).view(np.recarray)
p=np.genfromtxt(E/'contacts.csv',delimiter=',',names=True).reshape(480,4).view(np.recarray)
def rot(s):
    w,x,y,z=s
    return np.float32([[1-2*(y*y+z*z),2*(x*y-z*w),2*(x*z+y*w)],[2*(x*y+z*w),1-2*(x*x+z*z),2*(y*z-x*w)],[2*(x*z-y*w),2*(y*z+x*w),1-2*(x*x+y*y)]])
def pose(row,box=False):
    if box:return rot((row.bw,row.bi,row.bj,row.bk)),np.float32([row.bx,row.by,row.bz])
    return rot((row.qw,row.qx,row.qy,row.qz)),np.float32([row.x,row.y,row.z])
class Solid:
    def __init__(self):self.data=[]
    def add(self,x,n,c,r,m=0):
        self.data.append(np.hstack([x,n,np.tile([*c,r,m,0.,0.],(len(x),1))]))
    def box(self,xyz,d,c,r=.52,m=.65):
        for axis in range(3):
            for sign in (-1,1):
                f=np.roll(np.array([[sign,-1,-1],[sign,1,-1],[sign,1,1],[sign,-1,1]]),axis,axis=1)
                n=np.zeros(3);n[axis]=sign
                self.add(xyz+f[[0,1,2,0,2,3]]*np.array(d)*.5,np.tile(n,(6,1)),c,r,m)
    def rod(self,aa,bb,radius,c,r=.4,m=.8,k=12):
        x=np.array(aa);y=np.array(bb);z=y-x
        z=z/max(np.linalg.norm(z),1e-8)
        h=np.cross(z,np.eye(3)[np.argmin(abs(z))]);h=h/np.linalg.norm(h)
        theta=np.linspace(0,np.pi*2,k+1)[:,None]
        n=np.sin(theta)*h+np.cos(theta)*np.cross(z,h)
        v=n*radius
        def comb(*vs):return np.stack(vs,1).reshape(-1,3)
        self.add(comb(x+v[:-1],x+v[1:],y+v[1:],x+v[:-1],y+v[1:],y+v[:-1]),comb(n[:-1],n[1:],n[1:],n[:-1],n[1:],n[:-1]),c,r,m)
        self.add(comb(x+v[:-1],x+v[1:],np.broadcast_to(x,(k,3))),np.tile(-z,(3*k,1)),c,r,m)
        self.add(comb(y+v[:-1],y+v[1:],np.broadcast_to(y,(k,3))),np.tile(z,(3*k,1)),c,r,m)
    def pack(self):
        v=np.vstack(self.data).astype('f')
        return v,np.arange(len(v),dtype='u4')
def safe():
    q=Solid();plate=(.103,.108,.11);rim=(.185,.185,.17);black=(.018,.021,.022)
    q.box((0,0,0),(2.6,2.16,2.26),plate)
    q.box((0,-1.085,0),(2.44,.056,2.08),black)
    q.box((0,-1.12,0),(2.36,.085,2.),(.122,.133,.131))
    for sig in [-1,1]:
        q.box((sig*1.27,0,0),(.095,2.24,2.3),rim)
        q.box((0,0,sig*1.11),(2.64,2.23,.072),rim)
        for y in np.linspace(-.92,.92,4):
            q.box((1.312*sig,y,0),(.038,.052,2.15),rim)
        for z in [-.75,-.53,.53,.75]:
            q.rod((1.17*sig,-1.17,z),(1.17*sig,-1.17,z+.17),.071,rim)
        for x in np.linspace(-1.05,1.05,13):
            q.rod((x,-1.164,.92*sig),(x,-1.178,.92*sig),.018,rim,k=6)
    for radius,y,c in [(.54,1.18,black),(.50,1.21,rim),(.453,1.22,plate),(.129,1.3,black),(.094,1.34,rim)]:
        q.rod((0,-1.16,.08),(0,-y,.08),radius,c,k=60)
    theta=np.linspace(.0,2*np.pi,41)
    h=np.stack([np.cos(theta)*.39,-np.ones_like(theta)*1.305,np.sin(theta)*.39+.08],1)
    for i in range(40):
        q.rod(h[i],h[i+1],.023,rim,k=6)
        if i%5==0:q.rod((0,-1.305,.08),h[i],.019,rim,k=6)
    return q.pack()
def kerb():
    q=Solid()
    for i in range(10):
        y=8.9+i
        q.box((5.96,y,.155),(.298,.99,.31),(.37,.335,.261),.9,0.)
        for off in [-.3,.1]:
            q.box((5.809,y+off,.195),(.009,.18,.15),(.052,.052,.043),.6,0.)
    for y in [8.45,18.35]:q.box((5.96,y,.32),(.153,.07,.012),(.69,.28,.019))
    return q.pack()
def cables(t):
    s=a[t];R,T=pose(s,True);q=Solid()
    for j,x in enumerate([-.85,.85]):
        u=R@[x,1.03,-.52]+T;v=np.array([s['tx'+str(j)],s['ty'+str(j)]-2.,.66])
        b=np.linspace(0,1,19)[:,None];xyz=u+(v-u)*b
        sag=np.sqrt(max(0.,9.2**2-np.sum((u-v)**2)))*.40
        xyz[:,2]=np.maximum(.025,xyz[:,2]-(4*b*(1-b)).ravel()*sag)
        for l,h in zip(xyz,xyz[1:]):q.rod(l,h,.021,(.135,.118,.086),.32,k=6)
    return q.pack()
def sparks():
    """World-space particles. Sample births only where there is contemporary load."""
    rng=np.random.default_rng(941);rows=[]
    for tick in range(len(a)):
        for j,b in enumerate(p[tick]):
            if b.force<=500:continue
            vel=a[tick].vy
            count=rng.poisson(.75*(vel/12.)**1.1*(1-np.exp(-b.force/6000))*6.)
            for _ in range(count):
                life=rng.uniform(.04,.22)
                rows.append((tick,j,b.force,b.x,b.y,max(.005,b.z),rng.normal(0,1.1),vel*rng.uniform(.11,.77),rng.uniform(.15,1.48),life,rng.uniform(.2,1.)))
    return np.array(rows)
def trails(t,rows):
    age=(t-rows[:,0])/120
    ix=(age>=0)&(age<rows[:,9]);b=rows[ix];age=age[ix,None]
    def pos(dt):
        x=b[:,3:6]+b[:,6:9]*dt
        x[:,2]=np.maximum(.002,x[:,2]-4.905*dt.ravel()**2)
        return x
    return pos(age),pos(np.maximum(age-.008,0)),b[:,10]*(1-age.ravel()/b[:,9])**2
if __name__=='__main__':
    z=sparks()
    np.savetxt(D/'evidence/particles.csv',z,delimiter=',',fmt='%.8g',header='tick,pillar,force,x,y,z,vx,vy,vz,lifetime,power',comments='')
    print(len(z),z[0],safe()[0].shape,kerb()[0].shape,cables(5)[0].shape)

def cradle():
    """Supplement the imported floor pan with visible chassis detail."""
    q=Solid();coat=(.034,.033,.031);rubber=(.013,.014,.012);alloy=(.12,.125,.12);steel=(.079,.077,.065)
    for sign in (-1,1):
        x=.674*sign
        q.box((x,.01,-.615),(.079,3.61,.065),coat)
        for j in range(19):
            y=-1.48+j*.161
            q.box((sign*.456,y,-.613),(.311,.021,.029),steel,.51)
            q.rod((x,y,-.645),(x,y,-.652),.015,alloy,k=6)
        for y in (-1.43,1.43):
            q.rod((.29*sign,y,-.626),(.83*sign,y,-.555),.042,coat)
            for s in (-1,1):
                q.rod((.38*sign,y+.29*s,-.623),(.834*sign,y,-.57),.033,steel)
            q.rod((.24*sign,y,-.64),(.72*sign,y,-.61),.023,alloy)
            q.rod((.74*sign,y,-.608),(.81*sign,y,-.591),.057,rubber)
    for y in (-1.74,-1.15,.77,1.61):
        q.box((0,y,-.61),(1.41,.068,.058),coat)
    for x in (.224,.265,.298):q.rod((x,-1.52,-.633),(x,1.43,-.637),.011,alloy,k=6)
    q.box((.012,1.345,-.632),(1.07,.65,.074),rubber,.76)
    for x in np.linspace(-.4,.4,14):q.box((x,1.345,-.675),(.022,.49,.025),steel)
    q.rod((0.,-1.32,-.623),(0.,1.28,-.623),.04,steel)
    q.rod((-.113,-1.27,-.613),(-.113,1.32,-.613),.035,(.277,.23,.165))
    q.rod((-.113,-.75,-.614),(-.113,-.27,-.614),.078,alloy)
    q.rod((-.113,-1.27,-.614),(-.39,-1.72,-.617),.038,alloy)
    q.rod((-.39,-1.72,-.617),(-.39,-2.22,-.617),.076,alloy)
    q.box((.011,-1.44,-.618),(.41,.285,.113),coat)
    for i in range(8):q.box((-.128+.036*i,-1.44,-.68),(.013,.205,.018),alloy)
    return q.pack()
