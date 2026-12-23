"""Same exposure and same projection for both finishes. G transports the dent.
H additionally exposes debris from the projected rail over consecutive frames."""
from pathlib import Path
import cv2 as cv,numpy as np,sys,json
from support import D,camera
import panel,contact,depth,subprocess as sp
cv.setNumThreads(1)
def damage(fr):
    init=panel.corners.copy()
    # Trade off a rigid similarity prior against actual foreshortening.
    raw=(init-panel.regularize(init,1)*.77)/.23
    panel.corners=panel.regularize(raw,.81)
    try:return panel.prep(fr,.97,8)
    finally:panel.corners=init
def sparks(i,f):
    # Parametric projection. A particle survives at most 3 shutter intervals.
    s,_,_,_,force=contact.track(i)
    if not np.any(force>=500):return f
    vel=camera[i]['body_mps']/14
    x,y=contact.anchor(i)
    light=np.zeros((244,820,3),'f')
    l,t=int(x)-545,int(y)-121
    for age in range(min(i-38,3)):
        k=i-age
        rng=np.random.default_rng(8107+k)
        scale,_,_,_,loads=contact.track(k)
        origin=contact.source(k,scale)-contact.anchor(k)
        for j,(p,load) in enumerate(zip(origin,loads)):
            if load<500:continue
            weight=(1-np.exp(-load/8600))*[.82,1.,.31,.33][j]
            count=rng.poisson(22*weight)
            for _ in range(count):
                v=rng.uniform(22,113)
                duration=rng.uniform(.75,2.85)
                a=age+rng.random()
                slope=rng.normal((y-197)/(1450-x),.116)
                leap=rng.uniform(1,23)
                power=rng.uniform(.44,1.37)
                if a>=duration:continue
                def point(dt):
                    dist=v*dt*vel*s
                    height=4*leap*(dt/duration)*(1-dt/duration)
                    return round(x-l+p[0]-dist),round(y-t+p[1]+dist*slope-height*s)
                intensity=(1-a/duration)**1.44*power*.74
                c=(np.array([67,182,255])*intensity).tolist()
                cv.line(light,point(a),point(min(a+.155,duration)),c,1,cv.LINE_AA)
    glow=cv.GaussianBlur(light,(5,5),.55)+cv.GaussianBlur(light,(15,15),2.7)*1.9
    out=f.copy()
    patch=out[t:min(624,t+244),l:l+820]
    patch[:]=np.clip(patch+glow[:patch.shape[0],:patch.shape[1]],0,255)
    return out
def shade(i,f):
    # Draw a narrow occlusion at the bottom of the receding vault once it
    # clears the near tyre. Also attenuate a diffuse reflected band on the road.
    if i<60:return f
    l,t,r,b,wx,wy,fx,fy,*_=depth.controls(i)
    z=1-.395*depth.ease((i-34)/37)
    left=1370+(l-1370)*z
    bottom=169+(b-169)*z
    w=(r-l)*z
    y,x=np.mgrid[180:295,880:1280].astype('f')
    u=(x-left)/w;v=y-bottom+5*z*u
    visible=depth.ease((x-fx-39)/19)*depth.ease((i-60)/10)
    profile=depth.ease((u+.07)/.16)*depth.ease((1.07-u)/.19)
    dark=.39*np.exp(-((v-.1)/2.6)**2)+.14*np.exp(-((v-4)/10)**2)
    a=f.copy();patch=a[180:295,880:1280]
    patch[:]=np.clip(patch*(1-visible*profile*dark)[:,:,None],0,255)
    return a
def build(path,src):
    path.mkdir(exist_ok=True,parents=True)
    v=cv.VideoCapture(str(D/'outputs'/(src+'.mp4')))
    frames=[v.read()[1] for i in range(44)]
    changed=damage(frames)
    procs=[sp.Popen(['ffmpeg','-nostdin','-loglevel','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-c:v','libx264','-qp','12','-threads','2','-preset','fast','-pix_fmt','yuv420p','-force_key_frames','expr:eq(n,39)','-movflags','+faststart',str(path/(n+'.mp4'))],stdin=sp.PIPE) for n in ('skin','fleck')]
    for i in range(96):
        f=changed.get(i,frames[i]) if i<44 else v.read()[1]
        f=shade(i,f)
        procs[0].stdin.write(f.tobytes())
        procs[1].stdin.write((sparks(i,f) if i>=39 else f).tobytes())
    v.release()
    for proc in procs:proc.stdin.close();assert proc.wait()==0
if __name__=='__main__':build(Path(sys.argv[2]) if len(sys.argv)>2 else D/'outputs',sys.argv[1])
