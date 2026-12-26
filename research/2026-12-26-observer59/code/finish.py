"""Paired surface rerender and bounded reflection transport on the same poses."""
from project import *
import reflect,hashlib
from relight import sample as incident

def smooth_depth(dep,m,labels):
    z=dep.cpu().numpy()
    # No exchange across a part boundary or a depth jump. Only adjust the
    # sampling coordinate. Rasterized coverage, silhouettes and poses are fixed.
    h,w=z.shape;v=labels.argmax(-1).cpu().numpy()
    a=m[...,0].cpu().numpy()
    acc=np.zeros_like(z);weight=np.zeros_like(z)
    for dy in range(-4,5):
        for dx in range(-4,5):
            def shift(q):return np.roll(q,(dy,dx),axis=(0,1))
            dz=shift(z)-z
            ww=(shift(v)==v)*shift(a)**2*np.exp(-.5*((dz/.075)**2+(dx*dx+dy*dy)/6.25))
            acc+=ww*dz;weight+=ww
    return gpu(z+np.clip(acc/(weight+1e-5),-.04,.04))

def run(street):
    t.manual_seed(659);start=time.time();road=ROOT/'out'/street
    methods=['surface','transport']
    folders=[HOME/'out'/(m+street) for m in methods]
    for dest in folders:dest.mkdir(exist_ok=True)
    xyz,op,g,c=scene(CAR,road)
    obs,dirs,valid,err,n,part=t.load('out/data.pt',weights_only=True)
    labels=F.one_hot(part,6).float()
    os.chdir(ROOT);bundle=load_sources(CAR,c);os.chdir(HOME)
    paint=t.where((valid.sum(1)>=6)&(part==1))[0]
    inv,trace=reflect.fit(linear(obs[paint]),linear(c[4].sigmoid()[paint]),n[paint],dirs[paint],valid[paint])
    @t.no_grad()
    def transport(V,K,i,raw,alpha):
        probe=np.load(road/'multi'/('%02d.npz'%i))
        origin=(V[:3,3]+.73*V[:3,1]).cpu().numpy()
        assert np.max(np.abs(probe['center']-origin))<.001
        env=probe['env'];rot=V[:3,:3]
        north=inv.normals();v=directions(c[0][paint],V)
        dot=(north*v).sum(-1,keepdim=True).clamp(0,1)
        r=unit(2*dot*north-v)
        light=incident(env,r@rot.T)
        source=inv.environment(r)
        # Remove unknown global exposure; incident light remains relative.
        L=light/(light.mean().clamp_min(.001))
        S=source/(source.mean().clamp_min(.001))
        rough=inv.roughness().reshape(-1,1)
        fres=(.05+.95*(1-dot)**5)*(1-rough)**1.5
        delta=fres*(L-S)*.33
        rgb=t.zeros_like(c[0]);rgb[paint]=delta.clamp(-.7,.7)
        response,_=raster(*c[:4],rgb,V,K,800,600)
        gain=response/alpha.clamp_min(.05)
        field=F.avg_pool2d(gain.permute(2,0,1)[None],5,1,2)[0].permute(1,2,0)
        result=srgb(linear((raw/alpha.clamp_min(.005)).clamp(0,1))*field.exp())*alpha
        return result,dict(probe_coverage=float(probe['observed'].mean()),delta=float((result-raw).abs().sum()/alpha.sum()*85.))
    @t.no_grad()
    def render(V,K,w,h):
        raw,m,d,parts=buffers(c,V,K,w,h,labels);dz=smooth_depth(d,m,parts)
        y,x=t.where(m[...,0]>.10)
        for sy,sx in zip(y.split(16384),x.split(16384)):
            feat,col,cost,good,base=sample(bundle,V,K,(raw,m,dz,parts),(sy,sx))
            region=parts[sy,sx].argmax(-1)
            # Discourage switches between different cameras within a surface.
            sharp=gpu([6.,12.,16.,16.,10.,13.])[region]
            dis=feat[...,15].abs()
            score=cost+dis*.35+feat[...,18]*27
            logits=(-score*sharp[:,None]).masked_fill(~good,-1e4)
            projected=(col*logits.softmax(-1)[...,None]).sum(1)
            raw[sy,sx]=t.where(good.any(1)[:,None],projected,base)*m[sy,sx]
        return raw,m,d,parts
    scores=[];checks=[];L=np.load(ROOT/'cache/pts.npz')
    for i in L['test']:
        V=gpu(np.linalg.inv(L['pose'][i]));K=gpu(L['K'][i])
        out,m,d,parts=render(V,K,640,480)
        ref=gpu(np.array(Image.open(ROOT/'cache'/('%03d.png'%i))))/255.
        mask=ref[...,3]>.5
        e=(ref[...,:3]*ref[...,3:]-out).abs().mean(-1)*255
        checks.append(dict(index=int(i),masked_mae=float(e[mask].mean())))
        savepng(folders[0]/('test-%02d.png'%i),out.cpu().numpy())
    for j,(i,a) in enumerate(zip(STATIONS,ANGLES),1):
        q,V,K,vis=frame(i,a,g,road,xyz,op)
        raw,alpha,dep,p=render(V,K,800,600)
        lit,record=transport(V,K,i,raw,alpha)
        bg=cv.imread(str(HOME/'out'/(street+'wide')/'pred'/('%02d.png'%i)))[:,:,::-1]/255.
        m=alpha.cpu().numpy()
        sh=stat(i,a,m,dep.cpu().numpy(),vis,q)
        sh['mask_id']=hashlib.sha256((m>.5).tobytes()).hexdigest();sh.update(record);scores.append(sh)
        for dest,im in zip(folders,[raw,lit]):
            savepng(dest/('%02d.png'%j),blend(bg,im.cpu().numpy(),m,vis))
    for j,dest in enumerate(folders):
        rec=dict(method=methods[j],street=street,source_geometry_tests=checks if j==0 else None,shots=scores,
                 seconds=time.time()-start,fit_trace=trace if j==1 else [])
        (dest/'scores.json').write_text(json.dumps(rec,indent=1,allow_nan=False)+'\n')
    print(street,np.mean([i['masked_mae']for i in checks]),time.time()-start)
if __name__=='__main__':run(sys.argv[1])
