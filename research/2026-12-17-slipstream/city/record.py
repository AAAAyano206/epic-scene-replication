"""Helsinki 2017 survey to calibrated harbour views and fused 3D Gaussian seeds."""
from pathlib import Path
import numpy as np, cv2 as cv, zipfile,re,json,sys,moderngl as gl,os,math
cv.setNumThreads(1)
home=Path(__file__).resolve().parent
def files(raw,level):
    with zipfile.ZipFile(raw/'survey.zip') as z:
        for name in z.namelist():
            if not name.startswith('672496') or '_L'+str(level)+'_' not in name or not name.endswith('.obj'):continue
            data=z.read(name).replace(b'\r',b'')
            v=np.fromstring(b' '.join(re.findall(rb'^v ([^\n]+)',data,re.M)),sep=' ',dtype='f').reshape(-1,3)
            st=np.fromstring(b' '.join(re.findall(rb'^vt ([^\n]+)',data,re.M)),sep=' ',dtype='f').reshape(-1,2)
            faces=re.findall(rb'^f ((?:\d+/\d+ ){2}\d+/\d+)$',data,re.M)
            if not faces:continue
            idx=np.fromstring(b' '.join(faces).replace(b'/',b' '),sep=' ',dtype=np.int32).reshape(-1,2)-1
            uv=st[idx[:,1]];uv[:,1]=1-uv[:,1]
            geom=v[idx[:,0]]; geom[:,:2]-=[6000.,4000.]
            image=cv.imdecode(np.frombuffer(z.read(name[:-4]+'_0.jpg'),'u1'),cv.IMREAD_COLOR)
            yield geom,uv,image
def mapview(raw):
    d=1200
    img=np.zeros((d,d,3),'u1');height=np.zeros((d,d),'f')
    for v,st,im in files(raw,18):
        p=v.reshape(-1,3,3).mean(1)
        uv=st.reshape(-1,3,2).mean(1)
        xy=(p[:,:2]*((d-1)/1000.)).astype(int).clip(0,d-1)
        px=(uv*np.array(im.shape[1::-1])).astype(int).clip(0,np.array(im.shape[1::-1])-1)
        x,y=xy.T
        img[y,x]=im[px[:,1],px[:,0]]
        np.maximum.at(height,(y,x),p[:,2])
    print(height.min(),height.max(),np.mean(height>0.))
    h=cv.dilate(height,np.ones((5,5),'u1'))
    v=np.clip(h*6,0,255).astype('u1')
    color=cv.applyColorMap(v,cv.COLORMAP_VIRIDIS)
    color[h<.45]=(126,53,9)
    for n in range(0,1000,100):
        u=round(n*d/1000.)
        cv.line(color,(u,0),(u,d),(102,84,70))
        cv.line(color,(0,u),(d,u),(102,84,70))
    cv.imwrite(str(raw/'overview.jpg'),color[::-1])
if __name__=='__main__' and sys.argv[1]=='map':mapview(Path(sys.argv[2]))

root=home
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
    float luminance=dot(surface,vec3(.213,.715,.072));
    surface=mix(surface,vec3(luminance),.29)*vec3(.94,.98,1.03);
    surface=(surface-.38)*.94+.38;
    surface*=g;
    rgba=vec4(surface,1.);
}"""
def record(raw,out):
    out.mkdir(parents=True,exist_ok=True)
    ctx=gl.create_standalone_context(require=330,**({'backend':'egl'} if sys.platform=='linux' else {}))
    render=ctx.program(vertex_shader=VS,fragment_shader=FS)

    # The route opens a fictional channel following the measured diagonal street.
    # Keep each bank in its own rigid coordinate system, without stretching buildings.
    total=0
    draws=[]
    pictures=[];vertices=[]
    def batch():
        if not vertices:return
        merged=np.vstack(vertices)
        v=ctx.vertex_array(render,[(ctx.buffer(merged.tobytes()),'3f 2f 1f 1f','xyz','uv','layer','gain')])
        wall=ctx.texture_array((640,640,len(pictures)),3,np.stack(pictures).tobytes(),alignment=1)
        wall.build_mipmaps();wall.anisotropy=4
        draws.append((wall,v)); pictures.clear();vertices.clear()
    a=.575
    basis=np.array([[math.sin(a),math.cos(a)],[-math.cos(a),math.sin(a)]],dtype='f')
    lo=np.array([1e3]*3);hi=-lo
    for v,uv,tex in files(raw,20):
        v[:,:2]=(v[:,:2]-[481.,704.]) @ basis
        v[:,1]+=151.
        v[:,2]-=17.6
        for side in [-1,1]:
            signed=side*v[:,0]
            mask=((signed>=0.)&(signed<290.)&(v[:,1]>-385.)&(v[:,1]<680.)&(v[:,2]>-16.5)).reshape(-1,3).all(1)
            if not mask.any():continue
            idx=np.repeat(mask,3)
            q=v[idx].copy()
            q[:,0]+=side*(66. if side<0. else 77.)
            lo=np.minimum(lo,q.min(0));hi=np.maximum(hi,q.max(0))
            total+=len(q)//3
            vertices.append(np.column_stack((q,uv[idx],np.full(len(q),len(pictures),'f'),np.ones(len(q),'f'))).astype('f'))
            pictures.append(cv.resize(tex,(640,640),interpolation=cv.INTER_AREA if tex.shape[0]>640 else cv.INTER_LINEAR)[:,:,::-1])
            if len(pictures)>=80:batch()
    batch();assert total>20000
    print('geometry',total,lo,hi,len(draws),flush=True)
    render['walls'].value=0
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
        render['eye'].write(m.T.copy().tobytes())
        for walls,vao in draws:
            walls.use(0);vao.render()
        if not i%25:print('survey',i,flush=True)
        a=np.frombuffer(rgba.read(),'u1').reshape(h,w,4)
        z=np.frombuffer(depth.read(),'f').reshape(h,w)
        cv.imwrite(str(out/f'{i:04}.png'),a[:,:,[2,1,0,3]],[cv.IMWRITE_PNG_COMPRESSION,1])
        if i%11==4:continue
        # Calibrated depth unprojection, voxel pooling below. Never sample held-out views.
        valid=(a[:,:,3]>0)&(z>1.)&(z<750)&((xx+i)%3==0)&((yy+2*i)%3==0)
        points=(rays[valid]*z[valid,None]-m[:3,3]) @ m[:3,:3]
        gathered.append(np.column_stack((points,a[valid,:3]/255.,z[valid]/f)).astype('f'))
    pts=np.vstack(gathered)
    spacing=np.select([abs(pts[:,0])<119,abs(pts[:,0])<200],[.235,.42],.71).astype('f')
    key=np.floor(pts[:,:3]/spacing[:,None]).astype('int64')+5000
    codes=(key[:,0]*13000+key[:,1])*13000+key[:,2]
    _,ids,inv=np.unique(codes,return_index=True,return_inverse=True)
    inv=inv.ravel()
    num=np.bincount(inv)
    fused=np.stack([np.bincount(inv,weights=col)/num for col in pts.T],1).astype('f')
    width=np.maximum(spacing[ids]*.86,fused[:,6]*1.23)
    np.savez(out/'pool.npz',samples=fused,scale=width,views=poses,K=K)
    print(total,'triangles',len(poses),'cameras',len(pts),'observations',len(fused),'seeds',flush=True)
    np.savez_compressed(root/'cameras.npz',views=poses,K=K,holdout=np.where(np.arange(len(poses))%11==4)[0])
    data=dict(triangles=total,blocks=16,raw_level=20,raw_origin=[25490000,6668000,0],survey_size_m=[1000,1000],
            range_min=lo.tolist(),range_max=hi.tolist(),total_views=len(poses),observations=len(pts),seeds=len(fused))
    (root/'survey.json').write_text(json.dumps(data,indent=2)+'\n')
if __name__=='__main__' and sys.argv[1]=='build':record(Path(sys.argv[2]),Path(sys.argv[3]))
