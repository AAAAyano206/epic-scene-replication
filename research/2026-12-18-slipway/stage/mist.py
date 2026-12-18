"""Water vapour, a low skid plume and street fragments released in world space."""
import cv2 as cv, numpy as np,json
class Plume:
 def __init__(self,camera,pack):
    self.m=camera['world'];self.f=camera['lens']*(1344/36)
    x=np.load(pack/'physics/state.npz')['state'].astype(float)
    v=np.gradient(x[:,:,:3],axis=0)*120
    rng=np.random.default_rng(12531)
    p=[]
    def emit(i,o,w,t0,r,rate,power,mode):
        p.append([i,*o,*w,t0,r,rate,power,mode])
    for j in [0,1,2,11,12]:
        for i in range(6030,7680,2):
            a=x[i,j];yaw=a[3];s=np.linalg.norm(v[i,j,:2])
            if a[2]>.13 or s<3.5 or (j!=2 and np.cos(a[5])<.72):continue
            axis=np.array([np.cos(yaw),np.sin(yaw),0]);front=np.array([-np.sin(yaw),np.cos(yaw),0])
            slip=abs(v[i,j]@axis)
            for sign in [-1.,1.]:
                o=a[:3]+sign*axis*(1.31 if j==2 else .89)-front*(1.37 if j==2 else 1.56);o[2]=.095
                speed=min(1,s/19.)
                w=axis*sign*rng.uniform(.4,1.46)+v[i,j]*rng.uniform(.23,.44)-front*1.1
                w[2]=rng.uniform(.32,1.5)*(.34+speed)
                strength=(.026+.029*min(1,slip/6.))*speed
                emit(i,o,w,rng.uniform(.43,.78),rng.uniform(.09,.22),rng.uniform(.74,1.46),strength,0)
    hits=json.loads((pack/'physics/events.json').read_text())
    for e in hits+json.loads((pack/'impact/events.json').read_text()):
        if e['t']<56 or e['t']>=60:continue
        k=round(e['t']*120)
        j=11 if k<7000 else 12
        for q in range(107 if 'vault' in [e.get('a'),e.get('b')] else 66):
            o=np.array(e['point'])+rng.normal(0,[.35,.35,.14]);o[2]=max(o[2],.16)
            w=rng.normal(0,[2.58,2.73,.96])+v[k-4,j]*rng.uniform(.03,.4)
            w[2]=rng.uniform(.6,2.65)
            emit(k+rng.integers(2,20),o,w,rng.uniform(.62,1.42),rng.uniform(.066,.19),rng.uniform(.9,1.74),rng.uniform(.016,.044),1)
    # A body dropping onto asphalt drives a short low sheet along the ground.
    for j in (11,12):
        for k in range(6790,7560):
            if v[k-1,j,2]<-1.45 and v[k,j,2]-v[k-1,j,2]>.85:
                for q in range(17):
                    o=x[k,j,:3]+rng.normal(0,[.68,.62,.05]);o[2]=.116
                    w=rng.normal(0,[1.7,1.15,.49])+.22*v[k,j];w[2]=rng.uniform(.28,1.3)
                    emit(k+rng.integers(1,9),o,w,.76,.125,1.18,.042,1)
    self.a=np.array(p,'f')
    coord=np.linspace(-1,1,33,dtype='f')
    self.rad=np.exp(-3.8*(coord[None,:]**2+coord[:,None]**2))
 def apply(self,i,img,z):
    m=self.m[i-6120];f=self.f[i-6120]*.5
    t=(i-self.a[:,0])/120
    ok=(t>=0)&(t<self.a[:,7]);a=self.a[ok];t=t[ok]
    p=a[:,1:4]+a[:,4:7]*((1-np.exp(-t*2.2))/2.2)[:,None]
    view=(p-m[:3,3])@m[:3,:3]
    dep=-view[:,2];dist=np.linalg.norm(view,axis=1)
    xy=view[:,:2]/np.maximum(.01,dep[:,None])*[f,-f]+[336,147]
    size=np.minimum(98,(a[:,8]+t*a[:,9])*f/np.maximum(.1,dep))
    wt=a[:,10]*np.sin(np.minimum(1,t*15.)*1.57)*(1-t/a[:,7])**1.57
    mask=(dep>1)&(size>1)&(xy[:,0]>-size)&(xy[:,0]<672+size)&(xy[:,1]>-size)&(xy[:,1]<294+size)
    al=np.zeros((294,672),'f');depth=z[::2,::2]
    for k in np.where(mask)[0]:
        x,y=np.rint(xy[k]).astype(int);r=int(round(size[k]));u=round(r*(.59+.31*a[k,11]))
        l=max(0,x-r);h=min(672,x+r+1);b=max(0,y-u);top=min(294,y+u+1)
        if h<=l or top<=b:continue
        g=cv.resize(self.rad,(2*r+1,2*u+1))[b-y+u:top-y+u,l-x+r:h-x+r]
        al[b:top,l:h]+=g*wt[k]*np.clip((depth[b:top,l:h]-dist[k]+.25)*2.,0,1)
    alpha=cv.resize(1-np.exp(-al),(1344,588))[:,:,None]
    return np.clip(img+(np.array([216,213,209],'f')-img)*alpha,0,255).astype('uint8')
