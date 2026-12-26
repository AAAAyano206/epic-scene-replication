"""Train local mixing on disjoint images; test only after the network is frozen."""
from refine import *
from receiver import receiver
def bundle(path,car):
    link=np.load(path/'pts.npz')
    train=link['train'];test=link['test']
    assert not set(train)&set(test)
    fields=scene(car,Path('out/arc'))[-1]
    return fields,(train,source(car,link,fields,train)),link
def options(c,B,V,K,W,H):
    y,m=raster(*c[:4],shade(None,c,V,K),V,K,W,H,mode='RGB+ED')
    d=y[...,3];s=y[...,:3]
    a=gpu(refine(B,V,K,m,d,1.4));b=gpu(refine(B,V,K,m,d,5.))
    c0=s/m.clamp_min(.02)
    def fill(q):return c0+(q[...,:3]-c0)*q[...,3:]
    u=fill(a);v=fill(b)
    def avg(im,k):return F.avg_pool2d(im.permute(2,0,1)[None],k,1,k//2,count_include_pad=False)[0].permute(1,2,0)
    # A detail-only candidate lets the network preserve the stable base coat.
    h=(c0+v-avg(v,7)).clamp(0,1)
    X=t.cat([m,b[...,3:],c0,u,v,(c0-u).abs(),(u-v).abs(),(v-avg(v,5)).abs(),(c0-avg(c0,5)).abs()],-1)
    X=t.cat([X,avg(X,7)],-1)
    return X,t.stack([c0,u,v,h],-2),m,d
def model():
    nn=t.nn
    return nn.Sequential(nn.Linear(46,48),nn.SiLU(),nn.Linear(48,48),nn.SiLU(),nn.Linear(48,4)).cuda()
def sample(f,x,fields):
    w=f(x).softmax(-1)
    return (w[...,None]*fields).sum(-2),w
def collect():
    c,b,q=bundle(Path('fold'),Path('out/teacher'))
    assert not set(q['train'].tolist()+q['test'].tolist()).intersection([1,40,34,74,24,14])
    result=[]
    for j in q['test']:
        V=gpu(np.linalg.inv(q['pose'][j]));K=gpu(q['K'][j])
        x,fields,m,d=options(c,b,V,K,640,480)
        gt=gpu(np.array(Image.open('fold/%03d.png'%j)))/255.
        ok=t.where((m[...,0]>.9)&(gt[...,3]>.95))
        sel=t.randperm(len(ok[0]),device='cuda')[:16384]
        where=(ok[0][sel],ok[1][sel])
        result.append([x[where],fields[where],gt[where][:,:3]])
    return [t.cat(part)for part in zip(*result)]
def learn(root):
    t.manual_seed(448);start=time.time()
    with t.no_grad():x,fields,y=collect()
    f=model();opt=t.optim.AdamW(f.parameters(),lr=.003)
    trace=[]
    for i in range(1800):
        sel=t.randint(len(x),(4096,),device=x.device)
        pred,w=sample(f,x[sel],fields[sel])
        loss=((pred-y[sel]).square()+.0001).sqrt().mean()
        opt.zero_grad(set_to_none=True);loss.backward();opt.step()
        if i in [0,99,399,899,1799]:
            trace.append(dict(step=i+1,loss=float(loss.detach()),weights=w.detach().mean(0).tolist()))
            print(i,trace[-1],flush=True)
    root.mkdir(exist_ok=True,parents=True)
    t.save(f.state_dict(),root/'confidence.pt')
    (root/'train-gate.json').write_text(json.dumps(dict(samples=len(x),trace=trace,elapsed=time.time()-start),indent=1)+'\n')
@t.no_grad()
def run(root):
    start=time.time();f=model();f.load_state_dict(t.load(root/'confidence.pt',weights_only=True));f.eval()
    c,b,q=bundle(Path('cache'),Path('out/dense'));tests=[]
    for i in q['test']:
        V=gpu(np.linalg.inv(q['pose'][i]));K=gpu(q['K'][i])
        x,fields,m,d=options(c,b,V,K,640,480)
        pred,w=sample(f,x,fields)
        gt=gpu(np.array(Image.open('cache/%03d.png'%i)))/255.
        mask=gt[...,3]>.5
        row=dict(index=int(i))
        for k,im in [('base',fields[:,:,0]),('learned',pred),('detail',.55*fields[:,:,2]+.45*pred)]:
            row[k]=float(abs(im*m-gt[:,:,:3]*gt[...,3:])[mask].mean()*255.)
        tests.append(row);print(row,flush=True)
    (root/'errors.json').write_text(json.dumps(tests,indent=1)+'\n')
    fit=t.load('out/fit-dense/light.pt',weights_only=True);light=net()
    light.load_state_dict(fit['state']);n=fit['normal'];wc=classify(c[0],c[4])
    lut=gpu(np.load('response.npz')['neural']);xyz=c[0].cpu().numpy();op=c[3].cpu().numpy()
    for roadname in ['arc','lane']:
        street=Path('out')/roadname;g=np.load(street/'ground.npz')
        data={'learned':[],'detail':[]}
        for j,(i,a) in enumerate(zip(STATIONS,ANGLES),1):
            scene0,V,K,vis=frame(i,a,g,street,xyz,op)
            probe=np.load(street/'multi'/f'{i:02}.npz')
            col,base=change(c,n,wc,V,probe['env'],light,lut)
            lit,m0,dep=draw(c,V,K,col);flat=draw(c,V,K,base)[0]
            ratio=cv.GaussianBlur(lit+.02,(0,0),2.5)/cv.GaussianBlur(flat+.02,(0,0),2.5)
            x,fields,m,d=options(c,b,V,K,800,600)
            pred,w=sample(f,x,fields)
            vis=receiver(xyz,op,V.cpu().numpy(),K.cpu().numpy(),600,800)
            m0=m0*m0/(m0*m0+(1-m0)**2)
            row=stat(i,a,m0,dep,vis,scene0)
            row.update(mean_gate=w[m[...,0]>.5].mean(0).tolist(),elapsed=time.time()-start)
            for k,im in [('learned',pred),('detail',.55*fields[:,:,2]+.45*pred)]:
                dst=root/(roadname+'-'+k);dst.mkdir(exist_ok=True,parents=True)
                rgb=im.cpu().numpy()*np.clip(ratio,.86,1.14)
                savepng(dst/f'{j:02}.png',blend(scene0['rgb'],rgb*m0,m0,vis))
                data[k].append(row)
            print(roadname,j,row['mean_gate'],flush=True)
        for k,rows in data.items():
            (root/(roadname+'-'+k)/'report.json').write_text(json.dumps(dict(frames=rows,elapsed=time.time()-start),indent=1)+'\n')
if __name__=='__main__':
    root=Path(sys.argv[1])
    if len(sys.argv)==2:learn(root)
    run(root)
