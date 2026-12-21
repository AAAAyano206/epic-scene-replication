"""Deterministic secondary fragments in the scene depth buffer. Time in seconds."""
import numpy as np
def build(w,e):
 p,r=w['pos'],w['rot']
 v=np.gradient(p,axis=0)*120
 rng=np.random.default_rng(14022);records=[]
 def emit(f,k,offset,n,kind,energy):
  if not n:return
  x=p[f,k]+r[f,k] @ np.array(offset)
  x[2]=max(x[2],.043)
  scatter=rng.normal(0.,1.,(n,3))
  origins=x+rng.normal([0,0,0],[.07,.095,.013],(n,3))
  u=v[f,k]*rng.uniform(.18,.81,(n,1))+scatter*[2.1,2.7,1.8]*energy
  u[:,2]=abs(scatter[:,2])*1.25*energy+.17
  if kind==0:
   life=rng.uniform(.079,.39,n);sizes=rng.uniform(.004,.014,n)
  else:
   life=rng.uniform(3.6,6.3,n);sizes=rng.uniform(.008,.028 if kind==1 else .068,n)
  records.append(np.column_stack([origins,u,life,sizes,np.full(n,kind),np.full(n,f)]))
 for i in range(min(len(p),990)):
  if p[i,2,2]<1.84 and np.linalg.norm(v[i,2,:2])>3.2:
   for sign in (-1,1):
    emit(i,2,(1.61*sign,-1.63,-1.53),rng.poisson(1.34),0,.61)
  if i==e['vault_police_contact']:
   emit(i,3,(-.91,.44,.22),74,1,1.57)
   emit(i,3,(-.9,.35,-.14),14,2,1.58)
   emit(i,3,(-.9,.24,-.38),108,0,1.83)
  if i==e['roof_contact']or i==e['police_side']:
   for y in [-1.14,.3,1.12]:
    emit(i,3,(.75,y,.39),59,1,1.35)
    emit(i,3,(.85,y,.43),8,2,1.44)
    emit(i,3,(.82,y,.48),55,0,1.2)
  if e['roof_contact'] and i>=e['roof_contact'] and np.linalg.norm(v[i,3,:2])>.6:
   for j in [-1,1]:
    emit(i,3,(j*.61,-.76,.69-w['crush'][i,int(j>0)]),rng.poisson(np.linalg.norm(v[i,3,:2])*.17),0,.72)
 # Split a fraction of tempered side-window granules at their first
 # pavement contact. Work in metres and seconds and keep the ground plane.
 parent=np.vstack(records)
 glass=np.flatnonzero((parent[:,8]==1)&(parent[:,7]>.018))
 children=[]
 for k in glass:
  a=parent[k];t=(a[5]+np.sqrt(a[5]**2+19.62*a[2]))/9.81
  frame=int(np.ceil(a[9]+120*t))
  if frame>=689:continue
  # End the parent precisely when the child trajectories begin.
  a[6]=(frame-a[9]-.5)/120.
  drift=a[3:5]*.41;impulse=rng.normal(size=2)*.85
  for direction in (-1.,1.):
   child=a.copy();child[:2]+=a[3:5]*t;child[2]=.009
   child[3:5]=drift+direction*impulse;child[5]=rng.uniform(.32,1.32)
   child[6:8]=[5.9,a[7]*.7071];child[9]=frame
   children.append(child)
 return np.vstack([parent,np.asarray(children)]) if children else parent
def batch(events,frame,eye):
 age=(frame-events[:,9])/120.
 live=(age>=0)&(age<events[:,6])
 if not live.any():return
 src=events[live];t=age[live];g=9.81
 x=src[:,:3];v=src[:,3:6];life=src[:,6];scale=src[:,7];kind=src[:,8]
 end=(v[:,2]+np.sqrt(np.maximum(0,v[:,2]**2+2*g*x[:,2])))/g
 dt=np.maximum(t-end,0)
 speed=np.linalg.norm(v[:,:2],axis=1)
 coast=np.minimum(speed/7.5,dt)
 flight=t-dt+coast*.61-2.28*coast**2/np.maximum(speed,.4)
 pos=x+v*flight[:,None]
 pos[:,2]=np.maximum(x[:,2]+v[:,2]*t-.5*g*t*t,.008)+np.maximum(.32*(end*g-v[:,2])*dt-.5*g*dt**2,0.)
 hot=kind==0
 keep=(~hot)|(dt<.023)
 if not keep.any():return
 shine=np.clip(.53+np.cos(src[:,0]*100+np.minimum(t,end)*30)*.26,.25,.84)
 rgb=shine[:,None]*np.array([.76,.89,.94])
 rgb[kind==2]=rgb[kind==2]*.182
 rgb[hot]=np.column_stack([np.full(hot.sum(),1.59),1.-.67*t[hot]/life[hot],.31-.25*t[hot]/life[hot]])
 # Small trails model luminous particles during one short exposure.
 angle=src[:,0]*87.+np.minimum(t,end)*(14.+6.*np.sin(src[:,1]*8.))
 a=np.column_stack([np.cos(angle),np.sin(angle),np.where(dt>0,.01,.17)])*scale[:,None]
 a[hot]=((v[hot]-eye[None])*np.array([.0034,.0034,.0034]))
 a[hot,2]-=g*t[hot]*.0034
 b=np.column_stack([np.zeros(len(t)),.56*scale,np.where(dt>0,.002,scale*.85)])
 pts=np.stack([pos-a-b,pos+a-b,pos+b],axis=1)[keep].reshape(-1,3)
 return np.column_stack([pts,np.tile([0,0,1,0,0,39],(len(pts),1)),np.repeat(rgb[keep],3,axis=0)]).astype('f')
