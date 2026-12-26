"""One fixed camera preference per visible part, with a regularized surface depth."""
from common import *
from optical import resolve

def atlas(bundle,V,K,buf,protected,paint_only):
    raw,m,d,part=buf
    main=part.argmax(-1)
    inside=(part.amax(-1)>.93)&(m[...,0]>.87)&(main>0)
    if paint_only:inside&=(main==1)
    # Prevent cross-surface smoothing at occluding contours and tyre openings.
    projected=smooth_depth(d,m,part)
    depth=smooth_depth(projected,m,part)
    y,x=t.where(inside)
    segments=[]
    counts=gpu(np.zeros((6,14)))
    total=counts.clone()
    for sy,sx in zip(y.split(12288),x.split(12288)):
        data=sample(bundle,V,K,(raw,m,depth,part),(sy,sx))
        feat,col,cost,valid,base=data
        cover=(valid&(feat[...,4+15]<.98)).float()
        reg=main[sy,sx]
        counts.index_add_(0,reg,cover)
        quality=t.exp(-cost.clamp(0,10)-feat[...,18]*12-feat[...,15]*.5)*cover
        total.index_add_(0,reg,quality)
        segments.append((sy,sx,reg,data))
    mass=total/(counts.amax(1,keepdim=True).clamp_min(1)**.5)
    preference=(mass/mass.amax(-1,keepdim=True).clamp_min(1e-6)).clamp_min(.001)
    out=protected.clone()
    for sy,sx,reg,data in segments:
        feat,col,cost,valid,base=data
        # Keep camera ranking stable inside panels, varying the weights smoothly
        # when a source is missing. No unprojected reference pixels are reused.
        merit=preference[reg].log()*3.-.85*cost-2*feat[...,15]
        prob=merit.masked_fill(~valid,-1e5).softmax(-1)
        rgb=(col*prob[...,None]).sum(1)
        prior=protected[sy,sx]/m[sy,sx]
        support=(valid.sum(-1,keepdim=True).float()/2).clamp_max(1)
        amount=gpu([0.,.88,.72,.90,.72,.65])[reg,None]*support
        out[sy,sx]=(prior+amount*(rgb-prior))*m[sy,sx]
    assert t.equal(out[~inside],protected[~inside]) and t.isfinite(out).all()
    return out,inside
