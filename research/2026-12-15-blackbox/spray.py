"""Local volumetric passes. World-space procedural Gaussians, not a learned scene.
Project the motion-blurred 3D covariances via a pinhole camera. Composite in linear light.
Camera space in metres, Y up, Z forward. Depth sort and restricted support per splat.
"""
from pathlib import Path
import json,hashlib,csv,sys,subprocess as sp
import cv2,numpy as np
cv2.setNumThreads(1)
base=Path(__file__).resolve().parent
repo=base.parents[1]
out=base/'outputs/optics';out.mkdir(exist_ok=True)
w,h,f=1344,768,958.
cx,cy=w/2,h/2
flow=list(csv.DictReader((base/'motion/speed.csv').open()))
def km(t,name='red'):
    return float(flow[round(t*10)][name])/3.6
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def project(img,xyz,v,radius,color,opacity,shutter):
    if not len(xyz):return 0
    # Covariance R^2 I + shutter^2 vv^T / 12. Project by J Sigma J^T.
    x,y,z=xyz.T
    z=z.clip(.05)
    u=f*x/z+cx;b=-f*y/z+cy
    ss=(radius*f/z)**2
    dx,dy,dz=v.T
    du=f/z*(dx-x/z*dz)*shutter/np.sqrt(12)
    dv=-f/z*(dy-y/z*dz)*shutter/np.sqrt(12)
    aa=ss*(1+(x/z)**2)+du**2+.46
    dd=ss*(1+(y/z)**2)+dv**2+.46
    ad=-ss*x*y/z**2+du*dv
    inv=1/(aa*dd-ad*ad).clip(.0001)
    alpha=opacity*np.clip((ss+.7)*np.sqrt(inv),.035,1)**.47
    indices=np.where((z>.6)&(u>-40)&(u<w+40)&(b>-50)&(b<h+50)&(alpha>.002))[0]
    n=0
    for i in indices[np.argsort(-z[indices])]:
        hu=min(int(2.6*np.sqrt(aa[i]))+1,115);hv=min(int(2.6*np.sqrt(dd[i]))+1,100)
        lo=max(0,int(u[i])-hu);up=min(w,int(u[i])+hu+1)
        top=max(0,int(b[i])-hv);btm=min(h,int(b[i])+hv+1)
        if up<=lo or btm<=top:continue
        xx=np.arange(lo,up,dtype=np.float32)[None,:]-u[i]; yy=np.arange(top,btm,dtype=np.float32)[:,None]-b[i]
        q=(dd[i]*xx*xx+aa[i]*yy*yy-2*ad[i]*xx*yy)*inv[i]
        a=(alpha[i]*np.exp(-.5*q))[:,:,None]
        dst=img[top:btm,lo:up]
        dst+=(color[i]-dst)*a
        n+=1
    return n
def draw(src,name):
    cap=cv2.VideoCapture(str(src))
    assert cap.isOpened(),src
    n=int(cap.get(7))
    dst=out/(name+'.mp4')
    proc=sp.Popen(['ffmpeg','-nostdin','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x768','-r','24','-i','-','-threads','2','-an','-c:v','libx264','-crf','12','-preset','veryfast','-pix_fmt','yuv420p',str(dst)],stdin=sp.PIPE)
    rng=np.random.default_rng(41134)
    # Per-frame photographic anchors in the ungraded 260 x 149 viewing strip.
    pts=[[0,45,127,145,132],[16,50,130,154,134],[32,47,142,168,140],[48,47,148,175,144],[64,40,144,181,148],[80,35,151,192,151],[96,44,149,205,150],[112,80,128,193,129],[128,99,110,165,112],[143,109,98,156,98]]
    pts=np.array(pts)
    active=np.empty((0,10));bank=[];counts=[];stats=[]
    def uni(a,b,k):return rng.uniform(a,b,k)
    if name=='rain':
        k=2400
        rain=np.stack([uni(-12,12,k),uni(-6,6,k),uni(1,30,k)],1)
        rv=np.stack([uni(-.9,.9,k),uni(-9,-6,k),uni(-47,-44,k)],1)
        sizes=uni(.002,.011,k)
    for t in range(n):
        ok,bgr=cap.read();assert ok
        frame=(bgr.astype('f')/255)**2.2
        if name=='wake':
            u1,v1,u2,v2=[np.interp(t,pts[:,0],col)*w/260 for col in pts[:,1:].T]
            z0=1.72*f/(u2-u1)
            clock=np.interp(t,[0,79,81,142],[220.47,223.42,231.02,233.04])
            road=km(clock)
            delta=(1/24)/float(np.interp(t,[0,80,82,143],[80/71,80/71,62/49,62/49]))
            if len(active):
                active[:,:3]+=active[:,3:6]*delta
                active[:,3]*=.956;active[:,4]-=9.81*delta
                active[:,5]=active[:,5]*.90-road*.063
                active[:,6]+=delta
                active=active[(active[:,6]<.31)&(active[:,2]>.46)]
            for side,(u,b) in enumerate(((u1,v1),(u2,v2))):
                k=21
                x=(u-cx)*z0/f;y=-(b-cy)*z0/f
                new=np.stack([x+uni(-.085,.085,k),y+uni(.01,.09,k),z0+uni(-.05,.01,k),uni(-1.8,1.8,k)+(side*2-1)*.54,
                    uni(.3,4.4,k),-road*uni(.17,.54,k),uni(.0,.022,k),uni(.002,.012,k),uni(.048,.40,k),uni(.15,1,k)],1)
                active=np.vstack((active,new))
            s=active[:,6]
            radius=active[:,7]*(1+s*6)
            color=active[:,9,None]*np.array([[.63,.81,1.2]])
            count=project(frame,active[:,:3],active[:,3:6],radius,color,active[:,8]*np.exp(-s*7.8),1/120)
        elif name=='rain':
            rain+=rv/24
            rain[:,2]=.9+(rain[:,2]-.9)%29.1
            rain[:,1]=(rain[:,1]+6)%12-6
            # Clip the driving rain to the windshield above the dashboard, feather wiper silhouettes.
            clear=frame.copy()
            count=project(frame,rain,rv,sizes,np.tile([[.79,.65,.56]],(k,1)),np.full(k,.15),1/135)
            mask=np.clip((np.interp(t,[0,78,108,157],[502,510,550,540])-np.arange(h,dtype='f'))/50,0,1)[:,None]
            mask=mask*np.clip((bgr[:,:,1].astype('f')-16)/39,0,1)
            frame=clear+mask[:,:,None]*(frame-clear)
        elif name=='strike':
            # A short metal contact. A burst launches into the wake. Gravity and drag persist after contact.
            dt=1/42
            if len(active):
                active[:,:3]+=active[:,3:6]*dt
                active[:,4]-=9.81*dt;active[:,3:6]*=.93;active[:,6]+=dt
                active=active[(active[:,6]<.29)&(active[:,2]>.55)]
            if 56<=t<73 and t%4!=2:
                k=int(rng.integers(3,12))
                origin=np.array([-.292+.0016*(t-56),-.068,2.1])
                ray=km(172)
                new=np.stack([uni(-.04,.04,k),uni(-.06,.06,k),uni(-.04,.04,k),uni(-3,3,k),uni(-1.5,4.5,k),-ray*uni(.065,.33,k),uni(.0,.026,k),uni(.0011,.004,k),uni(.26,.92,k),uni(.64,1,k)],1)
                new[:,:3]+=origin
                active=np.vstack((active,new))
            s=active[:,6]
            col=np.array([[.13,1.55,6.6]])*active[:,9,None]
            count=project(frame,active[:,:3],active[:,3:6],active[:,7],col,active[:,8]*np.exp(-s*10),1/130)
            if len(active):
                count+=project(frame,active[:,:3],active[:,3:6],active[:,7]*6,col,active[:,8]*np.exp(-s*15)*.054,1/116)
        counts.append(count)
        rgb=np.uint8((np.minimum(frame,1)**(1/2.2))*255+.5)
        if t in (16,56,59,66,72,86):
            changed=np.abs(rgb.astype('int16')-bgr)
            stats.append([t,round(float(changed.mean()),4),int((changed.max(2)>5).sum())])
            bank.append(np.concatenate([cv2.resize(x,(322,184),interpolation=3) for x in (bgr,rgb,np.uint8((changed*5).clip(0,255)))],axis=1))
        proc.stdin.write(rgb.tobytes())
    cap.release();proc.stdin.close();assert proc.wait()==0
    cv2.imwrite(str(base/'shots'/(name+'-ab.jpg')),np.vstack(bank))
    rec=dict(source=str(src.relative_to(repo)),input_sha256=sha(src),rendered_sha256=sha(dst),frames=n,visible_splats=counts,
             seed=41134,camera_focal_px=f,probes_frame_mad_pixels=stats,procedure='project 3D Gaussians with an exposure covariance, back to front, linear light')
    (base/'logs'/(name+'-optics.json')).write_text(json.dumps(rec,indent=2)+'\n')
    print(name,n,sum(counts),stats)
if __name__=='__main__':
    for name in sys.argv[1:]:
        source={'rain':base/'outputs/takes/rail.mp4','wake':base.parent/'2026-12-15-redline/outputs/takes/55-backlight.mp4','strike':base/'outputs/takes/gouge.mp4'}[name]
        draw(source,name)
