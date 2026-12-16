"""World-space splats for wet wake and contact spatter. No screen-space sprites."""
import math,numpy as np,moderngl as gl
VS="""#version 330
in vec3 xyz,direction,colour;
in vec2 size;
in float alpha;
uniform mat4 camera;
uniform vec2 res;
out vec2 uv;
out vec4 value;
vec2 derivative(vec3 axis,vec4 pos) {
    vec4 dp=camera*vec4(axis,0.);
    return (dp.xy-dp.w*pos.xy/pos.w)*.5*res/pos.w;
}
void main(){
    vec2 corn=vec2(gl_VertexID%2,gl_VertexID/2)*2.-1.;
    vec4 p=camera*vec4(xyz,1.);
    vec3 x=normalize(direction);
    vec3 y=normalize(cross(x,vec3(.001,0.,1.)));
    vec3 z=cross(x,y);
    mat3x2 J=mat3x2(derivative(x*size.x,p),derivative(y*size.y,p),derivative(z*size.y,p));
    mat2 m=J*transpose(J)+mat2(.33);
    float l=.5*(m[0][0]+m[1][1]);
    float span=length(vec2(.5*(m[0][0]-m[1][1]),m[0][1]));
    vec2 a=normalize(vec2(m[0][1]+.000001,l+span-m[0][0]));
    vec2 b=vec2(-a.y,a.x);
    vec2 q=a*corn.x*sqrt(l+span)+b*corn.y*sqrt(max(.22,l-span));
    p.xy+=5.2*q*p.w/res;
    gl_Position=p;
    uv=corn*2.6;
    value=vec4(colour,alpha);
}
"""
FS="""#version 330
in vec2 uv;
in vec4 value;
layout(location=0) out vec4 frag;
void main(){
    float r=dot(uv,uv);
    if(r>6.6)discard;
    frag=vec4(value.rgb,exp(-.5*r)*value.a);
}
"""
class Wake:
    def __init__(self,g,fb,m):
        self.g=g;self.fb=fb;self.m=m
        self.p=g.program(vertex_shader=VS,fragment_shader=FS)
        self.buf=g.buffer(reserve=30000*12*4)
        self.vao=g.vertex_array(self.p,[(self.buf,'3f 3f 3f 2f 1f /i','xyz','direction','colour','size','alpha')])
        self.p['res'].value=fb.size
        rng=np.random.default_rng(24111)
        life=67
        idx=np.arange(-life,2150,dtype=np.int32)
        self.drops=rng.standard_normal((len(idx),12,4,6)).astype('f')
        self.age=np.repeat(np.arange(life)/120,12*4)
        self.duration=life
        self.chips=[]
        # Impacts release droplets or hot grit only if moving, at the common contact point.
        impulse=m['contact_impulse'][:,0]
        for i in np.nonzero((np.linalg.norm(impulse,axis=1)>20)&(m['contact_kind'][:,0]>=2))[0]:
            v=m['lin_vel'][i,0].copy()
            if np.linalg.norm(v)<2.5:continue
            n=min(17,1+int(np.linalg.norm(impulse[i])/38))
            xyz=m['contact_point'][i,0].copy()
            if m['contact_kind'][i,0]==6:
                if i<124:continue
                xyz[2]=.47
                xyz[1]+=.097
            if m['contact_kind'][i,0]==5:
                local=m['rot'][i,0].T @ (xyz-m['pos'][i,0])
                local[1]=np.clip(local[1],-1.32,1.17)
                local[0]=np.clip(local[0],-.861,.861)
                xyz=m['pos'][i,0]+m['rot'][i,0] @ local
            xyz[2]=max(.024,xyz[2])
            sp=rng.standard_normal((n,3))*[1.58,2.,.86]+v*.29
            sp[:,2]=abs(sp[:,2])+.68
            alive=rng.uniform(.17,.63,n)
            bright=rng.random(n)
            for k in range(n):
                self.chips.append([i,*xyz,*sp[k],alive[k],bright[k]])
        self.chips=np.array(self.chips,'f').reshape(-1,9)
        self.wheels=m['wheel_centres'].reshape(-1,12,3)
        self.v=np.repeat(m['lin_vel'],4,axis=1)
        self.r=np.repeat(m['tyre_radius'],4)
    def run(self,i,v):
        g=self.g;a=self.age
        t=np.maximum(0,i-np.arange(self.duration))
        u=self.drops[i:i+self.duration][::-1].reshape(-1,6)
        w=self.wheels[t]
        vel=self.v[t]
        speed=np.linalg.norm(vel,axis=2)
        touch=(w[:,:,2]-self.r<.081)&(speed>5.)
        count=len(u)
        data=np.empty((count,12),'f')
        data[:,:3]=w.repeat(4,axis=1).reshape(-1,3)
        speed=speed.repeat(4,axis=1).reshape(-1)
        # Each wet contact point emits four expanding kernels per 120 Hz tick.
        data[:,0]+=u[:,0]*(.048+.86*a)
        data[:,1]-=.16+a*(u[:,1]*2.2-.14*speed)
        data[:,2]=.03+abs(u[:,2])*(.037+.78*a)
        data[:,3:6]=vel.repeat(4,axis=1).reshape(-1,3)+u[:,:3]*1.61
        data[:,6:9]=np.array([.65,.72,.749])+u[:,4:5]*.051
        data[:,9]=.110+.53*a
        data[:,10]=.039+.47*a
        data[:,11]=(.049+.017*u[:,3])*np.exp(-4.6*a)*np.minimum(speed/26.,1.)*touch.reshape(-1).repeat(4)
        data=data[data[:,11]>.001]
        c=self.chips
        age=(i-c[:,0])/120.
        ok=(age>=0)&(age<c[:,7])
        if ok.any():
            b=c[ok];age=age[ok]
            emb=np.ones((len(b),12),'f')
            emb[:,:3]=b[:,1:4]+age[:,None]*b[:,4:7];emb[:,2]-=4.905*age*age
            emb[:,3:6]=b[:,4:7];emb[:,5]-=9.81*age
            emb[:,6:9]=np.where(b[:,8:9]<.81,[1.41,.655,.18],[1.12,.96,.72])
            emb[:,9]=.016+.037*b[:,8];emb[:,10]=.002+.005*b[:,8]
            emb[:,11]=.52*(1.-age/b[:,7])
            data=np.concatenate((data,emb[emb[:,2]>0]))
        depth=data[:,:3] @ v[3,:3]+v[3,3]
        order=np.argsort(-depth);order=order[(depth[order]>.4)&(depth[order]<170.)]
        if not len(order):return
        self.p['camera'].write(v.T.astype('f').tobytes())
        self.buf.write(data[order].tobytes())
        self.fb.use();self.fb.depth_mask=False
        g.enable(gl.BLEND);g.blend_func=gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA
        self.vao.render(mode=gl.TRIANGLE_STRIP,vertices=4,instances=len(order))
        g.disable(gl.BLEND);self.fb.depth_mask=True
