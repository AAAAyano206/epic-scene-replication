"""Fit a short, real street sequence. No reference images or depth from testing views accepted."""
from pathlib import Path
import sys,json,time,math,hashlib
import numpy as np
import torch as t
from torch.nn import functional as F
from PIL import Image
import gsplat

def main(arc,folder,mode,n,steps,seed=3701):
    t.manual_seed(seed);np.random.seed(seed);rng=np.random.default_rng(seed)
    folder.mkdir(parents=True,exist_ok=True)
    def gpu(x):return t.tensor(x,dtype=t.float32,device='cuda')
    d=np.load(arc/'scene.npz')
    tr=d['train'].tolist();te=d['test'].tolist()
    assert not set(d['frame']).intersection(te)
    assert set(map(int,(k.stem for k in (arc/'train').glob('*.jpg'))))==set(tr)
    assert not (arc/'test').exists()
    K=gpu(d['K']);T=gpu(d['T']);ids=d['ids']
    images={i:gpu(np.array(Image.open(arc/'train'/('%02d.jpg'%i)).convert('RGB')))/255. for i in tr}
    # Width 800 and height 600. No blank or self-predicted holdout used for optimization.
    valid=np.where(d['xyz'][:,2]>.35)[0]
    pick=rng.choice(valid,size=min(n,len(valid)),replace=False)
    xyz=gpu(d['xyz'][pick]);color=gpu(d['color'][pick])/255.
    footprint=gpu(d['scale'][pick]).clamp(.003,.85)
    s0=(footprint*.61).unsqueeze(1).expand(-1,3).contiguous()
    if mode in ('ground','sky','clear'):
        g=np.load(arc/'ground.npz')
        assert set(g['frame']).issubset(tr) and len(g['xyz'])>0
        xyz=t.cat([xyz,gpu(g['xyz'])])
        color=t.cat([color,gpu(g['color'])/255.])
        s0=t.cat([s0,(gpu(g['scale']).clamp(.003,.85)*.61)[:,None].expand(-1,3)])
    count=len(xyz)
    basecolor=t.logit(color.clamp(.005,.995));one=gpu([[1.,0.,0.,0.]]).expand(count,-1).contiguous()
    # A symmetric control and a full elliptical 3D covariance fit start at the same location.
    P=t.nn.Parameter
    offset=P(t.zeros_like(xyz));log_scale=P(t.zeros_like(s0[:,:1] if mode=='round' else s0))
    quat=P(one);alpha=P(t.full((count,),-1.,device='cuda'));dc=P(basecolor)
    delta=P(t.zeros((len(T),6),device='cuda'))
    poses=mode in ['pose','wide','ground','sky','clear'];aniso=mode!='round'
    groups=[dict(params=[dc],lr=.039),dict(params=[alpha],lr=.045),dict(params=[log_scale],lr=.014)]
    if aniso:groups.append(dict(params=[quat],lr=.004))
    if mode!='fixed':groups.append(dict(params=[offset],lr=.018))
    if poses:groups.append(dict(params=[delta],lr=.00053))
    optim=t.optim.Adam(groups,eps=1e-10,fused=True)
    quarter={k:max(t0 for t0 in tr if t0<k)for k in te}
    def pose(i):
        if not poses or i==0:return T[i]
        # Validation cameras receive interpolated train-only pose refinements.
        if i in te:
            left=quarter[i];right=min(q for q in tr if q>i)
            q=t.lerp(delta[left],delta[right],(i-left)/(right-left))
        else:q=delta[i]
        r,p,y=q[:3].unbind();z=r*0
        skew=t.stack([z,-y,p,y,z,-r,-p,r,z]).reshape(3,3)
        eye=t.eye(3,device='cuda');R=eye+skew+.5*(skew@skew)
        return t.cat([R@T[i,:3]+F.pad(q[3:,None],(3,0)),T[i,3:]],0)
    def draw(i):
        means=xyz+offset*s0
        radii=s0*log_scale.clamp(-2.2,1.45).exp()
        render,cover,_=gsplat.rasterization(means,quat,radii,alpha.sigmoid(),dc.sigmoid(),pose(i)[None].contiguous(),K[None],width=800,height=600,packed=False,near_plane=.35,far_plane=120.,rasterize_mode='antialiased',backgrounds=None if skies else bg)
        if skies:render=render+(1-cover)*skies[i][None]
        return render[0],cover[0]
    bg=t.stack([images[k][:75].mean((0,1))for k in tr]).mean(0,keepdim=True)
    skies=None
    if mode in ('sky','clear'):
        from sky import environment
        skies,masks,pano=environment(images,K,T)
    @t.no_grad()
    def output(tag):
        path=folder/tag;path.mkdir(exist_ok=True)
        cov=[]
        for i in te:
            im,c=draw(i);cov.append(float((c>.9).float().mean()))
            Image.fromarray((im.clamp(0,1)*255).round().byte().cpu().numpy()).save(path/f'{i:02}.png')
        return cov
    begin=time.time();pre=output('before') if mode=='round' else []
    print('fitting',len(tr),len(te),count,mode,flush=True)
    track=[]
    for j in range(steps):
        if not j%len(tr):order=rng.permutation(tr)
        i=int(order[j%len(tr)]); ref=images[i]
        if j in (int(.65*steps),int(.88*steps)):
            for group in optim.param_groups:group['lr']*=.38
        optim.zero_grad(set_to_none=True);im,c=draw(i)
        residual=(im-ref)
        loss=t.sqrt(residual.square()+1.e-5).mean()+.15*residual.square().mean()+.0002*offset.square().mean()+.00007*log_scale.square().mean()
        if poses:loss=loss+.15*delta[:,:3].square().mean()+.005*delta[:,3:].square().mean()
        if mode=='clear':
            loss=loss+.13*(c[...,0]*masks[i]).mean()
        loss.backward();optim.step()
        if (j+1)%300==0 or j==0:
            stat=[j+1,round(loss.item(),7),round(time.time()-begin,2)]
            if not np.isfinite(stat[1]):raise ValueError('nonfinite')
            print(stat,flush=True);track.append(stat)
    post=output('pred')
    with t.no_grad():
        np.savez_compressed(folder/'model.npz',xyz=(xyz+offset*s0).cpu().numpy(),scale=(s0*log_scale.clamp(-2.2,1.45).exp()).cpu().numpy(),rotation=F.normalize(quat).cpu().numpy(),color=dc.sigmoid().cpu().numpy(),opacity=alpha.sigmoid().cpu().numpy(),delta=delta.cpu().numpy())
    report=dict(mode=mode,gaussians=count,train=tr,test=te,source_ids=ids.tolist(),seed=seed,steps=steps,train_log=track,coverage_before=pre,coverage_after=post,seconds=round(time.time()-begin,3),gsplat=gsplat.__version__,torch=str(t.__version__),device=t.cuda.get_device_name(),model_hash=hashlib.sha256((folder/'model.npz').read_bytes()).hexdigest())
    if skies:report['sky_train_pixels']={int(i):int(m.sum())for i,m in masks.items()}
    (folder/'fit.json').write_text(json.dumps(report,indent=1)+'\n')
    print('finished',report['seconds'],flush=True)
if __name__=='__main__':main(Path(sys.argv[1]),Path(sys.argv[2]),sys.argv[3],int(sys.argv[4]),int(sys.argv[5]))
