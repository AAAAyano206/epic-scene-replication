"""R47. Regularize surface-depth and angle weights before shading. Train views only."""
from surface import *
def refine(bundle,V,K,m,d,power=5.):
    idx,(poses,ks,depth,tex)=bundle
    eye=-(V[:3,3]@V[:3,:3])
    origins=-(poses[:,:3,3,None]*poses[:,:3,:3]).sum(1)
    target=gpu([0,.7,0])
    rank=(unit(origins-target)*unit((eye-target)[None])).sum(-1)
    top=rank.topk(15).indices
    M=poses[top];k=ks[top];cam=origins[top]
    a=t.where(m[...,0]>.12);y,xp=a
    ij=t.stack([xp+.5,y+.5,t.ones_like(y)],1)
    # Confidence-weighted local inverse depth, anchored to ED at depth edges.
    mx=m[...,0].square();z=d.clamp_min(.1).reciprocal()
    def box(x):return F.avg_pool2d(x[None,None],9,1,4)[0,0]
    q=box(mx).clamp_min(.0001);u=box(z*mx)/q
    var=(box(z.square()*mx)/q-u.square()).clamp_min(0)
    frac=1./(1.+var*3000)
    u=t.lerp(z,u,frac*.94)
    Z=u[y,xp].reciprocal()
    pos=((ij@t.linalg.inv(K).T)*Z[:,None]-V[:3,3])@V[:3,:3]
    pc=(pos[None]@M[:,:3,:3].transpose(1,2))+M[:,:3,3][:,None,:]
    uvz=pc@k.transpose(1,2)
    grid=uvz[:,:,:2]/uvz[:,:,2:].clamp_min(.05)/gpu([320,240])-1.
    zsrc,alpha=read(depth[top],grid).unbind(-1);obs=read(tex[top],grid)
    dist=(zsrc-pc[...,2]).abs()
    cost=((unit(pos-eye)[None]-unit(pos[None]-cam[:,None]))**2).sum(-1)
    # Remove noisy per-point depth from the score itself. Use it for visibility.
    edge=(grid.abs().amax(2)-.82).clamp_min(0)
    score=cost*18+(1-rank[top,None])*24+edge*12
    occ=(obs[:,:,3]>.95)&(alpha>.63)&(dist<.27)&(pc[...,2]>.1)
    score=score.masked_fill(~occ,500)
    w=(-score*power).softmax(0)
    color=(obs[:,:,:3]*w[:,:,None]).sum(0)
    trust=occ.any(0).float()*(1.-.06*score.amin(0).clamp(0,3))
    tmp=t.zeros((*d.shape,4),device='cuda');tmp[a]=t.cat([color,trust[:,None]],1)
    return tmp.cpu().numpy()
def apply(im,m,s,old,opacity=True):
    # Filter the estimated illumination gain, not the captured paint texture.
    ratio=cv.GaussianBlur(im+.02,(0,0),2.5)/cv.GaussianBlur(old+.02,(0,0),2.5)
    b=im/np.maximum(m,.001)
    surf=s[:,:,:3]*np.clip(ratio,.86,1.14)
    rgb=b+(surf-b)*s[...,3:]
    if opacity:m=(m*m)/(m*m+(1.-m)**2)
    return rgb*m,m
def validate(car,dest):
    # Capture camera poses are fixed. No lighting replacement in this test.
    c=scene(car,Path('out/arc'))[-1];bundle=load_sources(car,c)
    p=np.load('cache/pts.npz');start=time.time();res=[]
    for ix in p['test']:
        v=gpu(np.linalg.inv(p['pose'][ix]));k=gpu(p['K'][ix])
        buf,m=raster(*c[:4],shade(None,c,v,k),v,k,640,480,mode='RGB+ED')
        d=buf[...,3];im=buf[...,:3].cpu().numpy()
        s=gather(bundle,v,k,m,d,4.)[0]
        methods={'r44':im,'r46':use(im,im,m.cpu().numpy(),s,.97)}
        for pw in [1.4,5.,16.]:
            s=refine(bundle,v,k,m,d,pw)
            methods['p'+str(pw)]=apply(im,m.cpu().numpy(),s,im,False)[0]
        # Read the reference only after every reconstruction of this view is done.
        ref=np.array(Image.open('cache/%03d.png'%ix),dtype='f')/255.
        mask=ref[...,3]>.5;row={'index':int(ix)}
        for tag,pre in methods.items():
            row[tag]=float(abs(pre-ref[...,:3]*ref[...,3:])[mask].mean()*255)
        print(row,flush=True);res.append(row)
    (dest/'errors.json').write_text(json.dumps(dict(errors=res,elapsed=time.time()-start),indent=1)+'\n')
@t.no_grad()
def run(car,street,fit,dest,task):
    start=time.time();dest.mkdir(exist_ok=True,parents=True)
    if task=='test':
        validate(car,dest);return
    xyz,op,g,c=scene(car,street)
    pack=t.load(fit/'light.pt',weights_only=True);f=net();f.load_state_dict(pack['state'])
    bundle=load_sources(car,c);n=pack['normal'];w=classify(c[0],c[4])
    table=gpu(np.load('response.npz')['neural']);res=[]
    for j,(i,a) in enumerate(zip(STATIONS,ANGLES),1):
        q,V,K,vis=frame(i,a,g,street,xyz,op)
        p=np.load(street/'multi'/f'{i:02}.npz');env,seen=p['env'],p['observed']
        col,base=change(c,n,w,V,env,f,table)
        if task in ['sun','resolve','alternate']:
            from receiver import receiver
            vis=receiver(xyz,op,V.cpu().numpy(),K.cpu().numpy(),600,800)
        im,m,d=draw(c,V,K,col);old=draw(c,V,K,base)[0]
        s=refine(bundle,V,K,gpu(m),gpu(d),5.)
        im,m=apply(im,m,s,old,task!='depth')
        info=stat(i,a,m,d,vis,q)
        info.update(valid_fraction=float((s[m[...,0]>.5,3]>0).mean()),elapsed=time.time()-start)
        out=blend(q['rgb'],im,m,vis)
        savepng(dest/f'{j:02}.png',out);res.append(info)
        print(i,info['valid_fraction'],flush=True)
    (dest/'report.json').write_text(json.dumps(dict(frames=res,task=task,elapsed=time.time()-start),indent=1)+'\n')
if __name__=='__main__':run(*map(Path,sys.argv[1:5]),sys.argv[5])
