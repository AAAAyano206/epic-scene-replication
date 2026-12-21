"""A common 120Hz timeline in metres. World y=0 is the bridge crash site."""
from scenery import *
from slack import recover
import debris,hashlib
HIT=6433*5
HZ=120
def ramp(x):
 z=np.clip(x,0,1);return z*z*(3-2*z)
def road(s):
 # A twisting dock road, including a pair of reverse bends before the viaduct.
 s=np.asarray(s)
 return (15*np.sin(s/97)+8*np.cos(s/73)+23*np.sin(s/199)+28*np.sin(s/85)*ramp((s+4600)/500)*ramp((-s-2450)/500))*ramp((-s-175)/420)
def turn(theta):
 r=np.zeros(np.shape(theta)+(3,3));c=np.cos(theta);s=np.sin(theta)
 r[...,0,0]=c;r[...,1,0]=-s;r[...,0,1]=s;r[...,1,1]=c;r[...,2,2]=1.
 return r
def generate():
 raw=dict(np.load(Q/'world.npz'));events=json.loads((Q/'report.json').read_text())['events']
 checks=recover(raw)
 n=36000;size=HIT;t=np.arange(size)/120.;end=HIT/120
 gate=ramp((end-t-2)/7)
 speed=(24.7+4.1*np.sin(t*.176)+2.7*np.sin(.611*t+1.)-5.1*np.exp(-((t-126)/7)**2))*gate+20*(1-gate)
 speed*=.32+.68*ramp(t/6.2)
 y=10-np.cumsum(speed[::-1])[::-1]/120.
 lane=gate*(1.28*np.sin(t*.315)+.75*np.sin(t*.921)) -1.485*(1-gate)
 near=ramp((t-end+.82)/.82);lane+=(t-end)*.622*near
 width=2.7+gate*(.46*np.sin(t*.511)+1.61*np.exp(-((t-107)/4.)**2)+1.15*np.exp(-((t-251)/3.6)**2))
 lag=gate*(.66*np.sin(t*.78)+.39*np.cos(t*.397))
 pos=np.zeros((n,4,3));pos[:,:,2]=[.96,.96,1.55,.756]
 r=np.zeros((n,4,3,3))
 # Reconstruct the two attachment points on the front of the safe, then solve
 # backward for pickup axle positions. A separate lateral pendulum lags the pair.
 drift=gate*(1.28*np.sin(t*.493-1.1)+.66*np.sin(t*1.21))
 drift-=.102*(1-gate)
 drift+=5.77*(t-end)*ramp((t-end+.54)/.54)
 sy=y-12.859
 theta=np.arctan2(road(sy+.5)-road(sy-.5),1)+.11*gate*np.sin(t*.455)
 r[:size,2]=turn(theta)
 pos[:size,2,0]=road(sy)+lane+drift;pos[:size,2,1]=sy
 hook=np.empty((size,2,2,3))
 for k,sign in enumerate((-1,1)):
  hook[:,k,1]=pos[:size,2]+r[:size,2]@np.array([sign,1.67,-1.10])
  x=road(y)+lane+sign*width
  heading=np.arctan2(np.gradient(x),np.gradient(y))
  heading=heading*gate+.031*(1-gate)
  r[:size,k]=turn(heading)
  offset=r[:size,k]@np.array([0.,-2.7,-.51])
  # Local tow angles follow the road tangent. Imposing world X here would stretch cables on bends.
  goal=raw['rope_rest'][k]-.06*(1+np.sin(t*.65+sign))*gate
  theta_tow=heading+np.arcsin(np.clip(((width-1)*sign-drift-.27*gate*np.sin(t*.98))/goal,-.67,.67))
  hx=hook[:,k,1,0]+goal*np.sin(theta_tow)
  hy=hook[:,k,1,1]+goal*np.cos(theta_tow)
  pos[:size,k,0]=hx-offset[:,0]
  mix=ramp((t-end+.36)/.36)
  pos[:size,k,0]+=(x-pos[:size,k,0])*mix
  pos[:size,k,1]=hy-offset[:,1]
  # Lock the incoming velocity on the last few tenths of a second.
  pos[:size,k,1]+=(y-pos[:size,k,1])*mix
  reach=np.sqrt(np.maximum(.01,raw["rope_rest"][k]**2-(pos[:size,k,0]+offset[:,0]-hook[:,k,1,0])**2))
  pos[:size,k,1]=np.minimum(pos[:size,k,1],hook[:,k,1,1]+reach-offset[:,1])
  hook[:,k,0]=pos[:size,k]+offset
 # A cruiser joins in the right lane and closes on the neck of the tow.
 gap=10+gate*(33+19*np.sin(t*.29)+13*np.sin(t*.531)+72*(1-ramp((t-47)/32.)))
 py=y-gap+2.6*(end-t)*ramp((t-end+1.75)/1.75)
 px=road(py)+4.6+gate*(1.2+.81*np.sin(t*.378)+.34*np.sin(t*.83))
 pos[:size,3,0]=px;pos[:size,3,1]=py
 r[:size,3]=turn(np.arctan2(np.gradient(px),np.gradient(py)))
 stop=HIT+len(raw['pos'])
 pos[size:stop]=raw['pos'];r[size:stop]=raw['rot']
 pos[stop:]=pos[stop-1];r[stop:]=r[stop-1]
 dt=np.arange(1,n-stop+1)/120
 for j in (0,1):
  pos[stop:,j,:2]+=dt[:,None]*(raw['pos'][-1,j,:2]-raw['pos'][-2,j,:2])*120.
 # Extend the free ends in the resting state after the solver's last frame.
 def extend(key):
  z=raw[key];v=np.zeros((n,)+z.shape[1:],dtype=z.dtype);v[size:stop]=z;v[stop:]=z[-1];return v
 w={k:extend(k) for k in ('hooks','rope_points','crush','roof_reaction','tension')}
 w['hooks'][:size]=hook
 # Signed cable length and sag, without changing either endpoint.
 path=w['rope_points'];phase=np.linspace(0.,1.,37)[None,None,:,None]
 distance=np.linalg.norm(hook[:,:,0]-hook[:,:,1],axis=2)
 for i in range(0,size,640):
  j=min(i+640,size)
  block=dict(hooks=hook[i:j],rope_points=path[i:j],pos=pos[i:j],rot=r[i:j],rope_rest=raw['rope_rest'])
  recover(block,check=False)
 w['pos']=pos;w['rot']=r;w['time']=(np.arange(n)-size)/120.
 w['wear']=ramp((w['time']*120-events['police_side'])/16.)
 w['damage']=ramp((w['time']*120-events['vault_police_contact']+1)/10.)
 d=np.gradient(pos,axis=0)
 wheel=np.sum(d*r[:,:,:,1],axis=2)/[.4114,.4114,1.,.3514]
 f=size+events['police_lift'];wheel[f:,3]=wheel[f,3]*np.exp(-np.arange(n-f)/149.)
 w['spin']=np.cumsum(wheel,axis=0)
 # Source integration writes out the end of its first substep (36 mm).
 # Absorb that displacement in the approach, without moving any collision pose.
 speed_before=float(np.linalg.norm(pos[size,3]-pos[size-1,3])*HZ)
 reach=ramp((t-end+1.0))
 offset_y=float(raw['pos'][0,3,1])
 pos[:size,3,1]+=reach*offset_y
 # Align wheel phase to the existing collision exposure, spreading the
 # remaining half-step over the last second (well below 1% corrective slip).
 w['spin'][:size,3]+=.5*offset_y*reach/.3514
 speed_after=float(np.linalg.norm(pos[size,3]-pos[size-1,3])*HZ)
 checks.update(seam_mps_before=speed_before,seam_mps_after=speed_after,
               first_solved_step_mps=float(np.linalg.norm(pos[size+1,3]-pos[size,3])*HZ))
 w['events']=debris.build(raw,events);w['events'][:,9]+=HIT
 # Two tow points remain attached until the original solver releases them.
 assert np.array_equal(pos[HIT:HIT+690],raw['pos'][:690])
 assert np.array_equal(path[HIT:HIT+690],raw['rope_points'][:690])
 checks.update(hz=120,first=HIT,seconds=300,collision_samples=690,release=(HIT+1140)/120,
   travel_m=float(pos[-1,0,1]-pos[0,0,1]),max_pre_extension_m=float(np.maximum(0,distance-raw['rope_rest']).max()),
   speeds_max_mps=np.linalg.norm(d[:size]*120,axis=2).max(0).tolist(),
   cable_sha256=hashlib.sha256(path[HIT:HIT+690].tobytes()).hexdigest(),
   source_sha256=hashlib.sha256((Q/'world.npz').read_bytes()).hexdigest())
 return w,checks
if __name__=='__main__':
 w,z=generate();print(z);(D/'evidence/trajectory.json').write_text(json.dumps(z,indent=2)+'\n')
 np.savez_compressed(Q/'path.npz',**{k:v.astype('f')for k,v in w.items()})
