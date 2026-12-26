"""R72/73: joint radiance, part-protected projection, and measured WorldMax hand-offs."""
from common import *
from joint import WeightNet
import transfer
from scipy.spatial import cKDTree

def fit(c,part,labels,bundle,obs,dirs,valid,n):
    x=c[0]
    ids=t.where((valid.sum(1)>=6)&(part>0))[0]
    net,partloss=transfer.fit(obs[ids],x[ids],n[ids],dirs[ids],valid[ids],part[ids],c[4].sigmoid()[ids])
    t.manual_seed(680)
    @t.no_grad()
    def frame_data(V,K,w,h):
        prior=shade(None,c,V,K);prior[ids]=net(t.arange(len(ids),device='cuda'),directions(x,V)[ids])
        rgb,m=raster(*c[:4],t.cat([prior,labels],-1),V,K,w,h,mode='RGB+ED')
        return rgb[...,:3],m,rgb[...,-1],rgb[...,3:-1]/m.clamp_min(.001)
    idx,(poses,ks,depth,tex)=bundle
    batch=[]
    for j in range(1,len(idx),2):
        V,K=poses[j],ks[j];buf=frame_data(V,K,640,480)
        s=t.where(buf[1][:,:,0]>.72)
        if len(s[0])<512:continue
        rnd=t.randint(0,len(s[0]),(4096,),device='cuda');sub=tuple(v[rnd]for v in s)
        y,xp=sub
        ref=read(tex[j:j+1],(t.stack([xp+.5,y+.5],-1)/gpu([320,240])-1)[None])[0]
        vals=sample(bundle,V,K,buf,sub,exclude=j)
        ok=(ref[:,3]>.98)&(vals[3].sum(1)>=2)
        batch.append(tuple(v[ok]for v in (*vals,ref[:,:3])))
    *inputs,ref=[t.cat(v)for v in zip(*batch)]
    gate=WeightNet().cuda();opt=t.optim.AdamW(gate.parameters(),lr=.003)
    pairs=[];trace=[]
    for step in range(1450):
        ix=t.randint(0,len(ref),(2048,),device='cuda')
        pred,w=gate(*(v[ix]for v in inputs))
        loss=(pred-ref[ix]).abs().mean()
        opt.zero_grad();loss.backward();opt.step()
        if step%200==0 or step==1449:trace.append([step+1,float(loss.detach()),float(w.detach().mean())])
    gate.eval()
    return frame_data,gate,dict(parts=partloss,trust=trace,pixels=len(ref))

def compare(x,im,mask):
    z=(im-x).abs().mean(-1)*255
    return dict(changed=int((z>.5).sum()),mean=float(z[mask].mean()))

def run(street,option):
    start=time.time();road=ROOT/'out'/street
    xyz,op,g,c=scene(CAR,road)
    obs,dirs,valid,err,n,part=t.load('out/data.pt',weights_only=True)
    labels=F.one_hot(part,6).float()
    bundle=load_textures(c,False)
    make,gate,trace=fit(c,part,labels,bundle,obs,dirs,valid,n)
    if option in ('conservative','residual'):
        from residual import fit_residual
        apply,trace['head']=fit_residual(option,bundle,make,gate)
    @t.no_grad()
    def predict(V,K,w,h):
        buf=make(V,K,w,h);raw,m,dep,parts=buf
        pos=t.where(m[...,0]>.1);protected=raw.clone()
        for sy,sx in zip(pos[0].split(16384),pos[1].split(16384)):
            v=sample(bundle,V,K,buf,(sy,sx))
            prior,wgt=gate(*v)
            keep=parts[sy,sx,1:2]>.95
            protected[sy,sx]=t.where(keep,prior,v[-1])*m[sy,sx]
        if option in ('panels','allparts'):
            from atlas import atlas
            mix,inside=atlas(bundle,V,K,buf,protected,option=='panels')
            return protected,mix,m,dep,parts,inside
        # R67 without its independent lighting experiment.
        sharp=projection(V,K,buf,bundle)
        # Keep the Gaussian prior on every part boundary. Only measured, well
        # supported rays inside paint contribute to the photo-detail branch.
        dz=smooth_depth(dep,m,parts)
        inside=(parts[...,1]>.95)&(m[...,0]>.88)
        sy,sx=t.where(inside);mix=protected.clone()
        for y,x in zip(sy.split(8192),sx.split(8192)):
            v=sample(bundle,V,K,(raw,m,dz,parts),(y,x))
            feat,col,cost,good,prior=v
            if option in ('conservative','residual'):
                # The R70 decoder and the new estimator see exactly the same ray.
                direct=sample(bundle,V,K,buf,(y,x))
                mix[y,x]=apply(direct,parts[y,x])*m[y,x]
                continue
            if option=='cluster':
                from optical import resolve as admit
                spec,trust=admit(*v,parts[y,x])
                sample_rgb=spec*m[y,x]
            else:
                confidence=(good.sum(-1,keepdim=True).float()/4).clamp_max(1)
                e=feat[...,15].masked_fill(~good,1e4).amin(-1,keepdim=True)
                trust=confidence*t.exp(-e*2.8)
                sample_rgb=sharp[y,x]
            old=protected[y,x];delta=sample_rgb-old
            if option=='hard':
                mix[y,x]=old+trust*delta
            else:
                mix[y,x]=old+trust*.12*t.tanh(delta/.12)
        assert t.isfinite(mix).all() and t.equal(mix[~inside],protected[~inside])
        return protected,mix,m,dep,parts,inside
    if option=='hard':modes=['control','detail','world']
    else:modes=[option+'base',option,option+'world']
    dests=[HOME/'out'/(k+street)for k in modes]
    for p in dests:p.mkdir(exist_ok=True)
    tests=[[],[]];L=np.load(ROOT/'cache/pts.npz')
    for i in L['test']:
        V=gpu(np.linalg.inv(L['pose'][i]));K=gpu(L['K'][i])
        base,im,m,d,parts,inside=predict(V,K,640,480)
        for a,z in enumerate([base,im]):
            score(tests[a],z,m,parts,i)
            savepng(dests[a]/('test-%02d.png'%i),z.cpu().numpy())
    graph=json.load(open('raw/plan-'+street+'.json'))
    assert graph['ok'] and not graph['fallback']
    ids=np.load('out/ids-'+street+'.npy')
    tree=cKDTree(xyz);shots=[];memory={}
    parents={b['after']:b for b in graph['boundaries'] if b['mode']!='parallel'}
    for wave,indices in enumerate(graph['levels']):
      for j in indices:
        i=STATIONS[j];a=ANGLES[j]
        q,V,K,vis=frame(i,a,g,road,xyz,op)
        base,im,m,d,parts,inside=predict(V,K,800,600)
        # Estimate only a colour residual per common world-space patch, never
        # reuse a predecessor frame in screen space. New surfaces start fresh.
        y,x=t.where(inside)
        p=t.stack([x+.5,y+.5,t.ones_like(y)],-1)
        pos=((p@t.linalg.inv(K).T)*d[y,x,None]-V[:3,3])@V[:3,:3]
        dist,near=tree.query(pos.cpu().numpy(),workers=2)
        pid=ids[near].copy();pid[dist>.055]=0
        pi=t.tensor(pid,device='cuda').long()
        world=im.clone();count=0;carried=0
        total=int(ids.max())+1
        sums=gpu(np.zeros((total,3),np.float32));nums=t.bincount(pi,minlength=total).float()
        delta=im[y,x]-base[y,x];sums.index_add_(0,pi,delta)
        local=sums/nums.clamp_min(1)[:,None]
        if j in parents:
            edge=parents[j];prev=edge['before']
            assert prev in memory
            inherited,nprev=memory[prev];eligible=t.zeros(total,dtype=t.bool,device='cuda')
            links=[int(k[1:]) for k in edge['shared']]
            eligible[links]=True
            use=eligible&(nums>=8)&(nprev>=8);count=int(use.sum());carried=int(use[pi].sum())
            gain=.72 if edge['mode']=='serial' else .36
            correction=(inherited-local).clamp(-.085,.085)*use[:,None]*gain
            world[y,x]=(im[y,x]+correction[pi]).clamp_min(0).minimum(m[y,x])
        assert t.equal(world[~inside],base[~inside])
        s=t.zeros_like(sums);s.index_add_(0,pi,world[y,x]-base[y,x])
        memory[j]=(s/nums.clamp_min(1)[:,None],nums)
        alpha=m.cpu().numpy();bg=road_image(street,i)
        sh=stat(i,a,alpha,d.cpu().numpy(),vis,q)
        sh.update(id=j,level=wave,mask_id=fp(alpha>.5),eligible_pixels=len(pi),outside_change=0,
             admitted_patches=count,admitted_pixels=carried,detail_effect=compare(base,im,m[...,0]>.5),
             handoff_effect=compare(im,world,m[...,0]>.5))
        shots.append(sh)
        for dest,z in zip(dests,[base,im,world]):
            savepng(dest/('%02d.png'%(j+1)),blend(bg,z.cpu().numpy(),alpha,vis))
        print(street,j,'admitted',count,carried)
    shots.sort(key=lambda r:r['id'])
    assert set(memory)==set(range(6))
    for j,dest in enumerate(dests):
        data=dict(mode=modes[j],street=street,tests=tests[j] if j<2 else [],shots=shots,
             seconds=time.time()-start,trace=trace if j==0 else {},levels=graph['levels'])
        (dest/'scores.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    print(street,[np.mean([a['masked_mae']for a in q]) for q in tests])
if __name__=='__main__': run(*sys.argv[1:3])
