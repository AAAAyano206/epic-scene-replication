"""Compare fixed geometry, inverse paint, part radiance and measured ray fusion."""
from prepare import *
import reflect,transfer,fusion
from PIL import Image
def linear(a):return t.where(a<.04045,a/12.92,((a+.055)/1.055)**2.4)
def srgb(a):return t.where(a<.0031308,12.92*a,1.055*a.clamp_min(0)**(1/2.4)-.055).clamp(0,1)
def run(mode,street):
    start=time.time()
    road=ROOT/'out'/street
    dest=HOME/'out'/(mode+street);dest.mkdir(exist_ok=True)
    xyz,op,g,c=scene(CAR,road)
    x=c[0];base=c[4].sigmoid()
    obs,dirs,valid,err,n,part=t.load('out/data.pt',map_location='cuda',weights_only=True)
    ids=t.where((valid.sum(1)>=6)&(part>0))[0];paint=ids[part[ids]==1]
    trace={};extra={}
    if mode in ('inverse','coupled'):
        inv,trace['paint']=reflect.fit(linear(obs[paint]),linear(base[paint]),n[paint],dirs[paint],valid[paint])
        extra['roughness_quantiles']=inv.roughness().detach().quantile(gpu([.1,.5,.9])).cpu().tolist()
    if mode in ('parts','coupled','hybrid'):
        net,trace['parts']=transfer.fit(obs[ids],x[ids],n[ids],dirs[ids],valid[ids],part[ids],base[ids])
    @t.no_grad()
    def predict(V):
        prior=shade(None,c,V,None);rgb=prior.clone();v=directions(x,V)
        if mode in ('parts','coupled','hybrid'):
            val=net(t.arange(len(ids),device='cuda'),v[ids])
            rgb[ids]=val
        if mode in ('inverse','coupled'):
            rgb[paint]=srgb(inv(t.arange(len(paint),device='cuda'),v[paint]))
        if mode in ('fusion','coupled','hybrid'):
            for j in ids.split(16000):
                rgb[j],w=fusion.blend(obs[j],valid[j],dirs[j],v[j],err[j],part[j],rgb[j])
        assert t.isfinite(rgb).all()
        return rgb.clamp(0,1)
    with t.no_grad():
        tests=[];shots=[]
        L=np.load(ROOT/'cache/pts.npz')
        hot=F.one_hot(part,num_classes=6).float()
        for i in L['test']:
            V=gpu(np.linalg.inv(L['pose'][i]));K=gpu(L['K'][i])
            rgb=predict(V);y,m=raster(*c[:4],t.cat([rgb,hot],1),V,K,640,480)
            ref=gpu(np.array(Image.open(ROOT/'cache'/('%03d.png'%i))))/255.
            mask=ref[...,3]>.5
            err1=(ref[...,:3]*ref[...,3:]-y[...,:3]).abs().mean(-1)*255
            group=y[...,3:].argmax(-1);sel=mask&(m[...,0]>.5)
            metrics=[dict(n=int((sel&(group==j)).sum()),mae=float(err1[sel&(group==j)].mean()) if (sel&(group==j)).any() else None) for j in range(6)]
            tests.append(dict(index=int(i),masked_mae=float(err1[mask].mean()),parts=metrics))
            savepng(dest/('test-%02d.png'%i),y[...,:3].cpu().numpy())
        for j,(i,a) in enumerate(zip(STATIONS,ANGLES),1):
            q,V,K,vis=frame(i,a,g,road,xyz,op)
            im,m,dep=draw(c,V,K,predict(V))
            bg=cv.imread(str(HOME/'out'/(street+'wide')/'pred'/('%02d.png'%i)))[:,:,::-1]/255.
            sh=stat(i,a,m,dep,vis,q);sh['mask_id']=__import__('hashlib').sha256((m>.5).tobytes()).hexdigest()
            shots.append(sh)
            savepng(dest/('%02d.png'%j),blend(bg,im,m,vis))
    data=dict(mode=mode,street=street,tests=tests,shots=shots,trace=trace,seconds=round(time.time()-start,2),**extra)
    (dest/'scores.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    print(mode,street,np.mean([i['masked_mae'] for i in tests]),data['seconds'])
if __name__=='__main__':run(*sys.argv[1:3])
