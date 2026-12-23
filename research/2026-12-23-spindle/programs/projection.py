"""Register contact geometry to the 1344 x 624 photographic plate.
The local projective Jacobian is a shot estimate. No full camera calibration."""
import sys,cv2 as cv,numpy as np,csv
from pathlib import Path
D=Path(__file__).resolve().parents[1]; E=D/'evidence'; O=D/'outputs'
F=D.parent/'2026-12-23-fulcrum'; C=D.parent/'2026-12-23-coast'
sys.path.append(str(F/'programs'))
import contact,convoy,skin
cv.setNumThreads(1)
a=np.genfromtxt(E/'states.csv',delimiter=',',names=True).view(np.recarray)
p=np.genfromtxt(E/'contacts.csv',delimiter=',',names=True).reshape(480,4).view(np.recarray)
camera=np.genfromtxt(C/'evidence/camera.csv',delimiter=',',names=True)
gap=a.by-a.y-(a.by[200]-a.y[200])
def state(i):
    n=5*i;window=slice(max(0,n-2),n+3)
    s=camera[i]['foreground_scale']
    x,y=contact.anchor(i)
    force=p.force[window].mean(0)
    # Project impulse-weighted world contact positions relative to the car.
    delta=np.stack([p.x[window]-a.x[window,None],p.y[window]-a.y[window,None]],axis=2)
    local=np.sum(delta*p.force[window,:,None],axis=0)/np.maximum(1.,np.sum(p.force[window],axis=0))[:,None]
    u,v=local.T
    spots=np.stack([x+s*(u*59+v*41),y+s*(-u*3-v*5)],axis=1)
    # Do not move the average centre along with a change of loaded pillars.
    return float(s),force,spots
def buckle(i,base):
    """Keep the ground seam pinned. Only the window aperture yields locally."""
    if i<39:return base
    n=i*5;s,_,_=state(i);x,y=contact.anchor(i)
    l=max(0,int(x-420*s));r=min(1344,int(x+465*s))
    t=int(y-381*s);b=int(y+17*s)
    Y,X=np.mgrid[t:b,l:r].astype('f')
    U=(X-x)/s;H=(y-Y)/s
    ease=contact.ease
    side=ease((U-28)/278)
    level=H-95*side
    # Loaded near pillar and crossbar. The ground remains at zero displacement.
    col=np.exp(-((U-173)/87)**2);front=ease((U-110)/160)
    maxrear=max(a.p0[n],a.p1[n]);maxfront=max(a.p2[n],a.p3[n])
    crush=(maxrear*(1-front)+maxfront*front)
    rebound=np.clip(.733-a.z[n]-.58*(maxrear+maxfront),-.04,.04)
    movement=(.53+col*.26)*crush*176*s
    shape=ease((U+415)/110)*ease((446-U)/102)*ease((348-H)/138)
    compression=ease((level-1)/71)
    # Add the transient contribution only after the first roof strike.
    bounce=105*rebound*s*ease((i-46)/3)*(1-ease((i-57)/7))
    disp=(movement+bounce)*compression*shape
    crease=col*np.sin(np.pi*np.clip(level/96,0,1))*shape*crush*79*s
    z=base.copy()
    z[t:b,l:r]=cv.remap(base,X-crease,Y-disp,cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)
    return z
def scrape(i,frame,energy=1.):
    s,force,pts=state(i);x,y=contact.anchor(i)
    x0=max(0,int(x)-381);x1=min(1344,int(x)+193)
    y0=int(y)-73;y1=min(624,int(y)+98)
    f=frame.copy()
    contact.erase(f,x,y,s,i)
    if not (force>500).any():return f
    bg=f[y0:y1,x0:x1].astype('f'); light=np.zeros_like(bg)
    yy,xx=np.mgrid[y0:y1,x0:x1].astype('f')
    for j,(pt,w) in enumerate(zip(pts,force)):
        if w<=500:continue
        u,v=pt;vel=a.vy[5*i]/16.
        amount=(1-np.exp(-w/6000))*vel**.68*[1,.71,.75,.57][j]*energy
        # Only loaded points can emit. A kernel illuminates the wet ground.
        h=xx-u;k=yy-v+.135*h
        halo=np.exp(-(h/(12*s))**2-(k/(3.3*s))**2)+.24*np.exp(-(h/26)**2-(k/7)**2)
        wet=np.exp(-((h+35)/53)**2-((k+(.26-.135)*h)/5)**2)*contact.ease(-h/13)
        bg+=amount*(.39*wet+halo*1.63)[:,:,None]*np.float32([93,198,255])
        rng=np.random.default_rng(4107+31*i+j)
        for _ in range(rng.poisson(24*amount)):
            age=rng.random()**1.53;d=age*rng.uniform(37,188)*s*vel
            l=rng.uniform(3,19)*s*vel
            tilt=(v-197)/(1450-u)+rng.normal(0,.11)
            jump=rng.uniform(1,22)*4*age*(1-age)
            start=(round(u-d-x0),round(v+d*tilt-jump-y0))
            end=(round(u-d-l-x0),round(v+(d+l)*tilt-jump-y0))
            c=(np.float32([83,192,255])*rng.uniform(.47,1.25)*(1.-age)**1.05).tolist()
            cv.line(light,start,end,c,1)
    bg+=cv.GaussianBlur(light,(5,5),.59)+cv.GaussianBlur(light,(19,19),3)*1.7
    f[y0:y1,x0:x1]=np.clip(bg,0,255).astype('u1')
    return f
def paint(i,frame,geometry=True):
    pic=convoy.apply(i,frame,float(max(0,gap[i*5])))
    if i<39:return pic
    if geometry:pic=buckle(i,pic)
    return scrape(i,pic)
def fields(name):
    m=dict(np.load(C/'evidence/glide.material.npz'))
    z=dict(np.load(C/'evidence/glide.attn.npz'))
    g=dict(np.load(C/'evidence/glide.npz'));g={k:g[k] for k in ['identity','contact','damage']}
    # Delete the inherited roof load after the trip. Keep earlier contact history.
    g['contact'][39:]=0
    for i in range(39,107):
        j=min(i,95);s,f,pts=state(j)
        for (x,y),w in zip(pts,f):
            if w<=500:continue
            layer=np.zeros_like(g['contact'][i])
            cv.ellipse(layer,(round(x/3),round((y+72)/3)),(13,5),-7,0,360,round(255*(1-np.exp(-w/6100))),-1)
            g['contact'][i]=np.maximum(g['contact'][i],cv.GaussianBlur(layer,(9,9),2))
    for k,t in enumerate(z['stamp']):
        t=int(min(95,t));n=t*5
        if z['part'][k]==3:
            # The old folded region is a persistent part, not a new force.
            assert abs(a.door[n]-a.door[155])<1e-7
            z['force'][k]=0.
            continue
        _,f,_=state(t)
        rate=1-np.exp(-f.sum()/20000)
        z['force'][k]=rate
        strength=.32+.45*rate+.23*min(1,(a.p2[n]+a.p0[n])/.22)
        z['gain'][k]*=strength
        m['gain'][4*k:4*k+4]*=strength
    for suffix,data in [('',g),('.attn',z),('.material',m)]:np.savez_compressed(E/(name+suffix+'.npz'),**data)
def encode(path):
    import subprocess as sp
    return sp.Popen(['ffmpeg','-nostdin','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-c:v','libx264','-qp','12','-threads','2','-preset','fast','-pix_fmt','yuv420p','-movflags','+faststart',str(path)],stdin=sp.PIPE)
def build():
    v=cv.VideoCapture(str(F/'outputs/fold.mp4'))
    fr=[v.read()[1] for _ in range(96)];v.release()
    stable=skin.prepare(fr)
    assert np.ptp(a.door[120:])<1e-9 and a.door[120]>.1
    jobs={n:encode(O/(n+'-guide.mp4')) for n in ('inertia','pillar')}
    with (E/'emitters.csv').open('w') as f:
        wr=csv.writer(f,lineterminator='\n');wr.writerow('frame support x y normal_n'.split())
        for i,frame in enumerate(fr):
            src=convoy.apply(i,stable.get(i,frame),float(max(0,gap[i*5])))
            if i>=39:
                s,force,pts=state(i)
                for j,(pt,w) in enumerate(zip(pts,force)):wr.writerow([i,j,*pt,w])
            for name,pipe in jobs.items():
                pic=src if i<39 else scrape(i,buckle(i,src) if name=='pillar' else src)
                pipe.stdin.write(pic.tobytes())
                if i==95:cv.imwrite(str(E/(name+'-end.png')),cv.copyMakeBorder(pic,72,72,0,0,cv.BORDER_REPLICATE))
    for name,pipe in jobs.items():
        pipe.stdin.close();assert pipe.wait()==0
        fields(name)
if __name__=='__main__':build()
