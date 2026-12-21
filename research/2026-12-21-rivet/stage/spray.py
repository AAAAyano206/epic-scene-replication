"""Analytic droplet clouds advected from previous world positions, no frame history."""
import numpy as np
import moderngl as gl
VERT="""#version 330
uniform mat4 vp;
in vec3 xyz;
in vec2 uv;
in vec4 rgba;
out vec2 t;
out vec4 tint;
void main(){gl_Position=vp*vec4(xyz,1.);t=uv;tint=rgba;}
"""
FRAG="""#version 330
in vec2 t;
in vec4 tint;
out vec4 col;
void main(){
 float x=max(0.,1.-dot(t,t));
 col=vec4(tint.rgb,tint.a*x*x);
}
"""
class Mist:
 def __init__(self,c):
  self.ctx=c
  self.p=c.program(vertex_shader=VERT,fragment_shader=FRAG)
  self.vbo=c.buffer(reserve=6*36*8192)
  self.vao=c.simple_vertex_array(self.p,self.vbo,'xyz','uv','rgba')
  self.sources=None
 def sample(self,w):
  p=w['pos'];r=w['rot'];v=np.gradient(p,axis=0)*120
  rng=np.random.default_rng(2001);rows=[]
  hit=6433*5
  for k in range(4):
   for s in [-1,1]:
    idx=np.arange(-72,len(p),3)
    if k==3:idx=idx[(idx<hit+90)&(idx>7200)]
    if k==2:idx=idx[idx<hit+1700]
    j=np.maximum(0,idx)
    off=[s*(1.52 if k==2 else .88),-1.68,0]
    a=p[j,k]+r[j,k]@off+v[j,k]*np.minimum(idx[:,None],0)/120
    n=len(j);a[:,2]=.09
    a[:,:2]+=rng.normal(0.,.105,(n,2))
    drift=v[j,k]*.22+rng.normal(0.,.68,(n,3))
    drift[:,2]=rng.uniform(.28,1.04,n)
    opacity=rng.uniform(.061,.128,n)*(.72 if k==2 else 1.)*np.clip(np.linalg.norm(v[j,k,:2],axis=1)/25.,0.,1.4)
    color=[.80,.797,.764] if k==2 else [.807,.844,.866]
    rows.append(np.column_stack((idx,a,drift,rng.uniform(.42,.88,n),opacity,np.tile(color,(n,1)))))
  # Tail of the yellow bollard impact in the preceding insert.
  n=118
  rows.append(np.column_stack((rng.integers(-17,0,n)+hit,rng.normal([-1.78,-4.67,.19],[.52,.32,.083],(n,3)),
          rng.normal([0,4.1,1.8],[2.35,1.3,.68],(n,3)),rng.uniform(.51,1.08,n),rng.uniform(.062,.14,n),np.tile([.61,.535,.44],(n,1)))))
  # Road spray at the contact patch. The roof load is read at 120 Hz.
  loads=w['roof_reaction'].sum(axis=1)
  for tick in range(hit+70,hit+556):
   speed=np.linalg.norm(v[tick,3,:2])
   force=max(0.,loads[tick])
   if not force and tick-hit not in (72,124):continue
   amount=min(100,round(5*np.log1p(force/1800.)*min(1.,speed/14.))) if force else 64
   if amount<=0:continue
   origin=p[tick,3].copy();origin[2]=.033
   sign=(-1 if tick-hit==72 else 1)
   origin[0]+=sign*.48
   src=origin+rng.normal(0.,[.22,.52,.016],(amount,3))
   drift=rng.normal([.4*sign,speed*.26,.86],[1.25,1.4,.51],(amount,3))
   drift[:,2]=np.maximum(.08,drift[:,2])
   rows.append(np.column_stack((np.full(amount,tick),src,drift,rng.uniform(.28,.79,amount),
    rng.uniform(.014,.049,amount),np.tile([.705,.699,.666],(amount,1)))))
  v=np.vstack(rows);self.sources=v[np.argsort(v[:,0])]
 def draw(self,w,i,eye,aim,pv,buf):
  if self.sources is None:self.sample(w)
  f=self.sources
  f=f[np.searchsorted(f[:,0],i-145):np.searchsorted(f[:,0],i+1)]
  age=(i-f[:,0])/120.
  live=(age>=0)&(age<f[:,7])
  f=f[live];age=age[live,None];phase=age/f[:,7:8]
  center=f[:,1:4]+f[:,4:7]*age
  center[:,2]-=.31*age[:,0]**2
  radius=.095+age*1.62
  alpha=f[:,8:9]*(1.-phase)**1.65
  v=aim-eye;v/=np.linalg.norm(v)
  right=np.cross(v,[0.,0.,1.]);right/=np.linalg.norm(right)
  up=np.cross(right,v)
  uv=np.array([[-1,-1],[1,-1],[1,1],[-1,-1],[1,1],[-1,1]])
  offsets=uv @ np.stack([right*1.61,up*.83])
  pos=center[:,None,:]+radius[:,None,:]*offsets[None,:,:]
  order=np.argsort(center@v)[::-1]
  data=np.column_stack((pos[order].reshape(-1,3),np.tile(uv,(len(f),1)),np.repeat(np.column_stack((f[:,9:],alpha))[order],6,axis=0))).astype('f')
  self.p['vp'].write(np.ascontiguousarray(pv.T,'f').tobytes())
  self.vbo.write(data.tobytes())
  self.ctx.enable(gl.BLEND);self.ctx.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
  buf.depth_mask=False;self.vao.render(vertices=len(data));buf.depth_mask=True
  self.ctx.disable(gl.BLEND)
