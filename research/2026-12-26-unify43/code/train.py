"""Fit one car as a differentiable, view-dependent 3D Gaussian field, in metres."""
from pathlib import Path
import numpy as np,sys,torch as t,gsplat,time,json,math
from torch.nn import functional as F
from PIL import Image
def gpu(q):return t.as_tensor(q,device='cuda',dtype=t.float32)
def raster(x,radii,quat,alpha,rgb,V,K,w,h,bg=None,mode='RGB'):
    a,b,_=gsplat.rasterization(x,quat,radii,alpha,rgb,V[None].contiguous(),K[None].contiguous(),width=w,height=h,packed=False,
           near_plane=.1,far_plane=23.,rasterize_mode='antialiased',backgrounds=bg,render_mode=mode)
    return a[0],b[0]
def camera(deg,dist=7.6,down=.14,height=1.54):
    a=np.deg2rad(deg);s,c=np.sin(a),np.cos(a);p,q=np.sin(down),np.cos(down)
    V=np.eye(4);V[:3,:3]=[[c,0,-s],[p*s,-q,p*c],[-q*s,-p,-q*c]]
    V[:3,3]=[0,q*height-p*dist,q*dist+p*height]
    return gpu(V)
def main(source,dest,n,steps,style,seed):
    t.manual_seed(seed);rng=np.random.default_rng(seed)
    start=time.time();dest.mkdir(exist_ok=True,parents=True)
    q=np.load(source/'pts.npz');tr=q['train'].tolist();te=q['test'].tolist()
    assert not set(tr).intersection(te)
    P=t.nn.Parameter
    picks=rng.choice(len(q['xyz']),n,replace=False)
    x=gpu(q['xyz'][picks]);col=gpu(q['color'][picks])/255
    radi=(gpu(q['radius'][picks])*.53).clamp(.004,.014)[:,None]
    poses=gpu(np.linalg.inv(q['pose']));Ks=gpu(q['K'])
    ims={i:gpu(np.asarray(Image.open(source/f'{i:03}.png')).copy())/255 for i in tr}
    pos=P(t.zeros_like(x));quat=P(gpu([[1,0,0,0]]).expand(n,4).contiguous());logr=P(t.zeros_like(x))
    opacity=P(t.full((n,),-1.1,device='cuda'))
    dc=P(t.logit(col.clamp(.01,.99)))
    correction=P(t.zeros((len(poses),6),device='cuda'));sh=P(t.zeros((3,n,3),device='cuda'))
    color_gain=P(t.zeros((len(poses),3),device='cuda'))
    groups=[dict(params=[dc],lr=.036),dict(params=[opacity],lr=.044),dict(params=[quat],lr=.006),
            dict(params=[pos],lr=.023),dict(params=[logr],lr=.016)]
    if style!='fixed':groups.append(dict(params=[correction],lr=.00086))
    directional=style in ['dir','sharp']
    if directional:groups+= [dict(params=[sh],lr=.010),dict(params=[color_gain],lr=.0014)]
    opt=t.optim.Adam(groups,eps=1e-10,fused=True)
    def pose(i):
        a,b,c=correction[i,:3].unbind();z=a*0
        skew=t.stack([z,-c,b,c,z,-a,-b,a,z]).reshape(3,3)
        R=t.eye(3,device='cuda')+skew+0.5*skew@skew
        return t.cat([R@poses[i,:3]+F.pad(correction[i,3:,None],(3,0)),poses[i,3:]],0)
    def body(V):
        v=(dc+(sh*(-V[2,:3])[:,None,None]).sum(0)) if directional else dc
        return x+pos*radi,radi*logr.clamp(-2.7,1.).exp(),quat,opacity.sigmoid(),v.sigmoid()
    hist=[]
    @t.no_grad()
    def preview(j):
        for l,a in enumerate([0,45,90,135,180,-90]):
            v=camera(a,6.45,.09)
            y,m=raster(*body(v),v,gpu([[720,0,400],[0,720,230],[0,0,1]]),800,510)
            im=t.cat([y,m],-1)
            Image.fromarray((im.clamp(0,1)*255).round().byte().cpu().numpy()).save(dest/f'{l+1:02}.png')
    print('started',style,steps,n,flush=True)
    for j in range(steps):
        if not j%len(tr):sequence=rng.permutation(tr)
        if j in [int(steps*.56),int(steps*.84)]:
            for g in opt.param_groups:g['lr']*=.42
        i=int(sequence[j%len(tr)]);im=ims[i];a=im[...,3:];ref=im[...,:3]*a
        V=pose(i)
        opt.zero_grad(set_to_none=True)
        vals=body(V)
        y,c=raster(*vals,V,Ks[i],640,480)
        y=y*color_gain[i].clamp(-.18,.18).exp()
        loss=((y-ref).square()+1e-5).sqrt().mean()+.37*(c-a).abs().mean()+.00022*pos.square().mean()+.00003*logr.square().mean()+.008*correction.square().mean()+.01*color_gain.square().mean()
        if style=='sharp' and j>1000:
            diff=y-ref
            loss=loss+.135*((diff[1:]-diff[:-1]).abs().mean()+(diff[:,1:]-diff[:,:-1]).abs().mean())+.00045*vals[3].mean()
        loss.backward();opt.step()
        if j in (0,249,999) or (j+1)%1000==0 or j==steps-1:
            v=[j+1,round(loss.item(),6),round(time.time()-start,2)]
            if not np.isfinite(v[1]):raise ValueError('nonfinite')
            print(v,flush=True);hist.append(v)
    preview(steps)
    with t.no_grad():
        p,r,rot,alpha,_=body(poses[tr[0]])
        dat=dict(x=p,r=r,quat=F.normalize(rot),opacity=alpha,dc=dc,sh=sh,gain=color_gain,correction=correction)
        np.savez(dest/'model.npz',**{k:v.cpu().numpy() for k,v in dat.items()})
        qas=[]
        for i in te:
            V=poses[i]
            y,c=raster(*body(V),V,Ks[i],640,480)
            a=gpu(np.array(Image.open(source/f'{i:03}.png')))/255
            mask=a[...,3];orig=a[...,:3]*mask[...,None]
            s=(c[...,0]>.5);m=mask>.5
            err=(orig-y).abs().mean(-1)
            qas.append(dict(index=i,mask_iou=float((s&m).sum()/(s|m).sum()),masked_mae=float((err[m]).mean()*255),mean_alpha=float(c[...,0][m].mean())))
    (dest/'train.json').write_text(json.dumps(dict(seed=seed,steps=steps,mode=style,count=n,history=hist,held_out=qas,
        seconds=round(time.time()-start,2),version=gsplat.__version__,torch=str(t.__version__)),indent=1)+'\n')
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]),int(sys.argv[3]),int(sys.argv[4]),sys.argv[5],int(sys.argv[6]))
