"""Held-out RGB supervision of anisotropic 3D Gaussians, two independent physical cameras."""
from pathlib import Path
import numpy as np,cv2 as cv,torch as t,sys,time,json,gsplat
from gsplat import rasterization
cv.setNumThreads(1);t.set_num_threads(1)
base=Path(__file__).resolve().parent
def fit(src,steps):
    name=src.name; f=np.load(src/'pool.npz'); rng=np.random.default_rng(17276)
    X=lambda x:t.as_tensor(x,dtype=t.float32,device='cuda')
    a=X(f['samples']); K=X(f['K']);views=X(f['view']);pix=float(f['spacing']);n=len(a)
    hold=np.flatnonzero(f['hold']).tolist();train=np.flatnonzero(~f['hold']).tolist()
    def var(x):return t.nn.Parameter(x.contiguous().clone())
    centre=var(a[:,:3]);rgb=var(a[:,3:]);size=var(X([.38*pix,.91*pix,.91*pix]).log()[None].repeat(n,1))
    quat=var(X([1.,0.,0.,0.])[None].repeat(n,1));alpha=var(t.full((n,),1.7,device='cuda'))
    opt=t.optim.Adam([dict(params=[v],lr=r)for v,r in zip([centre,rgb,size,quat,alpha],[.003,.015,.009,.0025,.018])],fused=True)
    frames=[]
    for i in range(len(views)):
        im=cv.imread(str(src/f'{i:03}.jpg'));mask=cv.imread(str(src/f'{i:03}.png'),0)
        frames.append(t.as_tensor(np.dstack((im[:,:,::-1],mask)),device='cuda'))
    def draw(i):
        out,cov,_=rasterization(centre,quat,t.exp(size),t.sigmoid(alpha),rgb,views[i:i+1],K[i:i+1],768,432,packed=True,near_plane=1.,far_plane=80.,rasterize_mode='antialiased')
        im=frames[i];return out[0],cov[0],im[:,:,:3].float()/255.,im[:,:,3:]
    @t.no_grad()
    def check(label):
        err=[];samples=[]
        for i in hold:
            x,c,y,m=draw(i)
            k=(m==2).float()
            if k.sum().item()<1000:continue
            v=(((x-y)**2*k).sum()/(3.*k.sum())).item()
            err.append([i,round(float(-10*np.log10(max(v,1.e-9))),4)])
            if i in [25,45,65,105,125,145]:
                pic=t.cat([y*k,x*k],1)
                samples.append(cv.resize((pic.clamp(0,1)*255).byte().cpu().numpy()[:,:,::-1],(960,270),interpolation=cv.INTER_AREA))
        cv.imwrite(str(base/(name+'-'+label+'.jpg')),np.vstack(samples),[1,94])
        return dict(values=err,mean_db=float(np.mean([item[1] for item in err])))
    tic=time.monotonic()
    before=check('initial');print('initial',n,before['mean_db'],flush=True)
    for j in range(steps):
        if not j%len(train):rng.shuffle(train)
        i=train[j%len(train)]
        opt.zero_grad(set_to_none=True)
        x,c,y,m=draw(i)
        roi=(m==2).float()+.55*(m==1).float()
        loss=(((x-y).abs().mean(-1,keepdim=True)+.08*(1-c))*roi).sum()/roi.sum().clamp(min=1)
        loss+=.012*(centre-a[:,:3]).abs().mean()
        loss.backward();opt.step()
        with t.no_grad():
            size.clamp_(min=-4.5,max=-1.05)
            rgb.clamp_(0.,1.);alpha.clamp_(-4.,6.)
            if j==int(steps*.76):
                for g in opt.param_groups:g['lr']*=.21
        if not j%500:print('step',j,round(loss.item(),4),round(time.monotonic()-tic,2),flush=True)
    after=check('heldout')
    arr=lambda v:v.detach().cpu().numpy()
    np.savez_compressed(base/(name+'.npz'),p=arr(centre),rgb=arr(rgb).astype('f2'),a=arr(t.sigmoid(alpha)).astype('f2'),scale=arr(t.exp(size)).astype('f2'),q=arr(t.nn.functional.normalize(quat,dim=-1)).astype('f2'))
    result=dict(survey=name,gsplat=gsplat.__version__,torch=str(t.__version__),train=len(train),test=hold,seed=17276,steps=steps,seconds=round(time.monotonic()-tic,2),before=before,after=after)
    (base/(name+'-fit.json')).write_text(json.dumps(result,indent=2)+'\n')
    print('final',after['mean_db'],result['seconds'],flush=True)
if __name__=='__main__':fit(Path(sys.argv[1]),int(sys.argv[2]))
