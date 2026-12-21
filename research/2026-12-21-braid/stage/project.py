from scenery import *
import debris
import moderngl as gl,sys,time,os,math,subprocess as sp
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
 f=R/'.runtime/recoil/models'/(key+'.npz')
 if not f.exists():
  raise FileNotFoundError(f)
 src=np.load(f);coords=src['vertices'];ty=src['wheel'].reshape(-1).astype(int)
 channels=src['centers'][ty].copy()
 if key=='police':
  from contact_deformation import load_or_build
  dents=load_or_build(f,REC/'solve/world.npz',Q/'contact.npz',D/'evidence/contact.json')
  channels[ty==0]=dents[ty==0]
 frames=np.load(Q/'structure.npz')['channels'] if key=='police' else np.zeros((len(ty),4),dtype='f')
 data=np.column_stack([coords,src['normals'],ty,ty,src['mat'].reshape(-1),channels,frames]).astype('f')
 if key=='police':
  from steel import augment
  data=augment(data)
 return data
class Scene:
 def __init__(self,w=1344,h=624,ms=4):
  self.size=(w,h);self.ctx=c=gl.create_standalone_context(require=330)
  c.gc_mode='auto';c.enable(gl.DEPTH_TEST)
  self.w=w;self.h=h
  self.frame_state=np.load(Q/'structure.npz')['state']
  self.layers=c.simple_framebuffer((448,208),components=3)
  self.record=False;self.trace=False
  def program(a,b):return c.program(vertex_shader=(D/'stage'/a).read_text(),fragment_shader=(D/'stage'/b).read_text())
  self.prog=p=program('camera.vert','print.frag' if os.getenv('BRAID_PRINT') else 'street.frag')
  self.shadowprog=s=c.program(vertex_shader=(D/'stage/camera.vert').read_text(),fragment_shader='''#version 330
in vec3 w; uniform vec3 cameraPos;uniform int objectId;uniform bool layer;
out vec3 f;
void main(){
 if(layer) f=vec3(float(objectId)/5.,clamp(length(w-cameraPos)/64.,0.,1.),1.-smoothstep(0.,.42,w.z));
 else f=vec3(.22+.78*exp(-1.4*max(w.z-.09,0.)));
}''')
  self.floor=g=program('surface.vert','surface.frag')
  for i,(name,data) in enumerate([('hdri',cv.imread(str(R/'.runtime/forge/light/urban.hdr'),-1)),('atlas',textures()),('roadmap',cv.imread(str(R/'.runtime/harbor-assets/aerial_asphalt_01_diff_2k.jpg'))),('rough',cv.imread(str(R/'.runtime/harbor-assets/aerial_asphalt_01_rough_2k.jpg')))]):
   raw=cv.resize(data,(2048,1024),interpolation=cv.INTER_AREA).astype('f2')if i==0 else data
   tex=c.texture((raw.shape[1],raw.shape[0]),3,np.ascontiguousarray(raw[:,:,::-1]).tobytes(),dtype='f2'if i==0 else 'f1')
   tex.build_mipmaps();tex.anisotropy=4;tex.use(i);setattr(self,name,tex)
   for pr in [p,g]:param(pr,name,i)
  from plates import materials
  self.photo={}
  for unit,(sampler,arr) in enumerate(materials().items(),7):
   assert arr is not None,sampler
   tex=c.texture((arr.shape[1],arr.shape[0]),3,np.ascontiguousarray(arr[:,:,::-1]).tobytes())
   tex.build_mipmaps();tex.anisotropy=8;tex.use(unit)
   self.photo[sampler]=tex
   param(p,sampler,unit);param(g,sampler,unit)
  self.has_bank=False
  self.view=c.texture((1344,624),4)
  self.view.use(15);p['bankView']=15;p['drawsize']=self.size
  self.street=self.vao(street())
  from spray import Mist
  self.mist=Mist(c)
  self.bodies=[self.vao(d,True)for d in [car('pickup'),car('police'),vault()]]
  floor=np.float32([[-75,-200,0],[75,-200,0],[75,450,0],[-75,-200,0],[75,450,0],[-75,450,0]])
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
  centre=pos[3] if i<770 else pos[2]
  self.floor['bodies'].write(np.ascontiguousarray(np.column_stack([pos[:3,:2],rot[:3,:2,0]]),'f').tobytes())
  self.prog['trace']=self.trace
  self.prog['time']=i/120.
  self.prog['measured']=self.has_bank
  if self.has_bank:
   path=(Path(os.environ['BRAID_PLATES'])if 'BRAID_PLATES'in os.environ else Q/'city/frames')/f'{i:04d}'
   rgba=cv.imread(str(path)+'.png',-1)
   depth=cv.imread(str(path)+'.depth.png',-1).astype('f')*(650./65535.)
   assert rgba.shape==(624,1344,4)
   # Near trusses and guardrails are not facade receivers.
   fading=np.clip((depth-17.)/17.,0.,1.)*np.clip((530.-depth)/140.,0.,1.)
   rgba[:,:,3]=np.rint(rgba[:,:,3]*fading).astype('uint8')
   self.view.write(np.ascontiguousarray(rgba[::-1,:,[2,1,0,3]]).tobytes())
   self.view.use(15)
  failure=float(np.clip((max(crush)-.012)/.046,0.,1.))
  failure=failure*failure*(3.-2.*failure)
  self.prog['bar']=tuple(pos[3]+rot[3] @ np.array([0.,-.233,.84-max(crush)-.14*failure]))
  self.prog['lit']=max(0.,1.-max(crush)*12)*(1.-failure)
  self.prog['police']=tuple(pos[3])
  def objects(prog,shadow=False):
   for k,m in enumerate([0,0,2,1]):
    param(prog,'type',[0,1,3,2][k]);mat(prog,'ori',rot[k]);prog['centre']=tuple(pos[k])
    param(prog,'vaultbox',tuple([*pos[2,:2],*rot[2,0,:2]]))
    param(prog,'spin',float(state['spin'][i,k]))
    param(prog,'sidewear',float(state['wear'][i])if 'wear'in state else 0.)
    param(prog,'crush',tuple(crush));param(prog,'damage',float(state['damage'][i])if k==3 else 0.)
    param(prog,'structureLeft',tuple(self.frame_state[i,0]))
    param(prog,'structureRight',tuple(self.frame_state[i,1]))
    param(prog,'objectId',k+1)
    self.bodies[m][int(shadow)].render()
  if 'wear' in state:
   for f in range(max(1,self.mark+1),i+1):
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
  if 'events' in state:
   arr=debris.batch(state['events'],i,state['camvel'][i])
   if arr is not None:fx=self.vao(arr)
  for reflect in (True,False):
   buf=self.mirrorbuf if reflect else self.render
   buf.use();buf.clear(.868,.896,.92,1)
   self.view.use(15)
   p=self.prog;p['eye']=tuple(eye*[1,1,-1] if reflect else eye)
   mat(p,'vp',pv @ np.diag([1,1,-1,1]) if reflect else pv)
   mat(p,'ori',np.eye(3));p['centre']=(0.,0.,0.);p['type']=4
   self.street.render()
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
  if 'hooks' not in state:return
  pts=[]
  for j,line in enumerate(state['hooks'][i]):
   curve=state['rope_points'][i,j]
   m=len(curve)-1
   v=unit(line[1]-line[0]);ax=unit(np.cross(v,[0,0,1]));ay=np.cross(ax,v)
   ph=np.arange(9)*np.pi*.25
   normals=ax*np.cos(ph[:,None])+ay*np.sin(ph[:,None])
   q=curve[:,None,:]+(getattr(self,'radius',.065) if self.trace else .022)*normals[None]
   tri=np.column_stack((np.repeat(np.arange(m),8),np.tile(np.arange(8),m)))
   x=tri[:,0,None]+[0,0,1,0,1,1];y=tri[:,1,None]+[0,1,1,0,1,0]
   points=q[x,y].reshape(-1,3)
   pts.append(np.column_stack((points,normals[y].reshape(-1,3),np.tile([0,0,35,.17,.17,.163],(len(points),1)))))
  return self.vao(np.vstack(pts).astype('f'))
def test():
 s=Scene()
 a=np.array([[-3,11,.96],[3,11,.96],[0,0,1.55],[3.02,-.5,.76]])
 st=dict(pos=a[None],rot=np.tile(np.eye(3),(1,4,1,1)),spin=np.zeros((1,4)),damage=[0],crush=np.zeros((1,2)))
 for j,(e,f) in enumerate([([7,-10,1.38],32),([11,-7,2.16],29),([3,-12,5.2],31)]):
  pic=s.draw(st,0,(np.array(e,float),np.array([1.6,0,1.18]),f));cv.imwrite(str(Q/f'cam{j}.jpg'),pic)
if __name__=='__main__':test()
