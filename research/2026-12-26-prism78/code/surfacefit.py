"""Estimate local tangent planes in inverse depth. Never filter source RGB."""
from base import *
from coherent import choose
from integrate import solve

def tangents(m,d,part,half=11):
    # Locally affine inverse depth of a plane in pinhole projection. Fit using
    # six weighted moments, with IRLS to reject depths across a step.
    y,x=np.mgrid[:d.shape[0],:d.shape[1]]
    x=(x-d.shape[1]/2)/half;y=(y-d.shape[0]/2)/half
    z=d.cpu().numpy().clip(.5,24.)
    w=m[...,0].cpu().numpy()
    label=part.argmax(-1).cpu().numpy()
    out=z.copy()
    def box(f):return cv.boxFilter(f,cv.CV_64F,(2*half+1,)*2,normalize=False)
    for l in range(6):
        keep=(label==l)&(w>.4)
        if not keep.any():continue
        ok=(w**2)*keep
        for it in range(3):
            inv=1./z
            a=box(ok).clip(1e-6);mx=box(ok*x)/a;my=box(ok*y)/a;mz=box(ok*inv)/a
            xx=box(ok*x*x)/a-mx*mx+.002;yy=box(ok*y*y)/a-my*my+.002
            xy=box(ok*x*y)/a-mx*my
            xz=box(ok*x*inv)/a-mx*mz;yz=box(ok*y*inv)/a-my*mz
            det=(xx*yy-xy*xy).clip(1.e-6)
            pred=1./(mz+(x-mx)*(xz*yy-yz*xy)/det+(y-my)*(yz*xx-xz*xy)/det).clip(.04,2.)
            ok=w*w*keep/(1+((pred-z)/.08)**2)
        diff=(pred-z).clip(-.12,.12)
        out[keep]+=diff[keep]
    return gpu(out)

def sample_car(bundle,V,K,buf,plane=True):
    raw,m,d,part=buf
    depth=tangents(m,d,part)if plane else smooth_depth(smooth_depth(d,m,part),m,part)
    sy,sx=t.where((m[...,0]>.74)&(part.amax(-1)>.84))
    batches=[sample(bundle,V,K,(raw,m,depth,part),(y,x))for y,x in zip(sy.split(8192),sx.split(8192))]
    feat,col,cost,good,prior=[t.cat(a)for a in zip(*batches)]
    out,confidence=choose(feat,col,cost,good,prior,part[sy,sx],t.stack([sx,sy],1))
    scale=gpu([.2,.78,.68,.9,.68,.6])[part[sy,sx].argmax(-1),None]
    frame=raw.clone()
    frame[sy,sx]=t.lerp(prior,out,scale)*m[sy,sx]
    return frame,float(confidence.mean()),depth

def lighting(im,m,parts,old,new,expo):
    x=linear((im/m.clamp_min(.01)).clamp(0,1))
    delta=linear((new/m.clamp_min(.01)).clamp(0,1))-linear((old/m.clamp_min(.01)).clamp(0,1))
    bound=.013+x*.3
    x=x+bound*t.tanh(delta/bound)*(parts[...,1:2]+parts[...,2:3]).clamp(0,1)
    return srgb(x*expo)*m

@t.no_grad()
def run(street):
    start=time.time()
    road,xyz,op,g,c,obs,dirs,v,n,p,labels=setup(street)
    bundle=load_textures(c,False)
    scores={};shots=[]
    for test,j,i,a,q,V,K,vis,w,h in cameras(g,road,xyz,op,street):
        f=cache(street,test,j)
        buf=t.load(f,map_location='cuda',weights_only=True)
        raw,m,d,parts=buf
        im,conf,depth=sample_car(bundle,V,K,buf)
        if test:
            store(scores,'plane'+street,j,test,im,m,parts,vis)
            continue
        old,new,support=t.load(f.with_suffix('.inv'),map_location='cuda',weights_only=True)
        bg=cv.imread(str(HOME/'plates'/street/('%02d.png'%i)))[:,:,::-1]/255.
        mm=m.cpu().numpy()
        sky,gain,stats=solve(xyz,op,V.cpu().numpy(),K.cpu().numpy(),bg,mm[...,0],parts.argmax(-1).cpu().numpy(),d.cpu().numpy(),q['depth'])
        shadow=np.minimum(vis**.79,sky**.64)
        expo=gpu((1/gain).clip(.23,1.1)**.68)
        lit=lighting(im,m,parts,old,new,expo)
        store(scores,'plane'+street,j,False,lit,m,parts,shadow,bg)
        s=stat(i,a,mm,d.cpu().numpy(),shadow,q)
        s.update(mask_id=fp(mm[...,0]>.5),confidence=conf,depth_adjustment_m=float((depth-d).abs()[m[...,0]>.74].mean()))
        shots.append(s)
        t.save([im.cpu(),depth.cpu()],f.with_suffix('.plane'))
    write(street,'plane',start,scores,shots,{})
if __name__=='__main__':run(sys.argv[1])
