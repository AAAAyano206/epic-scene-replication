"""Two physical camera tracks. All coordinates in metres, world Y along the approaches."""
from pathlib import Path
import argparse,sys,os,hashlib,json,math,subprocess as sp
import cv2 as cv, numpy as np, moderngl as gl
cv.setNumThreads(1)
home=Path(__file__).resolve().parents[1]
old=home.parent/'2026-12-16-contact'
base=home.parents[1]
scratch=base/'.runtime/apex12'
sys.path.insert(0,str(old/'aerial'))
import camera as legacy
from coachwork import mesh
C=home/'cinema'
W,H=1280,600
N=632
def hashfile(p):
    with p.open('rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
def smooth(t):
    v=np.clip(t,0.,1.)
    return v*v*(3-2*v)
def halton(n,b):
    x=0.
    f=1.
    while n:
        f/=b
        x+=f*(n%b)
        n//=b
    return .5-x
def world(local,c):
    cs,sn=np.cos(c[2]),np.sin(c[2])
    return local @ np.array([[cs,sn,0],[-sn,cs,0],[0,0,1]])+[*c[:2],0.]
def path(v,alt):
    t=np.arange(N)/4.
    mean=v[:,:,:2].mean(1)
    if alt:
        # Looking over the shoulder in the opposite diagonal. No common crop with the aircraft.
        yaw=-.69+.22*smooth(t/74.)-.06*smooth((t-79)/71)
        tilt=.435-.20*smooth((t-4)/18)+.16*smooth((t-45)/100)
        size=10.4-3.17*smooth(t/22.)+3.95*smooth((t-38)/100)
        mean[:,0]-=.12*np.sin(t*.043)
    else:
        yaw=.85-.13*smooth(t/29.)+.152*smooth((t-40.)/78.)
        tilt=.245-.145*smooth(t/19.)+.335*smooth((t-43)/104.)
        size=8.07-2.03*smooth(t/24.)+.90*smooth((t-38)/28.)+3.65*smooth((t-67)/90.)
        mean[:,0]+=.05*np.sin(t*.071)+.053*np.cos(t*.093)
        mean[:,1]+=.25-.265*smooth(t/21.)+.31*smooth((t-65)/65.)
        yaw+=.008*np.sin(t*.047)
    # Frame the actual backs and noses. Prevent breathing by imposing an upper slew rate.
    s,c=np.sin(yaw),np.cos(yaw)
    q=v[:,1,:2]-v[:,0,:2]
    long=np.abs(q[:,1]*c-q[:,0]*s)+4.65*c+2.16*abs(s)
    width=np.abs(q[:,1]*s+q[:,0]*c)+4.64*abs(s)+2.18*c
    target=np.maximum.reduce((size,long*np.cos(tilt)+.55+1.1*np.sin(tilt),(width+1.35)*H/W))
    target=np.array([np.amax(target-.043*np.abs(i-t))for i in t])
    target=cv.GaussianBlur(target[None,:],(93,1),21)[0]
    if alt:
        # The second unit is a close inspection of the interface rather than full-car coverage.
        pre=smooth((t-2)/18.)*(1.-smooth((t-42)/33.))
        target=target*(1.-pre)+pre*2.38
        mean[:,1]+=.135*pre
        mean[:,0]+=.038*pre
        yaw+=.39*pre
        tilt=tilt*(1.-pre)+.095*pre
    return np.c_[mean,yaw,2/target,tilt]
def rails():
    faces=[]
    vertices=[]
    def box(x,y,z,a,b,c,value=1.,light=0.):
        i=len(vertices)
        for j in range(8):
            vertices.append([x+a*((j&1)-.5),y+b*(((j>>1)&1)-.5),z+c*(((j>>2)&1)-.5),value,light,0])
        for j,k,l,m in [(0,1,3,2),(4,5,7,6),(0,1,5,4),(2,3,7,6),(0,2,6,4),(1,3,7,5)]:
            faces.extend([i+j,i+k,i+l,i+j,i+l,i+m])
    for side,mid in [(1,3.63),(-1,-7.93)]:
        box(mid,79,.48,.115,202.,.62,.63)
        box(mid,79,.783,.155,202.,.077,.99)
        box(mid,79,.23,.17,202.,.145,.39)
        for i in range(-4,47):
            y=i*4.20
            box(mid+side*.182,y,.445,.175,.14,.8,.46)
            box(mid-.045*side,y,.811,.191,.119,.072,.78,1. if i%3==0 else 0.)
    return np.asarray(vertices,'f'),np.array(faces,'i')
def create(data,faces,mode,ch=False):
    v=np.c_[data,data[:,:3]].astype('f')
    buf=ctx.buffer(v.tobytes(),dynamic=ch)
    vao=ctx.vertex_array(prog,[(buf,'3f 3f 3f','pos','uv','oldPos')],ctx.buffer(np.array(faces,'i').tobytes()))
    return (mode,vao,buf)
def tires(k):
    radius=[.369,.329][k];arr=[];idx=[]
    for axle in (-1,1):
        for flank in (-1,1):
            for fx,fr in [(-.132,.92),(-.117,.98),(-.094,1.),(.094,1.),(.117,.98),(.132,.92)]:
                start=len(arr)
                for j,a in enumerate(np.linspace(0,np.pi*2,49)):
                    rr=radius*fr
                    arr.append([flank*[.874,.786][k]+fx,axle*[1.44,1.33][k]+rr*np.cos(a),max(0.,radius*.982+rr*np.sin(a)),0,0,.23])
                if fx<.132:
                    for j in range(48):
                        i=start+j
                        idx.extend([i,i+1,i+49,i+49,i+1,i+50])
    return np.array(arr,'f'),np.array(idx,'i')
def init(film):
    global ctx,prog,fbo,textures,objects,parts,clouds
    ctx=gl.create_standalone_context(require=330)
    legacy.ctx=ctx
    prog=ctx.program(vertex_shader=(C/'motion.vert').read_text(),fragment_shader=(C/'material.frag').read_text())
    ctx.enable(gl.DEPTH_TEST)
    fbo=ctx.framebuffer([ctx.renderbuffer((W,H),4),ctx.renderbuffer((W,H),4,dtype='f4')],depth_attachment=ctx.depth_renderbuffer((W,H)))
    rain=np.random.default_rng(9927).integers(0,256,(512,512,3),'uint8')
    textures=[legacy.tex(cv.imread(str(old/'takes/contact.png'))[:,:,::-1],0),legacy.tex(rain,1),legacy.tex(legacy.texture_road(),2)]
    for k,name in enumerate(['material','grain','road']):prog[name].value=k
    prog['exposure'].value=.012
    deck=np.array([[x,y,0,0,0,0] for y in (-1,1)for x in (-1,1)],'f')
    objects=[create(deck,[0,1,2,2,1,3],-1),create(*rails(),6)]
    for k in range(2):
        objects.append(create(*tires(k),k+2))
        body,tris=mesh(k)
        objects.append(create(body,tris,k))
    parts=attachments(film)
    clouds=paint(film)
def impulses(f):
    # Damped spring body roll driven by integrated contact plus lateral load.
    state=np.zeros((N,2))
    vel=np.zeros(2)
    for i in range(1,N):
        force=f[i]['contact']['normal_force_n']
        lat=np.array([sum(v['wheel_lateral_force_n'].values()) for v in f[i]['vehicles'].values()])
        acc=np.array([.64,-.30])*force/[1280,645]+lat*[.00021,.00015]-2*7.60*vel-158*state[i-1]
        vel+=acc/96.
        state[i]=state[i-1]+vel/96.
    return np.clip(state,-.034,.034)
def paint(f):
    # Residual enamel, not sheet metal. Particles enter with tangential body momentum.
    rng=np.random.default_rng(91823)
    chips=[]
    for i,t in enumerate(f):
        r=t['contact']
        if not r['active']:continue
        p=r['geometry']['world_point_m']
        for _ in range(round(r['normal_force_n']/6600)):
            vel=(cars[i+1,:,:2]-cars[i-1,:,:2]).mean(0)*48
            v=np.r_[vel+rng.uniform([-1.65,-4.8],[1.65,-.85]),rng.uniform(.9,3.8)]
            chips.append([i,p['x'],p['y'],rng.uniform(.65,.96),*v,rng.uniform(1.1,3.),rng.uniform(.009,.033),float(rng.random()<.39)])
    p=np.asarray(chips)
    tri=np.arange(3*len(p))
    def geo(i):
        age=np.maximum(0,(i-p[:,0])/96.)
        d=(1.-np.exp(-p[:,7]*age))/p[:,7]
        xyz=p[:,1:4]+p[:,4:7]*d[:,None]
        xyz[:,2]=p[:,3]+p[:,6]*age-4.905*age**2
        xyz[(age<=0)|(xyz[:,2]<0),2]=-2.
        rot=age*21+np.arange(len(p))
        dr=np.c_[np.cos(rot),np.sin(rot),np.sin(1.6*rot)]*p[:,8:9]
        across=np.c_[-dr[:,1],dr[:,0],dr[:,2]*.5]
        return np.stack([xyz-dr,xyz+dr,xyz+across],axis=1).reshape(-1,3)
    return [(create(np.zeros((len(tri),6),'f'),tri,7,True),geo,np.repeat(np.c_[p[:,9],p[:,9]*0,p[:,9]*0],3,axis=0))]
def shell(trim,k):
    # Build a rounded lamp lens and a clipped arch extrusion inside the six simulated supports.
    # Every point is a convex combination of three moving longitudinal edges.
    weights=[];uv=[];tri=[]
    for i in range(21):
        t=i/20.
        for j in range(32):
            a=2.*np.pi*j/32.
            c,s=np.cos(a),np.sin(a)
            edge=(.13+.87*np.sqrt(max(.0,1.-(2.*t-1.)**6)))*(.85+.13*t)
            if k==0:
                # Cast reflector with a seam, perimeter gasket and an inboard cut-out.
                edge*=1.-.18*np.exp(-((t-.2)/.075)**2)*max(.0,c)
                x=.475*edge*c
                z=.47+.418*edge*s
            else:
                x=(.26+.14*t)*edge*c+.068*np.sin(np.pi*2.*t)
                z=.511+.231*edge*s-.18*np.sin(np.pi*t)
            z=min(.97,max(.01,z))
            x=np.clip(x,-.99*(1.-z),.99*(1.-z))
            bary=np.array([.5*(1.-z-x),.5*(1.-z+x),z])
            weights.append(np.outer(bary,[1.-t,t]).ravel())
            uv.append([t,c,s])
            l=i*32+j
            r=i*32+(j+1)%32
            if i:tri.extend([l-32,r-32,l,l,r-32,r])
            if 0<j<31 and i in (0,20):tri.extend([i*32,l,r])
    verts=np.einsum('ij,tjk->tik',np.array(weights,dtype='f'),trim)
    assert np.min(verts[:,:,2])>-.0001
    return (create(np.zeros((len(uv),6),'f'),tri,8+k,True),verts.__getitem__,np.array(uv,'f'))
def attachments(f):
    # The panel material coordinates stay attached to the same 63 nodes for the whole run.
    objects=[]
    with np.load(home/'physics/deformation-96hz.npz') as track:
        for k,label in enumerate(('black','yellow')):
            local=track[label+'_panel']
            panel=np.stack([world(p,cars[i,k]) for i,p in enumerate(local)])
            tris=track[label+'_panel_triangles'].ravel()
            h=local[0,:,2]
            uv=np.zeros((len(h),3),'f')
            uv[:,0]=(.21+.07*np.sin(h*12.)) if k==0 else .83+.09*np.sin(h*17.)
            objects.append((create(np.zeros((len(h),6),'f'),tris,4+k,True),panel.__getitem__,uv))
            key=label+'_trim'
            if key not in track:
                continue
            trim=track[key]
            assert trim.shape==(N,6,3)
            assert trim[:,:,2].min()>-.005
            objects.append(shell(trim,k))
    return objects
def make(i,rig,aux=False):
    j=max(i-1,0)
    prog['cars'].value=list(map(tuple,cars[i]));prog['oldCars'].value=list(map(tuple,cars[j]))
    for k,n in [('shot',i),('oldShot',j)]:
        prog[k].value=tuple(rig[n,:4])
        prog['tilt' if n==i and k=='shot' else 'oldTilt'].value=rig[n,4]
    for tag,n in [('dent',i),('oldDent',j),('pitch',i),('oldPitch',j)]:
        prog[tag].value=tuple((lean if 'pitch' in tag.lower() else dent)[n])
    prog['phase'].value=tuple(turns[i])
    prog['load'].value=pressure[i]
    prog['clockSec'].value=i/96.
    jitter=(halton(i%32+1,2),halton(i%32+1,3)) if aux else (0.,0.)
    prog['sub'].value=jitter
    fbo.use();ctx.clear(.108,.13,.14)
    for m,vao,vbo in objects:
        prog['mode'].value=m;vao.render()
    for (m,vao,vbo),geo,uv in parts+clouds:
        vbo.write(np.c_[geo(i),uv,geo(j)].astype('f').tobytes())
        prog['mode'].value=m;vao.render()
    image=np.frombuffer(fbo.read(components=3,alignment=1),np.uint8).reshape(H,W,3)[::-1,:,::-1].copy()
    if not aux:return image
    g=np.frombuffer(fbo.read(attachment=1,components=4,dtype='f4'),np.float32).reshape(H,W,4)[::-1,:,:3].copy()
    if not i:g[:,:,:2]=0
    assert np.isfinite(g).all() and g[:,:,2].min()>.01 and g[:,:,2].max()<1,(i,g[:,:,2].min(),g[:,:,2].max())
    cap=np.abs(g[:,:,:2]).max()
    packed=np.empty_like(g,dtype=np.uint16)
    packed[:,:,:2]=np.clip(np.rint(g[:,:,:2]*64+32768),0,65535)
    packed[:,:,2]=np.rint(g[:,:,2]*65535)
    return image,packed,jitter,float(cap)
def read():
    global film,cars,dent,pressure,lean,turns
    path=home/'physics/shot-087-96hz.json'
    film=json.loads(path.read_text())['frames']
    assert len(film)==632 and abs(film[-1]['time_s']-631/96)<1e-7
    cars=np.array([[[s['position_m']['x'],s['position_m']['y'],s['yaw_rad']] for s in row['vehicles'].values()]for row in film])
    steps=np.r_[np.zeros((1,2)),np.linalg.norm(np.diff(cars[:,:,:2],axis=0),axis=2)]
    turns=np.cumsum(steps/np.array([.369,.329]),axis=0)
    lean=impulses(film)
    fields=[r['contact']for r in film]
    dent=np.array([[f['permanent_crush_m'][k]+scale*f['elastic_crush_m'] for k,scale in [('black_suv',.4),('yellow_sports_car',.6)]] for f in fields])
    pressure=np.array([min(1,r['normal_force_n']/17000) for r in fields])
    init(film)
if __name__=='__main__':
    read()
    if sys.argv[1]=='proof':
        for counter in (0,1):
            rig=path(cars,counter)
            for i in (0,75,96,112,127,147,180,288,456,631):
                img=make(i,rig)
                cv.imwrite(str(scratch/f'cam{counter}-{i:03}.jpg'),img,[1,96])
    if sys.argv[1]=='track':
        rig=path(cars,False)
        dest=scratch/'plate'
        dest.mkdir(parents=True,exist_ok=True)
        table=[];lines=[]
        for i in range(N):
            im,aux,sub,cap=make(i,rig,True)
            for ext,m in [('.png',im),('.aux.png',aux)]:
                assert cv.imwrite(str(dest/f'{i:03}{ext}'),m,[16,2,17,0])
            table.append(dict(id=i,time_s=i/96,shot=rig[i].tolist(),max_motion=cap,leans=lean[i].tolist(),radians=turns[i].tolist()))
            lines.append(f'{i:03} {sub[0]:.9f} {sub[1]:.9f} {int(i==0)}\n')
            if i%64==0:print(i,cap,flush=True)
        (dest/'frames.txt').write_text(''.join(lines))
        (home/'screen/frames.txt').write_text(''.join(lines))
        (C/'camera.json').write_text(json.dumps(table,indent=1)+'\n')
    if sys.argv[1]=='witness':
        rig=path(cars,True)
        args=['ffmpeg','-v','error','-nostdin','-y','-f','rawvideo','-pix_fmt','bgr24','-s',f'{W}x{H}','-r','24','-i','-','-an','-c:v','libx264','-preset','veryfast','-threads','2','-crf','14','-pix_fmt','yuv420p','-movflags','+faststart',C/'witness.mp4']
        with sp.Popen(args,stdin=sp.PIPE) as writer:
            for i in range(N):writer.stdin.write(make(i,rig).data)
            writer.stdin.close();assert writer.wait()==0
        (C/'witness.json').write_text(json.dumps(rig.tolist(),indent=1)+'\n')
