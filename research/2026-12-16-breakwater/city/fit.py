"""Optimise 3D Gaussian position, covariance, opacity and colour against the virtual survey."""
import torch as t, cv2 as cv, numpy as np,sys,json,time,gsplat
from pathlib import Path
from gsplat import rasterization
cv.setNumThreads(1)
base=Path(__file__).resolve().parent
def learn(path,steps):
    source=np.load(path/'pool.npz')
    tensor=lambda x:t.as_tensor(x,dtype=t.float32,device='cuda')
    initial=tensor(source['samples'])
    scale=tensor(source['scale'])
    view=tensor(source['views']);intr=tensor(source['K'])[None]
    frames=[]
    for k in range(len(view)):
        a=cv.imread(str(path/f'{k:04}.png'),-1)
        frames.append(t.as_tensor(a[:,:,[2,1,0,3]].copy(),device='cuda'))
    h,w=frames[0].shape[:2]
    rng=np.random.default_rng(4478)
    test=list(range(4,len(frames),11))
    train=[i for i in range(len(frames)) if i not in test]
    # Start with compact volumes. Learn anisotropy and orientation from the image residuals.
    p=t.nn.Parameter(initial[:,:3].clone())
    size=t.nn.Parameter(scale[:,None].log().repeat(1,3))
    q=t.nn.Parameter(tensor([1.,.0,.0,.0]).repeat(len(p),1))
    alpha=t.nn.Parameter(t.ones_like(scale)*1.86)
    rgb=t.nn.Parameter(initial[:,3:6].clone())
    opt=t.optim.Adam([dict(params=[v],lr=lr)for v,lr in zip((p,size,q,alpha,rgb),(.006,.009,.002,.014,.008))],fused=True)
    def image(i):
        col,coverage,_=rasterization(p,q,t.exp(size),t.sigmoid(alpha),rgb,view[i:i+1],intr,w,h,packed=True,near_plane=1.,far_plane=820.,rasterize_mode='antialiased')
        return col[0],coverage[0]
    def target(i):
        ref=frames[i].float()/255.
        return ref[:,:,:3],ref[:,:,3:]
    @t.no_grad()
    def compare(label):
        errs=[];masks=[];visual=[]
        for i in test:
            c,a=image(i);b,m=target(i)
            err=(((c-b)**2)*m).sum()/(3.*m.sum().clamp(min=1.))
            errs.append(round(-10*np.log10(max(err.item(),1.e-10)),3))
            masks.append(round(((a>.5)&(m>.5)).sum().item()/max(1,((a>.5)|(m>.5)).sum().item()),5))
            if i in (4,59,114):
                sky=tensor([.63,.72,.79])
                pair=t.cat((b+(1.-m)*sky,c+(1.-a)*sky),1)
                visual.append(cv.resize((pair.clamp(0,1)*255).byte().cpu().numpy()[:,:,::-1],(1152,288)))
        cv.imwrite(str(base/f'{label}.jpg'),np.vstack(visual),[1,95])
        return dict(foreground_psnr_db=errs,mean_db=float(np.mean(errs)),iou=masks,mean_iou=float(np.mean(masks)))
    t0=time.monotonic();before=compare('initial');print('initial',len(p),before['mean_db'],flush=True)
    for k in range(steps):
        if k%len(train)==0:rng.shuffle(train)
        i=train[k%len(train)]
        opt.zero_grad(set_to_none=True)
        c,a=image(i);b,m=target(i)
        loss=(c-b).abs().mean()+.24*(a-m).abs().mean()
        loss.backward();opt.step()
        with t.no_grad():
            rgb.clamp_(0,1)
            size.clamp_(min=-3.3,max=1.10)
            if k==int(steps*.74):
                for group in opt.param_groups:group['lr']*=.24
        if k%100==0:print('iter',k,loss.item(),round(time.monotonic()-t0,2),flush=True)
    after=compare('heldout')
    print('finished',after['mean_db'],flush=True)
    report=dict(version=gsplat.__version__,torch=str(t.__version__),frames=len(frames),width=w,height=h,train=len(train),held_out=test,seed=4478,steps=steps,count=len(p),before=before,after=after,seconds=round(time.monotonic()-t0,2))
    (base/'reprojection.json').write_text(json.dumps(report,indent=2)+'\n')
    def arr(x):return x.detach().cpu().numpy()
    np.savez_compressed(base/'district.npz',p=arr(p),q=arr(t.nn.functional.normalize(q,dim=-1)).astype('f2'),scale=arr(t.exp(size)).astype('f2'),a=arr(t.sigmoid(alpha)).astype('f2'),rgb=arr(rgb).astype('f2'))
if __name__=='__main__':learn(Path(sys.argv[1]),int(sys.argv[2]))
