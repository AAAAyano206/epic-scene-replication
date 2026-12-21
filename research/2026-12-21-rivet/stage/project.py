from scenery import *
import debris
import moderngl as gl,sys,time,os,math,subprocess as sp
import fixtures
from blocks import block,traffic
from route import HIT,road
sys.path.insert(0,str(D/'fleet'))
cv.setNumThreads(1)
def unit(t):return t/max(1e-8,np.linalg.norm(t))
def camera(eye,aim,lens,ratio):
 f=unit(aim-eye);u=unit(np.cross(f,[0,0,1]));v=np.cross(u,f)
 view=np.eye(4);view[:3,:3]=[u,v,-f];view[:3,3]=-view[:3,:3] @ eye
 z=2*lens/36.
 proj=np.array([[z,0,0,0],[0,z*ratio,0,0],[0,0,-1.0008,-.20008],[0,0,-1,0]])
 return proj @ view
def mat(p,name,val):
 if name in p:p[name].write(np.ascontiguousarray(val.T,'f').tobytes())
def param(p,name,val):
 if name in p:p[name].value=val
def car(key):
 if key=='police' and os.getenv('TAURUS'):
  sys.path.insert(0,str(D/'taurus'))
  from trim import vehicle
  return vehicle(Q)
 f=Q/'assets'/(key+'.npz')
 if not f.exists():
  raise FileNotFoundError(f)
 src=np.load(f);coords=src['vertices'];ty=src['wheel'].reshape(-1).astype(int)
 channels=src['centers'][ty].copy()
 if key=='police':
  from contact_deformation import load_or_build
  dents=np.load(Q/'contact.npz')['channels']
  channels[ty==0]=dents[ty==0]
 frames=np.load(Q/'structure.npz')['channels'] if key=='police' else np.zeros((len(ty),4),dtype='f')
 data=np.column_stack([coords,src['normals'],ty,ty,src['mat'].reshape(-1),channels,frames]).astype('f')
 if key=='police':
  from steel import augment
  data=augment(data)
  shell=np.load(Q/'body/taurus-structure.npz')['mesh']
  # Fit the inner windshield behind the exterior pane, clear the roof rails.
  high=np.clip((shell[:,2]-.18)/.43,0.,1.)
  shell[:,0]*=1.-.124*high
  shell[:,2]-=.051*high
  shell[:,1]=-.33+.76*(shell[:,1]+.33)
  shell[:,2]=-.13+.90*(shell[:,2]+.13)
  shell[:,0]*=.953
  data=np.vstack([data,shell])
 else:
  from kit import upgrade
  data=upgrade(data)
 return data
class Scene:
 def __init__(self,w=1344,h=624,ms=4):
  self.size=(w,h);self.ctx=c=gl.create_standalone_context(require=330,**({'backend':'egl','device_index':int(os.environ['GPU'])} if 'GPU'in os.environ else {}))
  c.gc_mode='auto';c.enable(gl.DEPTH_TEST)
  self.w=w;self.h=h
  self.frame_state=np.load(Q/'structure.npz')['state']
  self.layers=c.simple_framebuffer((448,208),components=3)
  self.record=False;self.trace=False
  def program(a,b):return c.program(vertex_shader=(D/'stage'/a).read_text(),fragment_shader=(D/'stage'/b).read_text())
  self.prog=p=program('camera.vert','print.frag')
  self.shadowprog=s=c.program(vertex_shader=(D/'stage/camera.vert').read_text(),fragment_shader='''#version 330
in vec3 w; uniform vec3 cameraPos;uniform int objectId;uniform bool layer;
out vec3 f;
void main(){
 if(layer) f=vec3(float(objectId)/5.,clamp(length(w-cameraPos)/64.,0.,1.),1.-smoothstep(0.,.42,w.z));
 else f=vec3(.22+.78*exp(-1.4*max(w.z-.09,0.)));
}''')
  self.cell=c.texture3d((24,52,18),3,dtype='f2')
  self.cell.filter=(gl.LINEAR,gl.LINEAR);self.cell.use(17)
  param(p,'taurus',bool(os.getenv('TAURUS')))
  self.cache=np.load(Q/('taurus/buckle.npz' if os.getenv('TAURUS') else 'assets/buckle.npz'))['offset'] if os.getenv('BUCKLE') else None
  for pr in [self.prog,self.shadowprog]:param(pr,'cellField',17)
  self.floor=g=program('surface.vert','surface.frag')
  for i,name in enumerate(['hdri','atlas','roadmap','rough']):
   data=cv.imread(str(Q/'assets'/('urban.hdr' if not i else name+'.jpg')),-1 if not i else 1)
   raw=cv.resize(data,(2048,1024),interpolation=cv.INTER_AREA).astype('f2')if i==0 else data
   tex=c.texture((raw.shape[1],raw.shape[0]),3,np.ascontiguousarray(raw[:,:,::-1]).tobytes(),dtype='f2'if i==0 else 'f1')
   tex.build_mipmaps();tex.anisotropy=4;tex.use(i);setattr(self,name,tex)
   for pr in [p,g]:param(pr,name,i)

  self.photo={}
  for unit,sampler in enumerate(['citytex','bodytex','bridge','fracture','belly','tailtex','rearplate','pavement'],7):
   arr=cv.imread(str(Q/'assets'/(sampler+('.png'if sampler=='fracture'else '.jpg'))))
   assert arr is not None,sampler
   tex=c.texture((arr.shape[1],arr.shape[0]),3,np.ascontiguousarray(arr[:,:,::-1]).tobytes())
   tex.build_mipmaps();tex.anisotropy=8;tex.use(unit)
   self.photo[sampler]=tex
   param(p,sampler,unit);param(g,sampler,unit)
  self.has_bank=False
  self.view=c.texture((1344,624),4)
  self.view.use(15);p['bankView']=15;p['drawsize']=self.size
  self.blocks={}
  self.drums=None
  self.drum=self.vao(fixtures.drum(),True)
  self.concrete=c.texture((2048,2048),3,cv.imread(str(Q/'assets/concrete.jpg'))[:,:,::-1].copy().tobytes());self.concrete.build_mipmaps();self.concrete.use(16);param(p,'cement',16)
  cars=np.load(Q/'fleet/cache.npz')
  self.cars=[self.vao(cars[k],True) for k in ('van','city_taxi','yellow_taxi')]
  self.start=0
  self.meter=0
  self.caption=False
  from spray import Mist
  self.mist=Mist(c)
  self.bodies=[self.vao(d,True)for d in [car('pickup'),car('police'),vault()]]
  floor=np.float32([[-250,-8500,0],[250,-8500,0],[250,1300,0],[-250,-8500,0],[250,1300,0],[-250,1300,0]])
  self.ground=c.simple_vertex_array(g,c.buffer(floor), 'position')
  self.reflect=c.texture((w//2,h//2),4);self.reflect.repeat_x=self.reflect.repeat_y=False
  self.mirrorbuf=c.framebuffer(self.reflect,c.depth_renderbuffer(self.reflect.size))
  self.occl=c.texture((1024,1024),1);self.occl.repeat_x=self.occl.repeat_y=False
  self.light=c.framebuffer(self.occl,c.depth_renderbuffer(self.occl.size))
  self.render=c.simple_framebuffer(self.size,components=4,samples=ms)
  self.dst=c.simple_framebuffer(self.size,components=4)
  self.tracks=np.zeros((3072,768),np.uint8)
  self.scars=c.texture((768,3072),1,self.tracks.tobytes())
  self.scars.filter=(gl.LINEAR,gl.LINEAR)
  self.scars.use(6);self.floor['scrape']=6;self.mark=-1
  self.floor['mirror']=4;self.floor['shadow']=5;self.floor['size']=self.size;self.floor['span']=34.
 def vao(self,verts,sh=False):
  if verts.shape[1]==12:verts=np.pad(verts,((0,0),(0,4)))
  buf=self.ctx.buffer(verts)
  a=self.ctx.vertex_array(self.prog,[(buf,'3f 3f 2f 1f 3f 4f','pos','norm','tex','indexM','pigment','structure')])
  if not sh:return a
  b=self.ctx.vertex_array(self.shadowprog,[(buf,'3f 12x 2f 1f 3f 4f','pos','tex','indexM','pigment','structure')],skip_errors=True)
  return a,b
 def draw(self,state,i,cam):
  eye,aim,lens=cam
  pos,rot=state['pos'][i],state['rot'][i]
  crush=state['crush'][i]
  pv=camera(eye,aim,lens,self.w/self.h)
  self.pv=pv
  at=i-HIT
  active=self.cache is not None and 0<=at<=1120
  if active:
   self.cell.write(self.cache[min(at,689)].tobytes());self.cell.use(17)
  for pr in [self.prog,self.shadowprog]:param(pr,'deflect',active)
  body_frame=min(max(0,at),len(self.frame_state)-1)
  centre=pos[3] if -5<at<770 else pos[2]
  fleet=traffic(state,i)
  if self.drums is None:self.drums=fixtures.collisions(state)
  displaced=list(fixtures.objects(self.drums,i))
  tiles=set(range(int(eye[1]//128)-2,int(eye[1]//128)+3))
  for j in set(self.blocks)-tiles:self.blocks.pop(j).release()
  for j in sorted(tiles-set(self.blocks)):self.blocks[j]=self.vao(block(j))
  slots=np.zeros((8,4),'f');slots[:,:2]=99999;slots[:,2]=1.
  for n,(index,x,rotation,spin)in enumerate(fleet):
   slots[n]=[*x[:2],*rotation[:2,0]]
  self.floor['extras'].write(slots.tobytes())
  self.floor['bodies'].write(np.ascontiguousarray(np.column_stack([pos[:3,:2],rot[:3,:2,0]]),'f').tobytes())
  self.prog['trace']=self.trace
  self.prog['time']=at/120.
  self.prog['measured']=self.has_bank and 0<=at<690
  if self.has_bank and 0<=at<690:
   self.view.write(self.plate(at))
  failure=float(np.clip((max(crush)-.012)/.046,0.,1.))
  failure=failure*failure*(3.-2.*failure)
  self.prog['bar']=tuple(pos[3]+rot[3] @ np.array([0.,-.233,.84-max(crush)-.14*failure]))
  self.prog['lit']=max(0.,1.-max(crush)*12)*(1.-failure)
  self.prog['police']=tuple(pos[3])
  def objects(prog,shadow=False):
   param(prog,'extra',0)
   for k,m in enumerate([0,0,2,1]):
    if k==3 and (at<-24960 or at>1120):continue
    if k==2 and at>1990 and eye[1]>350:continue
    param(prog,'type',[0,1,3,2][k]);mat(prog,'ori',rot[k]);prog['centre']=tuple(pos[k])
    param(prog,'vaultbox',tuple([*pos[2,:2],*rot[2,0,:2]]))
    param(prog,'spin',float(state['spin'][i,k]))
    param(prog,'sidewear',float(state['wear'][i])if 'wear'in state else 0.)
    param(prog,'crush',tuple(crush));param(prog,'damage',float(state['damage'][i])if k==3 else 0.)
    param(prog,'structureLeft',tuple(self.frame_state[body_frame,0]))
    param(prog,'structureRight',tuple(self.frame_state[body_frame,1]))
    param(prog,'objectId',k+1)
    self.bodies[m][int(shadow)].render()
   for location,orientation in displaced:
    param(prog,'type',4);mat(prog,'ori',orientation);prog['centre']=tuple(location)
    param(prog,'objectId',5)
    self.drum[int(shadow)].render()
   for index,x,rot3,phase in fleet:
    if np.linalg.norm(x-eye)>116:continue
    param(prog,'extra',index+1);param(prog,'type',0);mat(prog,'ori',rot3);prog['centre']=tuple(x)
    param(prog,'spin',float(phase));param(prog,'objectId',5)
    self.cars[index][int(shadow)].render()
   param(prog,'extra',0)
  if 0<=at<=770:
   for f in range(max(HIT+1,self.mark+1),i+1):
    if not state['wear'][f]:continue
    for j in [-1,1]:
     points=[]
     for m in (f-1,f):
      off=state['rot'][m,3] @ np.array([j*.57,-.44,.744-state['crush'][m,int(j>0)]])
      q=state['pos'][m,3]+off
      points.append(tuple(np.rint((q[:2]+[12,32])*32).astype(int)))
     if q[2]<.18:
      cv.line(self.tracks,*points,122,3,cv.LINE_AA)
      cv.line(self.tracks,*points,210,1,cv.LINE_AA)
   self.mark=i
   self.scars.write(self.tracks.tobytes())
  if self.record:
   self.layers.use();self.layers.clear(0,1,0)
   self.shadowprog['layer']=True;self.shadowprog['cameraPos']=tuple(eye)
   mat(self.shadowprog,'vp',pv);objects(self.shadowprog,True)
   # Use the same corrected cable centres as the colour pass. The projected
   # safety band constrains denoising only. Depth-tested mesh controls visibility.
   cable=np.zeros((208,448),'uint8')
   for curve in state['rope_points'][i]:
    h=np.column_stack([curve,np.ones(len(curve))])@pv.T
    grid=(h[:,:2]/np.maximum(h[:,3:],.01)*[224,-104]+[224,104]).round().astype('i')
    for k,(x,y)in enumerate(zip(grid,grid[1:])):
     if min(h[k,3],h[k+1,3])>.1:cv.line(cable,tuple(x),tuple(y),255,2,cv.LINE_AA)
   self.cable=cable
   self.mask=np.frombuffer(self.layers.read(components=3),np.uint8).reshape(208,448,3)[::-1].copy()
  self.shadowprog['layer']=False
  self.light.use();self.light.clear(0.,0.,0.)
  # Look from below to store height of the lowest supporting member.
  light=np.diag([2/34.,2/34.,.125,1.]);light[:2,3]=-centre[:2]/17.;light[2,3]=-.8
  mat(self.shadowprog,'vp',light)
  objects(self.shadowprog,True)
  self.occl.build_mipmaps();self.occl.use(5)
  rope=self.wires(state,i)
  fx=None
  if -1<=at<1400 and 'events' in state:
   arr=debris.batch(state['events'],i,state['camvel'][i])
   if arr is not None:fx=self.vao(arr)
  for reflect in (True,False):
   buf=self.mirrorbuf if reflect else self.render
   buf.use();buf.clear(.868,.896,.92,1)
   self.view.use(15)
   p=self.prog;p['eye']=tuple(eye*[1,1,-1] if reflect else eye)
   mat(p,'vp',pv @ np.diag([1,1,-1,1]) if reflect else pv)
   mat(p,'ori',np.eye(3));p['centre']=(0.,0.,0.);p['type']=4
   for j in sorted(self.blocks):self.blocks[j].render()
   if rope:rope.render()
   if fx:fx.render()
   objects(p)
   if reflect:
    self.reflect.build_mipmaps();self.reflect.use(4)
   else:
    g=self.floor;mat(g,'vp',pv);g['eye']=tuple(eye);g['caster']=tuple(centre);self.ground.render()
  self.mist.draw(state,i,eye,aim,pv,self.render)
  if rope:rope.release()
  if fx:fx.release()
  self.ctx.copy_framebuffer(self.dst,self.render)
  return np.frombuffer(self.dst.read(components=3,alignment=1),np.uint8).reshape(self.h,self.w,3)[::-1,:,::-1].copy()
 def wires(self,state,i):
  if 'hooks' not in state or (i-HIT>1960 and state['pos'][i,0,1]>350):return
  pts=[]
  for j,line in enumerate(state['hooks'][i]):
   curve=state['rope_points'][i,j]
   m=len(curve)-1
   v=unit(line[1]-line[0]);ax=unit(np.cross(v,[0,0,1]));ay=np.cross(ax,v)
   ph=np.arange(9)*np.pi*.25
   normals=ax*np.cos(ph[:,None])+ay*np.sin(ph[:,None])
   q=curve[:,None,:]+(getattr(self,'radius',.065) if self.trace else .026)*normals[None]
   tri=np.column_stack((np.repeat(np.arange(m),8),np.tile(np.arange(8),m)))
   x=tri[:,0,None]+[0,0,1,0,1,1];y=tri[:,1,None]+[0,1,1,0,1,0]
   points=q[x,y].reshape(-1,3)
   pts.append(np.column_stack((points,normals[y].reshape(-1,3),np.tile([0,0,35,.17,.17,.163],(len(points),1)))))
  return self.vao(np.vstack(pts).astype('f'))
