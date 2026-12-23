"""Unified geometry, depth, ground shadow and photo negative. No old collision imagery."""
import sys,subprocess as sp,json,time,hashlib,os
from pathlib import Path
import moderngl as gl,cv2 as cv,numpy as np
import lens,body,props
from props import a,D,pose
import boom
boom.install()
P=D/'programs';O=D/'outputs';E=D/'evidence'
H,W=624,1344
cv.setNumThreads(1)
class Scene:
 def __init__(self,variant,grade=None):
    self.variant=variant;self.grade=grade
    self.dolly=variant in ('relit','natural','support')
    if self.dolly:
        import dolly
        dolly.setup()
    self.b=body.load_body();self.particles=props.sparks()
    self.support=None
    if variant=='support':
        from surface import Support
        self.support=Support(self.b)
    self.ctx=g=gl.create_standalone_context(require=330)
    self.shader=s=g.program(vertex_shader=(P/'scene.vert').read_text(),fragment_shader=(P/'scene.frag').read_text())
    self.env=g.texture((W,H),3);self.env.use(0);s['env']=0
    marks=np.zeros((384,768),'u1');marks[:119]=255
    cv.rectangle(marks,(4,4),(763,115),38,9)
    for i,caption in enumerate(['6X - 207','P O L I C E','BR-3496']):
        (ww,hh),_=cv.getTextSize(caption,cv.FONT_HERSHEY_DUPLEX,3.4,7)
        cv.putText(marks,caption,((768-ww)//2,96+i*123),cv.FONT_HERSHEY_DUPLEX,3.4,0 if not i else 255,7,cv.LINE_AA)
    self.stamp=g.texture((768,384),1,marks.tobytes());self.stamp.build_mipmaps();self.stamp.use(1);s['mark']=1
    self.fb=g.framebuffer([g.texture((W,H),4) for i in range(2)],g.depth_renderbuffer((W,H)))
    self.fb.use();g.enable(gl.DEPTH_TEST)
    self.mem={}
    self.update(8,*props.cradle());self.update(2,*props.safe());self.update(5,*props.kerb())
    self.cached_plate=-1
    self.car(0,True)
 def update(self,key,verts,inds):
    v=np.ascontiguousarray(verts,dtype='f');g=self.ctx
    if key in self.mem and len(v)==self.mem[key][3]:
        self.mem[key][0].write(v);return
    if key in self.mem:
        for b in self.mem[key][:3]:b.release()
    vb=g.buffer(v);ib=g.buffer(np.ascontiguousarray(inds,dtype='u4'))
    self.mem[key]=(vb,ib,g.vertex_array(self.shader,[(vb,'3f 3f 3f 4f','xyz','normal','color','surface')],ib),len(v))
 def car(self,t,tow=False):
    s=a[t]
    m=body.deform_tick(self.b,a,t,damage=self.variant!='rigid' and not tow,coupled=self.variant in ('nested','relit','natural','support'))
    if tow:m=body.repaint(m,(.032,.043,.067))
    else:
        m=body.repaint(m,(.019,.024,.028))
        m=body.repaint(m,(.65,.675,.66),{n for n in m['part_names'] if n.startswith('door_')})
    color=m['linear_rgba'][:,:3].copy()
    gls=m['glass'].astype('f').copy()
    r,xyz=pose(s)
    if self.support and not tow:self.support.resolve(m,r,xyz,t)
    v=m['position_local']
    n=m['normal']@r
    lamps=np.isin(m['part'],[j for j,x in enumerate(m['part_names']) if x.startswith('taillamp')])
    color[lamps]=[.26,.008,.003];gls[lamps]=0.
    if not tow:
        gls[np.isin(m['part'],[m['part_names'].index(x) for x in ('door_FL_body','door_RL_body')]) & m['paint']]=-1.
        gls[np.isin(m['part'],[i for i,x in enumerate(m['part_names']) if x.startswith('wheel_')])]=-2.
    if not tow:
        side=(abs(v[:,0])>.89)&(abs(v[:,1])<1.37)&(v[:,2]<.15)&(v[:,2]>.075)&m['paint']
        color[side]=[.021,.049,.098]
    vertices=np.column_stack([v,n,color,m['roughness'],m['metallic'],gls,np.zeros(len(v),'f')]).astype('f')
    self.update(3 if tow else 1,vertices,m['index'])
    if not tow:
        q=props.Solid()
        mount=.705-float(max(s.d0,s.d1,s.d2,s.d3))
        q.box([0,.013,mount],[1.07,.21,.038],(.012,.015,.018))
        for sign in (-1,1):
            q.box([sign*.286,.013,mount+.038],[.455,.172,.053],(.25,.004,.008) if sign==1 else (.009,.04,.27))
        vals,idx=q.pack()
        vals[36:72,-1]=-.93 if (t//12)%2 else -.12
        vals[72:,-1]=.13 if (t//12)%2 else .96
        if self.support:self.support.beacon(vals,r,xyz)
        self.update(7,vals,idx)
 def assemble(self,t):
    s=a[t];self.car(t)
    self.update(6,*props.cables(t));self.car(t,True)
    I=np.eye(3,dtype='f')
    objects=[(1,1,*pose(s)),(7,1,*pose(s)),(8,1,*pose(s)),(2,2,*pose(s,True)),(5,5,I,np.zeros(3)),(6,6,I,np.zeros(3))]
    for j in range(2):
        objects.append((3,3+j,I,[s['tx'+str(j)],s['ty'+str(j)],.764]))
    return objects
 def draw(self,objects,mode):
    s=self.shader;self.fb.clear();s['pass']=mode
    for key,tag,r,v in objects:
        s['R'].write(np.ascontiguousarray(r.T,dtype='f'));s['T'].value=tuple(v);s['tag']=tag
        self.mem[key][2].render()
    def get(channel):return np.frombuffer(self.fb.read(components=4,attachment=channel),np.uint8).reshape(H,W,4)
    if mode==0:return get(0),get(1)
    return get(0)
 def frame(self,t):
    frame=t//5
    if self.cached_plate!=frame or self.dolly:
        self.bg=lens.plate(frame,t if self.dolly else None);self.cached_plate=frame
        self.env.write(np.ascontiguousarray(self.bg[:,:,::-1]));self.env.build_mipmaps();self.env.use(0)
    objects=self.assemble(t)
    k,r,tr,eye=lens.sample(t);s=self.shader
    s['seconds'].value=t/120.;s['camera'].write(np.ascontiguousarray(r.T,dtype='f'));s['eye'].value=tuple(eye)
    s['K'].value=(2*k[0,0]/W,2*k[1,1]/H,2*k[0,2]/W-1,2*k[1,2]/H-1)
    params=np.tile(np.float32([1.,1.,1.,0.]),(12,1)) if self.grade is None else self.grade[t]
    s['neural'].write(params.astype('f').tobytes())
    im,seg=self.draw(objects,0)
    mirror=self.draw(objects,1)
    shade=self.draw(objects,2)
    # Ground illumination and reflected geometry are evaluated before the nearest opaque surfaces.
    reflect=cv.GaussianBlur(mirror,(5,33),1.4,sigmaY=8.)
    sh=cv.GaussianBlur(shade[:,:,3],(49,29),11.,sigmaY=6.8).astype('f')/255.
    land=self.bg.astype('f')*(1-.43*sh[:,:,None])
    beta=reflect[:,:,3:4].astype('f')/255.
    land=land*(1.-.37*beta)+.37*reflect[:,:,2::-1]
    pix=np.where(im[:,:,3:4]>0,im[:,:,2::-1],land)
    self.emit(t,pix,r,eye,k,seg)
    pic=cv.GaussianBlur(np.clip(pix,0,255).astype('u1'),(3,3),.73)
    return pic,seg
 def emit(self,t,pic,r,eye,k,seg):
    x,y,lum=props.trails(t,self.particles)
    if not len(x):return
    def screen(pts):
        q=(pts-eye)@r.T
        c=q@k.T
        return c[:,:2]/np.maximum(c[:,2:],.1),np.linalg.norm(q,axis=1)
    pts,z=screen(x);ends,_=screen(y)
    plane=np.zeros((H,W,3),'f')
    for j,pt in enumerate(pts):
        u,v=np.round(pt).astype(int)
        if not (1<u<W-2 and 1<v<H-2):continue
        d=seg[v,u,2]*65./255.
        if seg[v,u,3] and z[j]>d+.135:continue
        last=tuple(np.round(ends[j]).astype(int))
        if self.dolly:
            # Reject individual occluded samples on long streaks.
            for u2,v2 in np.rint(np.linspace(pt,ends[j],8)).astype(int):
                if 0<=u2<W and 0<=v2<H and (not seg[v2,u2,3] or z[j]<=seg[v2,u2,2]*65./255.+.135):
                    plane[v2,u2]=np.maximum(plane[v2,u2],np.array([210,740,1540])*lum[j])
            continue
        cv.line(plane,(u,v),last,tuple([float(lum[j]*c*(2.7 if self.dolly else 1.)) for c in (109,345,510)]),1)
    pic+=cv.GaussianBlur(plane,(3,3),.62)+cv.GaussianBlur(plane,(13,13),2.6)*1.4
def encoder(p,rate):
    return sp.Popen(['ffmpeg','-v','error','-nostdin','-y','-threads','2','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r',str(rate),'-i','-','-c:v','libx264','-crf','14','-preset','veryfast','-threads','3','-pix_fmt','yuv420p','-movflags','+faststart',str(p)],stdin=sp.PIPE)
def run(name,rate,stage,output_name=None):
    start=time.monotonic();g=Scene(name,np.load(os.environ.get('REBAR_LIGHT',E/'light.npy')) if name in ('relit','support') else None)
    name=output_name or name
    root=Path(stage);root.mkdir(exist_ok=True,parents=True)
    frames=[0,60,124,157,181,198,215,245,309,385,475] if rate==0 else range(0,480,120//rate)
    if rate:out=encoder(root/(name+'.mp4'),rate)
    for t in frames:
        pic,seg=g.frame(t)
        if rate:out.stdin.write(pic.tobytes())
        if rate==0 or t in (0,60,120,155,185,200,240,245,300,375,475):
            cv.imwrite(str(root/(name+f'-{t:03}.jpg')),pic)
        if rate and t%5==0:cv.imwrite(str(root/(name+f'-{t//5:03}.png')),seg)
        if t%50==0:print(name,t,round(time.monotonic()-start,1),flush=True)
    if rate:out.stdin.close();assert out.wait()==0
    if g.support:
        np.savetxt(root/'clearance.csv',g.support.audit,fmt='%.9g',delimiter=',',comments='',header='tick,min_z_before,min_z_after,max_right_yield,count_yield,wheel_clearance_needed,lamp_yield,lamp_min_z')
    print('seconds',time.monotonic()-start)
if __name__=='__main__':run(sys.argv[1],int(sys.argv[2]),sys.argv[3])
