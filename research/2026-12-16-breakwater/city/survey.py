"""Photograph the original two-bank set from calibrated poses, fuse RGB-D observations."""
from pathlib import Path
from random import Random
import moderngl as gl,numpy as np,cv2 as cv,json,sys
root=Path(__file__).resolve().parent
cv.setNumThreads(1)
names=['freight','marine','glass','flats','foundry','boxes']
def architecture():
    # Each wall has a separate occlusion surface. Set coordinates are metres, +Z up.
    rng=Random(314159)
    quads=[]
    def box(x,y,z,sx,sy,h,mat,bright=1.,repeat=1.):
        a,b=sx/2,sy/2
        v=np.array([(x-a,y-b,z),(x+a,y-b,z),(x+a,y+b,z),(x-a,y+b,z)])
        v=np.vstack((v,v+[0,0,h]))
        for side,idx in enumerate([[0,1,5,4],[1,2,6,5],[2,3,7,6],[3,0,4,7],[4,5,6,7]]):
            scale=[.68,.94,.86,.81,.90][side]*bright
            w=sx if side%2==0 else sy
            u0=rng.uniform(.0,.72)
            ww=max(.10,min(2.8,w/(48 if mat!=5 else 34)))
            uv=np.array([[u0,repeat],[u0+ww,repeat],[u0+ww,0],[u0,0]])
            quads.append(np.column_stack((v[idx],uv,np.full(4,mat if side!=4 else -1),np.full(4,scale))))
    for sign in [-1,1]:
        # Broken shoreline, piers, break-bulk sheds, dry docks. Keep the flyover clear.
        for y in range(-204,640,32):
            x=rng.uniform(47,76) + (13 if sign==1 and y>145 else 0)
            box(sign*(x+88),y,-10.,176,32.05,4.35,1,.55)
            for t in [-11,-3,5,13]:
                box(sign*(x-.6),y+t,-9,1.22,1.45,3.67,0,.47)
            for j in range(rng.randint(1,4)):
                box(sign*(x+5+j*3.0),y+rng.uniform(-3,3),-5.64,2.5,rng.choice([12.2,24.4]),2.62*rng.randint(1,4),5,.82)
        for line,(dist,near,far,low,high) in enumerate([(96,23,61,9,23),(154,25,44,18,47),(219,17,41,34,114),(309,24,49,51,156)]):
            y=-237.
            while y<616:
                size=rng.uniform(near,far)
                x=sign*(dist+rng.uniform(-10,13))
                h=rng.uniform(low,high)
                w=rng.uniform(18,35)
                if rng.random()<.14:
                    y+=size;continue
                mat=rng.choice([0,1,4]) if not line else rng.choice([3,2,3,2,4] if line==1 else [2,3])
                b=rng.uniform(.70,1.11)
                box(x,y,-5.6,w,size,h,mat,b,max(1,round(h/24)))
                if line and rng.random()>.32:
                    box(x+sign*2,y,-5.6+h,w*.71,size*.87,h*.142,mat,b*.9)
                for k in range(2):
                    box(x+rng.uniform(-5,5),y+size*.29*(2*k-1),-5.6+h,4.5,3.5,2.16,0,.69)
                y+=size+rng.uniform(3,18)
    for y in (-212,591):
        for x in range(-68,77,26):
            h=rng.uniform(20,92)
            box(x,y,-6.,23.,27.,h,rng.choice([2,3]),.95,max(1,round(h/28)))
    return np.stack(quads).astype('f')
def unit(x):return x/np.linalg.norm(x)
def cameras():
    frames=[]
    for bank in [-1,1]:
        for y in range(-80,423,25):
            for elev,dy in [(5,-72),(10,55),(21,0),(2,16),(14,-139),(6,150)]:
                eye=np.array([bank*(6+14*np.sin(y*.018+dy*.12)),y,elev])
                dst=np.array([bank*94,y+dy,17 if elev>5 else 9])
                frames.append((eye,dst))
    for sign in [-1,1]:
        for x in [-45,-18,0,21,37]:
            frames.append((np.array([0.,126+sign*118,7]),np.array([x,126+sign*325.,24])))
    view=[]
    for e,look in frames:
        z=unit(look-e);x=unit(np.cross(z,[0,0,1]));y=np.cross(z,x)
        r=np.eye(4);r[:3,:3]=np.stack([x,y,z]);r[:3,3]=-r[:3,:3] @ e
        view.append(r)
    return np.array(view,'f')

VS="""#version 330
in vec3 xyz;
in vec2 uv;
in float layer,gain;
out vec2 st;
flat out float index,g;
uniform mat4 eye;
uniform vec2 focus;
out float dist;
void main(){
    vec3 w=(eye*vec4(xyz,1.)).xyz;
    gl_Position=vec4(w.xy*focus,w.z*1.001-2.001,w.z);
    st=uv;index=layer;g=gain;dist=w.z;
}"""
FS="""#version 330
uniform sampler2DArray walls;
in vec2 st;
flat in float index,g;
in float dist;
layout(location=0) out vec4 rgba;
layout(location=1) out float z;
void main(){
    z=dist;
    vec3 surface=index<0.?vec3(.32,.35,.36):texture(walls,vec3(st,index)).rgb;
    surface*=g*(.73+.27*smoothstep(.0,.17,1.-fract(st.y)));
    rgba=vec4(surface,1.);
}"""
def record(out):
    out.mkdir(parents=True,exist_ok=True)
    ctx=gl.create_standalone_context(require=330,**({'backend':'egl'} if sys.platform=='linux' else {}))
    render=ctx.program(vertex_shader=VS,fragment_shader=FS)
    geo=architecture()
    tri=geo[:,[0,1,2,0,2,3]]
    vao=ctx.vertex_array(render,[(ctx.buffer(tri.tobytes()),'3f 2f 1f 1f','xyz','uv','layer','gain')])
    frames=[]
    for name in names:
        a=cv.imread(str(root/'photography'/(name+'.png')))
        assert a is not None and a.shape==(640,1792,3)
        if name=="freight":a=cv.resize(a[108:460],(1792,640))
        if name=="boxes":a=cv.resize(a[82:],(1792,640))
        if name=="marine":a=cv.resize(a[61:601],(1792,640))
        frames.append(cv.cvtColor(a,cv.COLOR_BGR2RGB))
    wall=ctx.texture_array((1792,640,len(names)),3,np.stack(frames).tobytes())
    wall.build_mipmaps();wall.anisotropy=8;wall.use(0);render['walls'].value=0
    w,h=768,384;f=496.
    render['focus'].value=(2*f/w,2*f/h)
    rgba=ctx.texture((w,h),4)
    depth=ctx.texture((w,h),1,dtype='f4')
    fb=ctx.framebuffer([rgba,depth],ctx.depth_renderbuffer((w,h)))
    ctx.enable(gl.DEPTH_TEST)
    poses=cameras()
    K=np.array([[f,0,w/2],[0,f,h/2],[0,0,1]],'f')
    yy,xx=np.mgrid[:h,:w]
    rays=np.stack([(xx+.5-w/2)/f,(yy+.5-h/2)/f,np.ones_like(xx)],-1).astype('f')
    take=[];seen=[];gathered=[]
    for i,m in enumerate(poses):
        fb.use();fb.clear(0,0,0,0)
        render['eye'].write(m.T.copy().tobytes());vao.render()
        a=np.frombuffer(rgba.read(),'u1').reshape(h,w,4)
        z=np.frombuffer(depth.read(),'f').reshape(h,w)
        cv.imwrite(str(out/f'{i:04}.png'),a[:,:,[2,1,0,3]],[cv.IMWRITE_PNG_COMPRESSION,1])
        if i%11==4:continue
        # Calibrated depth unprojection, voxel pooling below. Never sample held-out views.
        valid=(a[:,:,3]>0)&(z>1.)&(z<750)&((xx+i)%3==0)&((yy+2*i)%3==0)
        points=(rays[valid]*z[valid,None]-m[:3,3]) @ m[:3,:3]
        gathered.append(np.column_stack((points,a[valid,:3]/255.,z[valid]/f)).astype('f'))
    pts=np.vstack(gathered)
    spacing=np.select([abs(pts[:,0])<119,abs(pts[:,0])<200],[.235,.46],.78).astype('f')
    key=np.floor(pts[:,:3]/spacing[:,None]).astype('int64')+5000
    codes=(key[:,0]*13000+key[:,1])*13000+key[:,2]
    _,ids,inv=np.unique(codes,return_index=True,return_inverse=True)
    num=np.bincount(inv)
    fused=np.stack([np.bincount(inv,weights=col)/num for col in pts.T],1).astype('f')
    width=np.maximum(spacing[ids]*.86,fused[:,6]*1.23)
    np.savez(out/'pool.npz',samples=fused,scale=width,views=poses,K=K)
    print(len(geo),'walls',len(poses),'cameras',len(pts),'observations',len(fused),'seeds',flush=True)
    np.savez_compressed(root/'cameras.npz',views=poses,K=K,holdout=np.where(np.arange(len(poses))%11==4)[0])
if __name__=='__main__':record(Path(sys.argv[1]))
