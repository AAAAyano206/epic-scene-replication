"""Visibility-aware image-based surface shader. No full-frame source or test copy."""
from relight import *
from PIL import Image
def corrected(P,delta):
    a,b,c=delta[:3];z=a*0
    w=t.stack([z,-c,b,c,z,-a,-b,a,z]).reshape(3,3)
    R=t.eye(3,device='cuda')+w+.5*w@w
    return t.cat([R@P[:3]+F.pad(delta[3:,None],(3,0)),P[3:]],0)
def source(car,q,c,idx):
    # Prepare source-view depth buffers from the recovered car, never target RGB.
    cameras=gpu(np.linalg.inv(q['pose']));Ks=gpu(q['K'])
    mm=np.load(car/'model.npz');delta=gpu(mm['correction'])
    depth=[];poses=[];tex=[];masks=[]
    for i in idx:
        v=corrected(cameras[i],delta[i]);k=Ks[i]
        rgb,m=raster(*c[:4],c[4].sigmoid(),v,k,640,480,mode='RGB+ED')
        depth.append(t.cat([rgb[...,3:],m],-1));poses.append(v)
        im=cv.imread('car/%03d.jpg'%i)[:,:,::-1].copy()
        mask=cv.imread('masks/%03d.png'%i,0)
        a=cv.erode(mask,np.ones((3,3),np.uint8))
        tex.append(gpu(np.dstack([im,a]))/255.)
    return t.stack(poses),Ks[idx],t.stack(depth).permute(0,3,1,2),t.stack(tex).permute(0,3,1,2)
def load_sources(car,c):
    L=np.load('cache/pts.npz');idx=L['train']
    assert not set(idx).intersection(L['test'])
    return idx,source(car,L,c,idx)
def read(img,grid):
    return F.grid_sample(img,grid[:,None,:,:],align_corners=False)[:,:,0,:].transpose(1,2)
def gather(bundle,V,K,m,d,profile):
    idx,(poses,ks,depth,tex)=bundle
    x=-(V[:3,3]@V[:3,:3])
    origins=-(poses[:,:3,3,None]*poses[:,:3,:3]).sum(1)
    rank=(unit(origins-gpu([0,.75,0]))*unit((x-gpu([0,.75,0]))[None])).sum(-1)
    # Reject views with little angular overlap. One pool covers each visible point.
    top=rank.topk(16).indices
    M=poses[top];k=ks[top];cam=origins[top]
    a=t.where(m[...,0]>.12)
    y,xp=a;ij=t.stack([xp+.5,y+.5,t.ones_like(y)],1)
    z=d[y,xp]
    pos=((ij@t.linalg.inv(K).T)*z[:,None]-V[:3,3])@V[:3,:3]
    ndc=(pos[None]@M[:,:3,:3].transpose(1,2))+M[:,:3,3][:,None,:]
    uvz=ndc@k.transpose(1,2)
    uv=uvz[:,:,:2]/uvz[:,:,2:].clamp_min(.05)
    grid=uv/gpu([320,240])-1
    zsrc,alpha=read(depth[top],grid).unbind(-1);obs=read(tex[top],grid)
    dist=(zsrc-ndc[...,2]).abs()
    ray=unit(pos-x)[None];old=unit(pos[None]-cam[:,None])
    cost=((ray-old)**2).sum(-1)
    sky=(grid.abs().amax(2)-.80).clamp_min(0)
    score=cost*18+(1-rank[top,None])*15+sky*9+(dist/.16).clamp(0,4)
    good=(obs[:,:,3]>.97)&(alpha>.72)&(dist<.21)&(ndc[...,2]>.1)
    score=score.masked_fill(~good,500)
    trust=good.any(0).float()
    # Low temperature: keep a coherent source near grazing angles; broad for ablation.
    w=(-score*profile).softmax(0)
    col=(obs[:,:,:3]*w[:,:,None]).sum(0)
    confidence=(trust*(1.-.18*score.amin(0).clamp(0,4))).clamp(0,1)
    surf=t.zeros((*d.shape,4),device='cuda')
    surf[a]=t.cat([col,confidence[:,None]],-1)
    return surf.cpu().numpy(),idx[top.cpu().numpy()].tolist()
def use(im,base,m,surf,fraction):
    # Keep the fitted alpha edge. Relight the surface using the Gaussian
    # renderer's local multiplicative change in linear intensity.
    gain=np.clip((im+.024)/(base+.024),.79,1.19)
    albedo=surf[...,:3]*gain
    return im+(albedo*m-im)*surf[...,3:]*fraction
@t.no_grad()
def render(car,street,ckpt,dest,profile,multi,model='neural'):
    t.manual_seed(446);start=time.time();dest.mkdir(exist_ok=True,parents=True)
    xyz,op,g,c=scene(car,street)
    fit=t.load(ckpt/'light.pt',weights_only=True);f=net()
    f.load_state_dict(fit['state']);n=fit['normal'];w=classify(c[0],c[4])
    table=gpu(np.load('response.npz')[model]);res=[]
    bundle=load_sources(car,c) if profile else None
    for j,(i,a) in enumerate(zip(STATIONS,ANGLES),1):
        q,V,K,vis=frame(i,a,g,street,xyz,op)
        if multi:
            p=np.load(street/'multi'/f'{i:02}.npz');env,seen=p['env'],p['observed']
            assert np.linalg.norm(p['center']-(V[:3,3]+.73*V[:3,1]).cpu().numpy())<1e-4
        else:env,seen=field(q,V)
        col,base=change(c,n,w,V,env,f,table)
        im,m,d=draw(c,V,K,col);old=draw(c,V,K,base)[0]
        info=stat(i,a,m,d,vis,q);info.update(observed=float(seen.mean()))
        if bundle:
            surf,pool=gather(bundle,V,K,gpu(m),gpu(d),profile)
            info.update(source_pool=pool,valid_fraction=float((surf[m[...,0]>.5,3]>0).mean()))
            im=use(im,old,m,surf,.97)
        out=blend(q['rgb'],im,m,vis)
        info.update(seconds=time.time()-start)
        res.append(info);savepng(dest/f'{j:02}.png',out)
        print(i,info.get('valid_fraction'),info['seconds'],flush=True)
    (dest/'report.json').write_text(json.dumps(dict(frames=res,profile=profile,multi=multi,elapsed=time.time()-start),indent=1)+'\n')
if __name__=='__main__':render(*map(Path,sys.argv[1:5]),float(sys.argv[5]),bool(int(sys.argv[6])))
