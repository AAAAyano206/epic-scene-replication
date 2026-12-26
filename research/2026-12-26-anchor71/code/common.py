"""Reuse the immutable R59 capture and geometry. Only training IDs may supply textures."""
from pathlib import Path
import sys, hashlib
sys.path.insert(1,str(Path('../observer59/code').resolve()))
from project import *
from finish import smooth_depth
def load_textures(c,native):
    os.chdir(ROOT)
    idx,(poses,ks,dep,tex)=load_sources(CAR,c)
    os.chdir(HOME)
    assert len(idx)==113
    if native:
        buf=t.empty((len(idx),4,1440,1920),dtype=t.float32,device='cuda')
        for j,i in enumerate(idx):
            path=HOME/'raw/native'/('%03d.jpg'%i)
            im=cv.imread(str(path))
            assert im.shape==(1440,1920,3)
            buf[j,:3]=gpu(im[:,:,::-1].copy()).permute(2,0,1)/255
            buf[j,3:]=F.interpolate(tex[j:j+1,3:],scale_factor=2,mode='nearest')[0]
        tex=buf
    return idx,(poses,ks,dep,tex)
def score(z,im,m,parts,i):
    ref=gpu(np.array(Image.open(ROOT/'cache'/('%03d.png'%i))))/255.
    mask=ref[...,3]>.5;hard=parts.argmax(-1)
    target=ref[...,:3]*ref[...,3:]
    error=(target-im).abs().mean(-1)*255
    def grad(a):
        lum=a@gpu([.2126,.7152,.0722])
        return t.stack([lum-lum.roll(1,0),lum-lum.roll(1,1)],-1)
    gap=(grad(im)-grad(target)).abs().mean(-1)*255
    quality=[]
    for p in range(6):
        v=(hard==p)&mask&(m[...,0]>.5)
        quality.append(dict(n=int(v.sum()),mae=float(error[v].mean()) if v.any() else None,gradient=float(gap[v].mean()) if v.any() else None))
    z.append(dict(index=int(i),masked_mae=float(error[mask].mean()),gradient=float(gap[mask].mean()),parts=quality))
def fp(x):return hashlib.sha256(x.tobytes()).hexdigest()
def projection(V,K,buf,bundle):
    raw,m,d,parts=buf
    dz=smooth_depth(d,m,parts)
    y,x=t.where(m[...,0]>.10)
    out=raw.clone()
    for sy,sx in zip(y.split(8192),x.split(8192)):
        feat,col,cost,good,base=sample(bundle,V,K,(raw,m,dz,parts),(sy,sx))
        sharp=gpu([6.,12.,16.,16.,10.,13.])[parts[sy,sx].argmax(-1)]
        value=cost+feat[...,15].abs()*.35+feat[...,18]*27
        prob=(-value*sharp[:,None]).masked_fill(~good,-1e4).softmax(-1)
        rgb=(col*prob[...,None]).sum(1)
        out[sy,sx]=t.where(good.any(1)[:,None],rgb,base)*m[sy,sx]
    return out
def road_image(street,i):
    f=HOME/'out'/(street+'wide')/'pred'/('%02d.png'%i)
    return cv.imread(str(f))[:,:,::-1]/255.
@t.no_grad()
def first(street,kind):
    start=time.time();road=ROOT/'out'/street
    xyz,op,g,c=scene(CAR,road)
    labels=F.one_hot(t.load('out/data.pt',weights_only=True)[-1],6).float()
    dest=HOME/'out'/(kind+street);dest.mkdir(exist_ok=True)
    bundle=load_textures(c,kind=='native')
    scores=[];shots=[];L=np.load(ROOT/'cache/pts.npz')
    for i in L['test']:
        V=gpu(np.linalg.inv(L['pose'][i]));K=gpu(L['K'][i])
        buf=buffers(c,V,K,640,480,labels)
        im=projection(V,K,buf,bundle)
        score(scores,im,buf[1],buf[3],i)
        savepng(dest/('test-%02d.png'%i),im.cpu().numpy())
    for j,(i,a) in enumerate(zip(STATIONS,ANGLES),1):
        q,V,K,vis=frame(i,a,g,road,xyz,op)
        buf=buffers(c,V,K,800,600,labels)
        im=projection(V,K,buf,bundle)
        _,m,dep,_=buf;m=m.cpu().numpy()
        row=stat(i,a,m,dep.cpu().numpy(),vis,q)
        row['mask_id']=fp(m>.5);shots.append(row)
        savepng(dest/('%02d.png'%j),blend(road_image(street,i),im.cpu().numpy(),m,vis))
    (dest/'scores.json').write_text(json.dumps(dict(train=len(bundle[0]),kind=kind,street=street,tests=scores,shots=shots,seconds=time.time()-start),indent=1,allow_nan=False)+'\n')
    print(kind,street,np.mean([i['masked_mae']for i in scores]))
if __name__=='__main__':first(*sys.argv[1:3])
