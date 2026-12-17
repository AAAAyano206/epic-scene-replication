"""One port, one solver timeline. Render all correspondence buffers prior to temporal reconstruction."""
from pathlib import Path
import numpy as np,moderngl as gl,cv2 as cv,math,json,os,sys,time,argparse
from negative import ROOT,N,offset,Temporal,filmout
from harbour import Geometry,build
from chassis import drivetrain,trim_interior,driver_details
from laminate import attach
from controls import register,wheel_role,turn
from optic import track
from wake import Wake
from lens import Lens
from seating import conform
from coachwork import panels,accessories
from district import District
from metal import Metal,patch_vertex,patch_fragment
from occupant import shader_source,blend,vertex_array,matrix_bytes
from finish import albedo,tracks
sys.path.insert(0,str(ROOT/"structure"))
from glass import Glass
sys.path.insert(0,str(ROOT/'cabin'))
from interior import build as cabin
from math import cos,sin
HERE=Path(__file__).resolve().parent
M=np.eye(4)
road=dict(left=-8.24,right=4.57,ramp=(-6.33,-4.44,227.1,232.5),height=.90,fork=172.,ease=36.,slope=.214)
def transform(p,r):
    a=np.eye(4);a[:3,:3]=r;a[:3,3]=p
    return a
def wheel(m,i,j,k,fixed=False):
    c=m['wheel_centres'][i,j,k]
    a=m['steering'][i,j,k]
    b=-float(m['wheel_phase'][i,j,k]) if not fixed else 0.
    z=np.array([[cos(a),-sin(a),0.],[sin(a),cos(a),0.],[0.,0.,1.]])
    x=np.array([[1.,0.,0.],[0.,cos(b),-sin(b)],[0.,sin(b),cos(b)]])
    r=m['rot'][i,j] @ z @ x
    rx,rr,y0,y1=road['ramp']
    rad=m['tyre_radius'][j]
    height=0.
    n=np.array([0.,0.,1.])
    if j==0 and rx<c[0]<rr and y0<c[1]<y1:
        q=np.clip((c[1]-y0)/(y1-y0),0,1)
        l=np.clip((rr-c[0])/.72,0.,1.)
        height=road['height']*q*q*(3-2*q)*l*l*(3-2*l)
        n[0]=road['height']*q*q*(3-2*q)*6*l*(1.-l)/.72
        n[1]=-road['height']*6*q*(1.-q)*l*l*(3-2*l)/(y1-y0)
        n/=np.linalg.norm(n)
    # tyre-only deflection. Suspension travel is excluded from contact patch flattening.
    if c[2]-height-rad<.055 and r[2,0]**2<.43:
        compression=np.clip(m['wheel_compression'][i,j,k],0.,.072)
        c=c.astype(float).copy()
        c[2]=max(height+rad-.052,min(c[2],height+rad-.012-.43*compression))
    return transform(c,r),(*n,n @ [c[0],c[1],height])
def load(path):
    with np.load(path,allow_pickle=False) as z:return {k:z[k]for k in z.files}
class Scene:
    def __init__(self,size,materials,witness=False,window=False):
        self.ctx=g=gl.create_standalone_context(require=330,**({'backend':'egl','device_index':0} if sys.platform=='linux' else {}))
        print('Renderer',g.info['GL_RENDERER'],flush=True)
        self.size=size;self.tex=[]
        self.m=load(ROOT/'physics/motion.npz')
        self.cam=track(self.m,witness)
        self.glass=Glass(ROOT)
        self.dm=self.glass._data
        self.fold=conform(self.m,self.dm)
        # The combined safety-glass slab rides the deformed body at all eight corners.
        from seating import sample
        sheet=self.dm['laminated_vertices_world']
        points=(sheet[0].reshape(-1,3)-self.m['pos'][0,0]) @ self.m['rot'][0,0]
        ids,weights=sample(points)
        deformed=points[None]+(self.dm['cage_displacement_local'][:,ids]*weights[None,:,:,None]).sum(2)
        sheet[:]=(deformed @ self.m['rot'][:,0].transpose(0,2,1)+self.m['pos'][:,None,0]).reshape(sheet.shape)
        attach(self.dm)
        self.dm['component_vertices_world']=load(ROOT/'scene/landing.npz')['vertices']
        fs=patch_fragment((HERE/'port.frag').read_text())
        window=True
        self.window=window
        if window:
            fs=fs.replace('uniform vec3 eye;','uniform vec3 eye;\nuniform sampler2D substrate;')
            fs=fs.replace('if(role==34)',(HERE/'optical.glsl').read_text()+'\nif(role==34)')
        self.program=p=g.program(vertex_shader=shader_source(patch_vertex((HERE/'port.vert').read_text())),fragment_shader=fs)
        self.metal=Metal(ROOT,p)
        def bind(key,t):
            t.use(len(self.tex));p[key].value=len(self.tex);self.tex.append(t);return t
        def tex2(name,path,wrap=True):
            im=cv.imread(str(path))
            assert im is not None,path
            tex=g.texture((im.shape[1],im.shape[0]),3,cv.cvtColor(im,cv.COLOR_BGR2RGB).data,alignment=1)
            tex.build_mipmaps();tex.repeat_x=tex.repeat_y=wrap;tex.anisotropy=4.
            bind(name,tex)
        for k in ['diff','disp','rough']:tex2(k,materials/('aerial_asphalt_01_'+k+'_2k.jpg'))
        for k,name in zip('ABC',['quay','estuary','dock']):tex2('pan'+k,ROOT/'art'/(name+'.png'),False)
        tex2('harborLight',materials/'docklands.jpg')
        self.district=None
        if (ROOT/'city/district.npz').exists() and os.getenv('NO_DISTRICT')!='1':
            self.district=District(g,ROOT/'city/district.npz',size)
        bind('district',self.district.c if self.district else g.texture((1,1),4,bytes(4)))
        bind('rangeZ',self.district.z if self.district else g.texture((1,1),1,bytes(1)))
        rubber=bind('trace',g.texture((1024,4096),1,tracks(self.m).tobytes(),dtype='f4'))
        rubber.filter=(gl.NEAREST,gl.NEAREST)
        rubber.repeat_x=rubber.repeat_y=False
        self.cages=[]
        for k in ['cage','oldCage']:
            tex=g.texture3d((5,9,5),3,bytes(225*3*4),dtype='f4')
            tex.repeat_x=tex.repeat_y=tex.repeat_z=False
            tex.filter=(gl.LINEAR,gl.LINEAR)
            self.cages.append(bind(k,tex))
        dims=(size[0]//2,size[1]//2)
        self.refl=bind('reflection',g.texture(dims,4,dtype='f2'))
        self.refl.repeat_x=self.refl.repeat_y=False
        self.black=g.texture((1,1),4,data=bytes(4))
        self.pool=g.framebuffer([self.refl],g.depth_renderbuffer(dims))
        self.color=g.texture(size,4,dtype='f2');self.depth=g.depth_texture(size)
        self.mv=g.texture(size,2,dtype='f2')
        self.negative=g.framebuffer([self.color,self.mv],self.depth)
        if self.window:
            self.substrate=g.texture(size,4,dtype='f2')
            self.substrate.repeat_x=self.substrate.repeat_y=False
            self.substrate.use(14);p['substrate'].value=14
            self.front=g.framebuffer([self.color])
            self.back=g.framebuffer([self.substrate])
        self.wake=Wake(g,g.framebuffer([self.color],self.depth),self.m)
        self.lens=Lens(g,size,self.color,self.depth)
        self.bridge=self.mesh(*build(road))
        bg=Geometry();bg.box((0.,0.,0.),(3100.,3100.,3100.),(.66,.71,.74),30)
        self.dome=self.mesh(*bg.finish())
        from refine import refine
        self.cars=[]
        for name in ('black-suv','yellow-supercar','ice-blue-sports'):
            source=ROOT/'asset/outputs'/name
            info=json.loads((source/'manifest.json').read_text())
            data=load(source/'render-mesh.npz')
            ids=np.zeros(len(data['position']),'i')
            centers=info['target']['wheel_centers']
            for part in info['mesh']['parts']:
                if name=='black-suv' and part['name'].startswith('body_side_step_'):
                    # The new channel sits between the tyres, centred on the structural mount.
                    off=part['vertex_start']
                    v=data['position'][off:off+part['vertex_count']]
                    v[:,1]=(v[:,1]+.24)*(.89775/1.10)+.05
                    v[:,2]+=.06
                    v[:,0]+=np.sign(v[:,0])*.025
                    data['surface_id'][off:off+part['vertex_count']]=12
                if part['name'].startswith('trim_front_'):
                    off=part['vertex_start']
                    data['surface_id'][off:off+part['vertex_count']]=10
                if name=='black-suv' and part['name'].startswith('stripe_'):
                    off=part['vertex_start']
                    v=data['position'][off:off+part['vertex_count']]
                    v[:,0]=np.sign(v[:,0])*(.15+(np.abs(v[:,0])-.145)*1.8)
                label=part['wheel']
                if not label:continue
                k=['fl','fr','rl','rr'].index(label)
                off=part['vertex_start']
                sl=slice(off,off+part['vertex_count'])
                data['position'][sl]-=np.array(centers[label])
                ids[sl]=k+1+(4 if 'caliper' in part['name'].lower() else 0)
            bundle=np.column_stack((data['position'],data['normal'],albedo(source,data),data['surface_id'])).astype('f')
            if name=='black-suv':
                parts=[x['id'] for x in info['mesh']['parts'] if x['name'].startswith(('glass_side_front_','glass_side_rear_','glass_rear_window','glass_windshield'))]
                assert len(parts)==6
                replaced=(data['surface_id']==2)&np.isin(data['part_id'],parts)
                assert replaced.sum()>0 and (replaced.sum()%3)==0
                obsolete=[x['id'] for x in info['mesh']['parts'] if x['name'] in ('interior','steering_wheel_mesh') or x['name'].startswith(('underbody_', 'metal_exhaust_', 'metal_wiper_', 'body_mirror_shell_', 'glass_mirror_'))]
                replaced|=np.isin(data['part_id'],obsolete)
                ids=ids[~replaced];bundle=bundle[~replaced]
            self.cars.append([(k,self.mesh(refine(bundle[ids==k]) if k==0 and name=="black-suv" else bundle[ids==k]))for k in np.unique(ids)])

        self.cars[0].append((0,self.mesh(*drivetrain())))
        self.cars[0].append((0,self.mesh(refine(*accessories()))))
        self.occupants=[]
        # The stamped shell and the seat mounts inherit the deforming body.
        frame=load(ROOT/'frame/frame.npz')
        ribs=np.column_stack([frame['position'],frame['normal'],frame['color'],np.full(len(frame['position']),44.)]).astype('f')
        self.cars[0].append((0,self.mesh(refine(ribs))))
        for part,offsets in cabin(ROOT):
            if offsets is None:
                x,ix=trim_interior()
                self.cars[0].append((0,self.mesh(np.vstack((wheel_role(part),x[ix])))))
            else:
                x,ix=driver_details()
                rows,skin,offsets=blend(ROOT,register(part),x[ix])
                self.occupants.append((vertex_array(g,p,rows,skin),offsets))
        self.debris=g.buffer(reserve=310000*10*4)
        self.dvao=self.vao(self.debris,None)
        self.put(inspection=0.,resolution=size,ramp=road['ramp'],slope=road['slope'],lanes=[road[k]for k in ('left','right','fork','ease')],width=.25,radius=.369,car=0,ground=(0.,0.,1.,0.),oldGround=(0.,0.,1.,0.),loose=(0.,)*4,trim=(0.,)*2)
        g.enable(gl.DEPTH_TEST)
    def mesh(self,v,idx=None):
        return self.vao(self.ctx.buffer(v.tobytes()),None if idx is None else self.ctx.buffer(idx.tobytes()))
    def vao(self,v,idx):
        return self.ctx.vertex_array(self.program,[(v,'3f 3f 3f 1f','coord','normal','colour','tag')],index_buffer=idx)
    def put(self,**kwargs):
        p=self.program
        for k,v in kwargs.items():
            if isinstance(v,np.ndarray)and v.shape==(4,4):p[k].write(v.T.astype('f').tobytes())
            elif k in ('centre','axle'):p[k].write(v.astype('f').tobytes())
            elif isinstance(v,(list,tuple,np.ndarray)):p[k].value=tuple(float(x)for x in v)
            else:p[k].value=v
    def damages(self,i):
        dm=self.dm
        if not dm:return 0
        for c,f in zip(self.cages,[i,max(i-1,0)]):c.write(dm['cage_displacement_local'][f].astype('f').tobytes())
        self.put(loose=dm['component_state'][i,:4]-1,trim=dm['component_state'][i,4:]-1)
        panes=self.glass.mesh(i)
        tri=panels(dm,i)
        if len(tri):
            n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            n/=np.maximum(np.linalg.norm(n,axis=1)[:,None],.00001)
            buf=np.ones((len(tri),3,10),'f')
            buf[:,:,:3]=tri;buf[:,:,3:6]=n[:,None];buf[:,:,9]=34
            panes=np.concatenate((panes,buf.reshape(-1,10)))
        # Previous material coordinates for the glass layer travel in the unused colour slot.
        m=self.m;j=max(0,i-1)
        last=(panes[:,:3]-m['pos'][i,0]) @ m['rot'][i,0] @ m['rot'][j,0].T+m['pos'][j,0]
        if getattr(self,'previous',None) is not None and self.previous[0]==j:
            prior=self.previous[1]
            if len(prior)==len(panes):
                ok=(prior[:,9]==panes[:,9]) & (np.linalg.norm(prior[:,:3]-panes[:,:3],axis=1)<.51)
                last[ok]=prior[ok,:3]
        self.previous=(i,panes.copy())
        panes[:,6:9]=last
        self.debris.write(panes.tobytes())
        return len(panes)
    def render(self,i,jit=False):
        g=self.ctx
        self.metal.at(i)
        m=self.m;j=max(0,i-1)
        eye,aim,fov,v=self.cam[i]
        last=self.cam[j];dx,dy=offset(i) if jit else (0.,0.)
        if self.district:self.district.photograph(v,dx,dy)
        whe=m['wheel_centres'][i]
        self.put(jitter=(dx,-dy),vp=v,prev=last[3],eye=eye,lastEye=last[0],clockTime=float(i)*.318,
            centre=m['pos'][i]+m['rot'][i,:,:,2]*np.array([.91,.61,.62])[:,None],axle=whe)
        n=self.damages(i)
        self.put(body=transform(m['pos'][i,0],m['rot'][i,0]),oldBody=transform(m['pos'][j,0],m['rot'][j,0]),
                 column=turn(m['steering'][[i,j],0,0]))
        calls=[]
        for k,car in enumerate(self.cars):
            if np.linalg.norm(m['pos'][i,k]-eye)>207:continue
            for idx,obj in car:
                if idx==0:
                    calls.append((obj,dict(mode=1,car=k,model=transform(m['pos'][i,k],m['rot'][i,k]),lastModel=transform(m['pos'][j,k],m['rot'][j,k]))))
                else:
                    w,plane=wheel(m,i,k,(idx-1)%4,idx>4)
                    w0,old=wheel(m,j,k,(idx-1)%4,idx>4)
                    calls.append((obj,dict(mode=2,car=k,model=w,lastModel=w0,ground=plane,oldGround=old,radius=float(m['tyre_radius'][k]))))
        for obj,offsets in self.occupants:
            w=transform(m['pos'][i,0],m['rot'][i,0])
            old=transform(m['pos'][j,0],m['rot'][j,0])
            self.program['human'].write(matrix_bytes(offsets[i]))
            self.program['oldHuman'].write(matrix_bytes(offsets[j]))
            calls.append((obj,dict(mode=6,car=0,model=w,lastModel=old)))
        for mirror,target in [(True,self.pool),(False,self.negative)]:
            for unit,tex in enumerate(self.tex[:-1]):tex.use(unit)
            (self.black if mirror else self.refl).use(len(self.tex)-1)
            target.use();target.clear(.57,.68,.72,1.,depth=1.)
            self.put(mirror=mirror,mode=3,model=M,lastModel=M)
            self.dome.render()
            self.put(mode=0);self.bridge.render()
            if n and (mirror or not self.window):
                self.put(mode=4)
                self.dvao.render(vertices=n)
            for obj,attrs in calls:
                self.put(**attrs);obj.render()
            if n and self.window and not mirror:
                g.copy_framebuffer(self.back,self.front)
                target.use()
                self.substrate.use(14)
                self.put(mode=4,model=M,lastModel=M)
                self.dvao.render(vertices=n)
        self.wake.run(i,v)
        return self.lens.expose(np.linalg.norm(aim-eye))
def main():
    opt=argparse.ArgumentParser()
    opt.add_argument('--at',nargs='+',type=int)
    opt.add_argument('--destination',type=Path,default=Path('renders'))
    opt.add_argument('--materials',type=Path,default=ROOT/'assets')
    opt.add_argument('--witness',action='store_true')
    opt.add_argument('--width',type=int,default=1280)
    opt.add_argument('--gpu',type=int,default=7)
    opt.add_argument('--length',type=int,default=N)
    opt.add_argument('--test',action='store_true')
    args=opt.parse_args()
    path=args.destination;path.mkdir(exist_ok=True,parents=True)
    size=(args.width,args.width*15//32)
    start=time.time()
    s=Scene(size,args.materials,args.witness)
    if args.at or args.test:
        enc=filmout(path/'test.mp4',*size,24) if args.test else None
        for i in (args.at or range(2,args.length,5)):
            raw=s.render(i).read(components=3,alignment=1)
            rgb=np.frombuffer(raw,'u1').reshape(size[1],size[0],3)[::-1]
            if enc:enc.stdin.write(rgb.tobytes())
            else:cv.imwrite(str(path/f'{i:04}.jpg'),rgb[:,:,::-1],[cv.IMWRITE_JPEG_QUALITY,96])
        if enc:enc.stdin.close();assert enc.wait()==0
    else:
        assert s.dm is not None
        t=Temporal(size,path,args.length,args.gpu)
        try:
            for i in range(args.length):
                s.render(i,True)
                t.send(i,(s.lens.t.read(),s.depth.read(),s.mv.read()))
                if i%100==0:print(i,'elapsed',round(time.time()-start,1),flush=True)
            t.finish()
        finally:t.abort()
    print('elapsed',time.time()-start,flush=True)
if __name__=='__main__':main()
