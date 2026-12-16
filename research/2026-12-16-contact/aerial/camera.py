"""Render the two bodies, contact and a stationary road in world metres. No frame morphing."""
import cv2 as cv,numpy as np,moderngl as gl,math,subprocess as sp,json,sys,hashlib
from pathlib import Path
from coachwork import mesh
d=Path(__file__).resolve().parent
w=d.parent
cv.setNumThreads(1)
W,H=1638,768
def read(src):return json.loads(src.read_text())
def sha(f):return hashlib.sha256(f.read_bytes()).hexdigest()
def tex(a,slot):
 t=ctx.texture((a.shape[1],a.shape[0]),a.shape[2] if a.ndim>2 else 1,np.ascontiguousarray(a).tobytes(),alignment=1)
 t.build_mipmaps();t.filter=(gl.LINEAR_MIPMAP_LINEAR,gl.LINEAR);t.use(location=slot)
 return t
def texture_road():
 # Four tapered asphalt swatches, no cars or road paint. Low-frequency detail comes from their blended patches.
 rng=np.random.default_rng(240716)
 arr=cv.imread(str(w/'takes/contact-b.png'),0)
 f=cv.imread(str(w/'takes/contact.png'),0)
 M,N=1152,768
 out=np.zeros((M,N),'f')
 for j in range(42):
  y=rng.integers(M);x=rng.integers(N)
  a=[arr[25:724,9:207],arr[10:752,1110:1312],f[0:732,266:371],f[15:729,962:1053]][j%4]
  a=cv.resize(a,(226,572),interpolation=cv.INTER_CUBIC).astype('f')
  a-=cv.GaussianBlur(a,(0,0),33)*.66+float(a.mean())*.34
  a*=np.outer(np.hanning(572),np.hanning(226))
  out[np.ix_((np.arange(572)+y)%M,(np.arange(226)+x)%N)]+=a
 out=cv.GaussianBlur(out,(0,0),.66,1.55)
 out+=rng.normal(0,6,out.shape).astype('f')
 return np.clip(92+out*(9/max(1,out.std())),0,255).astype('uint8')
def makev(a,tri):
 return ctx.vertex_array(prog,[(ctx.buffer(np.array(a,'f').tobytes()),'3f 3f','pos','uv')],ctx.buffer(np.array(tri,'i').tobytes()))
def mixparts(k):
 body,tris=mesh(k)
 return makev(body,tris)
def wheel(k):
 # Rubber sidewalls, shoulders and tread with rolling axle, separate from sprung body.
 data=[];faces=[]
 rim=.369 if k==0 else .329
 for axle in [-1,1]:
  for s in [-1,1]:
   start=len(data)
   for side in [-1,1]:
    for i,a in enumerate(np.linspace(0,np.pi*2,49)):
     x=s*(.874 if k==0 else .786)+side*.137
     y=axle*(1.44 if k==0 else 1.33)+rim*np.cos(a)
     z=rim*(1+np.sin(a))
     data.append([x,y,z,.0,.0,.2+.45*(i%2)])
   for j in range(48):
    i=start+j;faces.extend([i,i+1,i+49,i+49,i+1,i+50])
 return makev(data,faces)
def setup():
 global ctx,prog,fbo,resolve,objects,textures
 ctx=gl.create_standalone_context(require=330)
 prog=ctx.program(vertex_shader=(d/'surface.vert').read_text(),fragment_shader=(d/'surface.frag').read_text())
 ctx.enable(gl.DEPTH_TEST)
 fbo=ctx.simple_framebuffer((W,H),components=4,samples=4)
 resolve=ctx.simple_framebuffer((W,H),components=4)
 tex0=cv.imread(str(w/'takes/contact.png'))[:,:,::-1]
 rng=np.random.default_rng(9927)
 noise=rng.integers(0,256,(512,512,3),'uint8')
 textures=[tex(tex0,0),tex(noise,1),tex(texture_road(),2)]
 for name,i in zip(['material','grain','road'],range(3)):prog[name].value=i
 deck=makev([[x,y,0,0,0,0] for y in (-1,1)for x in (-1,1)],[0,1,2,2,1,3])
 objects=[(-1,deck),(2,wheel(0)),(3,wheel(1)),(0,mixparts(0)),(1,mixparts(1))]
def collect():
 frames=read(w/'physics/shot-087-contact.json')['frames']
 data=[];record=[]
 for t in frames:
  data.append([[s['position_m']['x'],s['position_m']['y'],s['yaw_rad']] for s in t['vehicles'].values()])
  record.append(t['contact'])
 return np.array(data),record
def smooth(x):
 x=np.clip(x,0.,1.);return x*x*(3-2*x)
def generate():
 global vehicles,contacts,centers,angles,sizes,chips
 vehicles,contacts=collect()
 chips=chip_field()
 # Match a boom on a pursuit car. Keep motion smooth even during the collision, retaining actual vehicle yaw.
 centers=vehicles[:,:,:2].mean(axis=1)
 delta=vehicles[:,1,:2]-vehicles[:,0,:2]
 fr=np.arange(len(vehicles))
 angles=.775+.135*smooth((fr-54)/102)-.078*smooth((fr-5)/35)
 sizes=7.67-.91*smooth(fr/24)+.61*smooth((fr-39)/58)+1.18*smooth((fr-89)/68)
 angles+=.014*np.sin(fr/18)
 # Increase lens coverage only if the convex body bounds need it.
 wanted=abs(np.cos(angles)*delta[:,1]-np.sin(angles)*delta[:,0])+4.68*np.cos(angles)+2.22*np.sin(angles)+1.22
 target=np.maximum(wanted,sizes)
 sizes=np.array([max(target[j]-.045*abs(i-j) for j in range(len(fr))) for i in fr])
 sizes=cv.GaussianBlur(sizes[None,:],(35,1),7)[0]
 centers[:,0]+=.066*np.sin(fr*.053)-.033*np.cos(fr*.095)
 centers[:,1]+=.06*np.sin(fr*.082)
def chip_field():
 # Lacquer flecks ejected from the active interface, advected in the world. No orange sparks.
 rng=np.random.default_rng(1504626);chips=[]
 for i,t in enumerate(contacts):
  if not t['active']:continue
  loc=t['geometry']['world_point_m']
  velocity=(vehicles[i+1,:,:2].mean(0)-vehicles[i-1,:,:2].mean(0))*12
  for _ in range(1+int(10*t['normal_force_n']/30000)):
   at=np.array([loc['x'],loc['y'],rng.uniform(.59,.86)])
   vel=np.r_[velocity+[rng.uniform(-.81,1.38),rng.uniform(-6,-2)],rng.uniform(.66,2.71)]
   chips.append((i,at,vel,rng.uniform(1.3,3.7),rng.choice([0,1,2])))
 return chips
def flecks(im,i,tilt,shot):
 cos,sin=np.cos(shot[2]),np.sin(shot[2])
 def project(x,y,z):
  a,b=x-shot[0],y-shot[1];e=z-.68
  j=b*cos-a*sin;dist=24.-e*np.cos(tilt)+j*np.sin(tilt)
  k=.5*H*shot[3]*24./dist
  return int(W*.5+k*(a*cos+b*sin)),int(H*.5-k*(j*np.cos(tilt)+e*np.sin(tilt)))
 seen=0
 for m,(born,pos,vel,drag,kind) in enumerate(chips):
  t=(i-born)/24
  if not 0<t<.88:continue
  pt=pos+vel*(1.-np.exp(-drag*t))/drag;pt[2]=pos[2]+vel[2]*t-4.905*t*t
  if pt[2]<.0:continue
  # Do not draw below a body. Roll off tiny defocused chips with distance.
  blocked=False
  for j,car in enumerate(vehicles[i]):
   v=pt[:2]-car[:2];c,s=np.cos(car[2]),np.sin(car[2])
   if abs(v[0]*c+v[1]*s)<[1.03,.95][j] and abs(-v[0]*s+v[1]*c)<[2.3,2.14][j] and pt[2]<[1.39,.89][j]:blocked=True
  if blocked:continue
  v=project(*pt);amp=(1.-t/.88)*(.46+.24*np.cos(m+t*49))
  if v[0]<8 or v[0]>=W-8 or v[1]<8 or v[1]>=H-8:continue
  ink=[(42,161,204),(51,61,64),(172,179,179)][kind]
  tile=im[v[1]-6:v[1]+7,v[0]-6:v[0]+7];overlay=tile.copy()
  n=min(4,1+int(7*t))
  cv.line(overlay,(6,6),(6-n,6+n),ink,1 if m%5 else 2,cv.LINE_AA)
  cv.addWeighted(overlay,amp,tile,1-amp,0,dst=tile);seen+=1
 return seen
def render(i):
 t=contacts[i];active=t['active'];geom=t['geometry']
 b,y=vehicles[i]
 perm=t['permanent_crush_m']
 load=min(1.,t['normal_force_n']/16000.)
 elastic=t['elastic_crush_m']
 dent=np.array([perm['black_suv']+.4*elastic,perm['yellow_sports_car']+.6*elastic])
 prev=next((s for s in contacts[:i+1][::-1] if s['active']),None)
 marks=(2.08,-1.32)
 if prev:
  g=prev['geometry']
  marks=(g['black_body_local_point_m']['y'],g['yellow_body_local_point_m']['y'])
 center=centers[i]
 height=sizes[i]
 shot=(*center,angles[i],2/height)
 prog['shot'].value=shot;prog['tilt'].value=.016+.085*smooth((i-39)/115)
 prog['cars'].value=[tuple(b),tuple(y)]
 prog['load'].value=load
 prog['phase'].value=(b[1]/.369,y[1]/.329)
 prog['hit'].value=marks
 prog['dent'].value=tuple(dent)
 phase=max(0,i-23)
 roll=np.sin(phase*.41)*np.exp(-phase*.074)
 prog['pitch'].value=(.027*roll-.011*np.sin(i*.088),-.034*roll)
 fbo.use();ctx.clear(.115,.138,.161)
 for m,o in objects:
  prog['mode'].value=m;o.render()
 if resolve is not fbo:ctx.copy_framebuffer(resolve,fbo)
 im=np.frombuffer(resolve.read(components=3,alignment=1),np.uint8).reshape(H,W,3)[::-1,:,::-1].copy()
 n=flecks(im,i,prog['tilt'].value,shot)
 return im,dict(i=i,visible_paint_chips=n,active=bool(active),centers=vehicles[i].tolist(),camera=list(shot),dent=dent.tolist(),local_y=list(marks))
if __name__=='__main__':
 setup();generate()
 if '--test' in sys.argv:
  for i in [0,12,20,23,24,26,28,31,34,37,43,54,78,114,157]:
   f,m=render(i);cv.imwrite(str(d/f'study-{i:03d}.jpg'),f,[1,97])
 else:
  dst=d/'aerial.mp4'
  cmd=['ffmpeg','-nostdin','-loglevel','error','-y','-f','rawvideo','-s',f'{W}x{H}','-r','24','-pix_fmt','bgr24','-i','-','-an','-c:v','libx264','-crf','13','-threads','2','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(dst)]
  log=[]
  with sp.Popen(cmd,stdin=sp.PIPE) as pipe:
   for i in range(158):
    im,m=render(i);pipe.stdin.write(im.tobytes());log.append(m)
   pipe.stdin.close();assert not pipe.wait()
  (d/'run.json').write_text(json.dumps(dict(physics=sha(w/'physics/shot-087-contact.json'),texture=sha(w/'takes/contact.png'),movie=sha(dst),frames=log),indent=1)+'\n')
