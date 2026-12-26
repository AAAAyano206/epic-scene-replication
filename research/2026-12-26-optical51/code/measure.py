"""Use registered observations of the original black sedan as a material donor only."""
import sys,os,json,time
from pathlib import Path
import numpy as np
from finish51 import separate
dest=Path('out/measure').resolve();dest.mkdir(exist_ok=True,parents=True)
os.chdir('../unify43');sys.path.insert(0,str(Path('code').resolve()))
from surface import load_sources,read,scene,t,unit,gpu
start=time.time()
@t.no_grad()
def main():
    car=Path('out/dense');c=scene(car,Path('out/arc'))[3]
    idx,(poses,ks,depth,tex)=load_sources(car,c)
    x,y,z=c[0].T;select=(x.abs()>.821)&(y>.408)&(y<.726)&(z.abs()<.875)&(c[3]>.38)
    n=t.load('out/fit-dense/light.pt',weights_only=True)['normal'][select]
    p=c[0][select];n*=t.sign(p[:,0:1]*n[:,0:1])
    cam=-(poses[:,:3,3,None]*poses[:,:3,:3]).sum(1)
    v=unit(cam[:,None]-p[None])
    q=p[None]@poses[:,:3,:3].transpose(1,2)+poses[:,:3,3][:,None,:]
    g=q@ks.transpose(1,2)
    uv=g[:,:,:2]/g[:,:,2:].clamp_min(.05)/gpu([320,240])-1
    zz,alpha=read(depth,uv).unbind(-1);photo=read(tex,uv)
    ok=(photo[:,:,3]>.99)&(alpha>.88)&((zz-q[:,:,2]).abs()<.052)&((v*n[None]).sum(-1)>.26)
    rgb=(photo[:,:,:3].permute(1,0,2).cpu().numpy())**2.2
    look=v.permute(1,0,2).cpu().numpy();obs=ok.T.cpu().numpy()
    # Separate a point only on rays from the same side.
    obs &= (np.sign(look[:,:,0])==np.sign(p[:,:1].cpu().numpy()))
    ids=idx.tolist();test=np.array([i%5==0 for i in ids])
    d=separate(rgb,obs&~test[None],look,n.cpu().numpy())
    good=((obs&~test[None]).sum(1)>=6)&(d['confidence']>.1)
    base=d['base'][good];sp=d['spec'][good];mask=obs[good]&~test[None]
    assert len(base)>100
    diff=np.median(base,axis=0);spec=sp[mask];om=obs[good]&test[None]
    av=(rgb[good]*mask[...,None]).sum(1)/mask.sum(1)[:,None]
    mu=abs((look[good]*n[good].cpu().numpy()[:,None]).sum(-1))
    ids=np.clip((mu*8).astype(int),0,7);means=[];gain=[]
    for j in range(8):
        s=(ids==j)&mask
        means.append(np.median(sp[s],axis=0) if s.sum()>32 else np.median(spec,axis=0))
    # Compare directional predictions to a per-point arithmetic mean in camera space.
    lin=lambda a:np.clip(a,0,1)**(1/2.2)
    err=lambda a:float(abs(lin(a)[om]-lin(rgb[good])[om]).mean()*255)
    mea=err(np.broadcast_to(av[:,None],sp.shape));ang=err(base[:,None]+np.array(means)[ids])
    q=dict(seed='deterministic',source='2024_08_13_11_04_34',train_count=int((~test).sum()),check_count=int(test.sum()),
        candidates=len(p),selected=int(good.sum()),observations=int(mask.sum()),check_rays=int(om.sum()),angular_rgb=np.array(means).tolist(),
        base=diff.tolist(),mixed=np.median(av,axis=0).tolist(),spec90=np.percentile(spec,90,axis=0).tolist(),mae_mean=mea,mae_angle=ang,seconds=time.time()-start)
    (dest/'result.json').write_text(json.dumps(q,indent=1)+'\n');print(q)
if __name__=='__main__':main()
