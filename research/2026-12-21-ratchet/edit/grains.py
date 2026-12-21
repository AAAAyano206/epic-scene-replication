"""Thin glass granules from three contact windows, advanced at 240 Hz in world metres.

The D camera projects every fragment. Receiver motion is registered by a monotone list
of pose observations in the H3 output. Only the particles use this mapping, the RGB
picture is neither retimed nor warped. Occlusion is approximate.
"""
from pathlib import Path
import sys,subprocess as sp,json
from steel import glint
import cv2 as cv,numpy as np
cv.setNumThreads(1)
R=Path(__file__).resolve().parents[1]
T=np.load(R/'track/control.npz')
P=T['object_world'][:,3].astype(float)
O=T['object_rotation'][:,3].astype(float)
C=T['camera_matrix'].astype(float)
fps=240
def at(x,q):
 k=int(np.clip(np.floor(q),0,len(x)-2));s=np.clip(q-k,0,1)
 return x[k]*(1-s)+x[k+1]*s
def pieces():
 rng=np.random.default_rng(247181)
 chunks=[]
 for event,sx,y,n,speed in [(14.4,-1,-.60,112,2.7),(25,1,-.75,225,3.2),(35.4,1,-1.12,222,3.8),(35.45,-1,-.93,94,2.1)]:
  src=np.stack((rng.uniform(.72,.815,n)*sx,y+rng.uniform(-.53,.41,n),rng.uniform(.23,.52,n)),axis=1)
  origin=src@at(O,event).T+at(P,event)
  origin[:,2]=np.maximum(origin[:,2],.052)
  inherited=(src@(at(O,event+.5)-at(O,event-.5)).T+at(P,event+.5)-at(P,event-.5))*24
  vel=inherited*rng.uniform(.64,.91,(n,1))+rng.normal(0,1,(n,3))*[speed,1.85,speed*.52]
  vel[:,2]+=np.where(origin[:,2]<.28,2.7,.35)
  vel[:,0]+=sx*1.28
  birth=np.rint(event*10+rng.uniform(0,6,n)).astype(int)
  radius=np.clip(rng.lognormal(-4.15,.46,n),.006,.041)
  chunks.append((origin,vel,birth,radius))
 p,v,b,r=[np.concatenate(x) for x in zip(*chunks)]
 n=len(p)
 # A subset of large aggregates separate at the first bounce. Two daughters retain
 # the parent's projected area and receive opposite lateral impulses.
 candidates=np.flatnonzero(r>.023)
 m=len(candidates)
 p=np.vstack([p,np.zeros((2*m,3))]);v=np.vstack([v,np.zeros((2*m,3))])
 b=np.r_[b,np.full(m*2,10000)];r=np.r_[r,np.repeat(r[candidates]/np.sqrt(2),2)]
 dead=np.full(len(p),10000);age=np.zeros(len(p));counter=np.zeros(len(p),int)
 nodes=np.full(len(p),-1,int);nodes[candidates]=n+2*np.arange(m)
 roll=rng.normal(0,33,len(p));phase=rng.uniform(0,2*np.pi,len(p))
 restitution=rng.uniform(.14,.35,len(p))
 history=[]
 for tick in range(961):
  live=(b<=tick)&(tick<dead);age[live]+=1/fps
  v[live,2]-=9.81/fps;v[live]*=np.exp(-.78/fps);p[live]+=v[live]/fps
  hit=np.flatnonzero(live&(p[:,2]<.006)&(v[:,2]<0))
  p[hit,2]=.006;v[hit,2]*=-restitution[hit]
  v[hit,:2]*=np.where(counter[hit,None]>0,.90,.54)
  split=hit[(counter[hit]==0)&(nodes[hit]>=0)]
  counter[hit]+=1
  if len(split):
   child=nodes[split];dead[split]=tick
   kick=rng.normal(size=(len(split),3))*[.55,.46,.13]
   for c,sign in [(child,1),(child+1,-1)]:
    b[c]=tick; p[c]=p[split];v[c]=v[split]+sign*kick;v[c,2]=np.maximum(.28,v[c,2]);counter[c]=1
  resting=live&(counter>1)&(p[:,2]<.01)&(np.linalg.norm(v,axis=1)<.24)
  v[resting]=0;roll[resting]=0
  phase+=roll/fps
  if tick%2==0:
   history.append((p.copy(),phase.copy(),(b<=tick)&(tick<dead),counter.copy(),age.copy()))
 return history,r,dict(primary=n,secondary=int(np.sum(b[n:]<960)),split_events=int(np.sum(dead<960)),solver_hz=fps)
def project(points,matrix):
 clip=points@matrix[:,:3].T+matrix[:,3];z=clip[:,3]
 xy=clip[:,:2]/np.maximum(z[:,None],.1)
 return np.array([672,312])+xy*np.array([672,-312]),z
def hidden(points,matrix,q):
 # Intersect the eye-to-fragment segment with oriented body and cabin proxies.
 # Using a short body plus an upper cabin keeps side-window emitters exposed.
 m=matrix[[0,1,3]]
 eye=np.linalg.solve(m[:,:3],-m[:,3])
 rot=at(O,q);base=at(P,q)
 start=(eye-base)@rot
 ray=(points-eye)@rot
 inv=1./np.where(abs(ray)<1.e-7,1.e-7,ray)
 blocked=np.zeros(len(points),bool)
 for low,high in [([-.96,-2.39,-.43],[.96,2.28,.22]),([-.78,-1.42,.17],[.78,1.08,.72])]:
  ta=(np.array(low)-start)*inv;tb=(np.array(high)-start)*inv
  first=np.maximum(np.minimum(ta,tb).max(1),0)
  last=np.minimum(np.maximum(ta,tb).min(1),.998)
  blocked |= first < last
 return blocked
def run(name,out,pose):
 stream=cv.VideoCapture(str(R/('lock' if name=='locked' else 'outputs')/(name+'.mp4')))
 writer=sp.Popen(['ffmpeg','-nostdin','-v','error','-y','-f','rawvideo','-pix_fmt','bgr24','-s','1344x624','-r','24','-i','-','-c:v','libx264','-threads','3','-crf','14','-pix_fmt','yuv420p','-movflags','+faststart',str(R/'outputs'/(out+'.mp4'))],stdin=sp.PIPE)
 history,size,report=pieces()
 report['pose_observations']=pose;report['frames']=[];report['visible_strand_pixels']=[]
 a=np.asarray(pose,dtype=float)
 assert len(a)>=2 and a.shape[1] in (4,5) and a[0,0]==0 and a[-1,0]==95
 assert (np.diff(a[:,:2],axis=0)>0).all()
 time,x,y=a.T[:3]
 zoom=a[:,4] if a.shape[1]==5 else np.ones(len(a))
 assert (zoom>0).all()
 for frame in range(96):
  ok,im=stream.read();assert ok
  t=float(np.interp(frame,time,x))
  off=np.array([np.interp(frame,time,y),np.interp(frame,time,np.array(pose)[:,3])])
  scale=np.interp(frame,time,zoom)
  # Each sample is rasterised into a separate coverage buffer over one shutter.
  layer=np.zeros((624,1344,3),np.float32);alpha=np.zeros((624,1344),np.float32)
  visible=0
  # Integrate premultiplied samples; a union of shutter positions gives triple images.
  integrated=np.zeros_like(layer)
  total=np.zeros_like(alpha)
  for delta in np.linspace(-1.,1.,7):
   tick=np.clip(t*5+delta,0,len(history)-1)
   a=int(tick);b=min(a+1,len(history)-1);beta=tick-a
   pos,angle,live,impacts,age=history[a];nxt=history[b]
   pos=pos+beta*(nxt[0]-pos)*nxt[2][:,None]
   angle=angle+beta*(nxt[1]-angle)
   layer.fill(0);alpha.fill(0)
   mat=at(C,tick/5)
   screen,depth=project(pos,mat)
   center=project(at(P,tick/5)[None,:],mat)[0][0]
   screen=center+(screen-center)*scale+off
   diameter=np.clip(scale*size*570*np.linalg.norm(mat[0,:3])/np.maximum(depth,.1),.52,4.3)
   # Near wet-road shards become dark flecks with intermittent cold speculars.
   value=80+76*np.cos(angle*1.3)+105*np.maximum(np.sin(angle*2.0),0)**7
   value=np.clip(value,19,245)
   ids=np.flatnonzero(live&(depth>2.3)&(screen[:,0]>1)&(screen[:,0]<1343)&(screen[:,1]>0)&(screen[:,1]<624)&(age<1.55))
   if len(ids): ids=ids[~hidden(pos[ids],mat,tick/5)]
   if not delta: visible=len(ids)
   for j in ids:
    a=angle[j];s=diameter[j];ux=np.cos(a)*s;uy=np.sin(a)*s
    tri=np.array([[ux,uy],[-.48*ux-.50*uy,-.48*uy+.50*ux],[-.82*ux+.26*uy,-.82*uy-.26*ux]])
    tri=np.round((tri+screen[j])*8).astype(np.int32)
    light=float(value[j]);cov=(.25+.34*min(1,s/2))*max(0,min(1,(1.55-age[j])*3))
    # Avoid spark-like bright specks hanging in front of the rear panel at birth.
    cov*=min(1.,age[j]/.065) if impacts[j]==0 else .78
    if impacts[j]>1:cov*=.43
    cv.fillConvexPoly(layer,tri,(light*1.02,light*.995,light*.87),shift=3)
    cv.fillConvexPoly(alpha,tri,cov,shift=3)
   integrated+=layer*alpha[:,:,None]
   total+=alpha
  if visible:
   aa=cv.GaussianBlur(total/7.,(3,3),.56)[:,:,None]
   rgb=cv.GaussianBlur(integrated/7.,(3,3),.56)
   im=np.clip(im*(1-aa)+rgb,0,255).astype('uint8')
  report["visible_strand_pixels"].append(glint(im,T,frame))
  writer.stdin.write(im.tobytes());report['frames'].append(visible)
 writer.stdin.close();assert writer.wait()==0;stream.release()
 (R/'evidence'/(out+'-glass.json')).write_text(json.dumps(report,indent=2)+'\n')
if __name__=='__main__':
 run(sys.argv[1],sys.argv[2],json.loads(Path(sys.argv[3]).read_text()))
