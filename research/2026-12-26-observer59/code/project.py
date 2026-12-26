"""Pixel-aligned cross-view decoder on frozen 3D geometry with source dropout."""
from prepare import *
from appearance import linear,srgb
import torch.nn as nn
from PIL import Image
def buffers(c,V,K,W,H,labels):
    rgb,m=raster(*c[:4],t.cat([shade(None,c,V,K),labels],-1),V,K,W,H,mode='RGB+ED')
    return rgb[...,:3],m,rgb[...,-1],rgb[...,3:-1]/m.clamp_min(.001)

def sample(bundle,V,K,buf,subset,exclude=None):
    raw,alpha,dep,parts=buf
    idx,(poses,ks,depth,tex)=bundle
    camera=-(V[:3,3]@V[:3,:3])
    origins=-(poses[:,:3,3,None]*poses[:,:3,:3]).sum(1)
    center=gpu([0,.75,0])
    rank=(unit(origins-center)*unit((camera-center)[None])).sum(-1)
    if exclude is not None:rank[exclude]=-5
    top=rank.topk(14).indices
    M=poses[top];k=ks[top];cam=origins[top]
    y,xp=subset
    ij=t.stack([xp+.5,y+.5,t.ones_like(y)],1)
    pos=((ij@t.linalg.inv(K).T)*dep[y,xp][:,None]-V[:3,3])@V[:3,:3]
    eye=pos[None]@M[:,:3,:3].transpose(1,2)+M[:,:3,3][:,None,:]
    pr=eye@k.transpose(1,2)
    grid=pr[:,:,:2]/pr[:,:,2:].clamp_min(.05)/gpu([320,240])-1
    z,occ=read(depth[top],grid).unbind(-1);rgba=read(tex[top],grid)
    col=rgba[...,:3];err=(z-eye[...,2]).abs()
    dot=(unit(pos-camera)[None]*unit(pos[None]-cam[:,None])).sum(-1)
    cost=(1-dot)*32+(1-rank[top,None])*19+err*6.5
    valid=(rgba[...,3]>.98)&(occ>.65)&(err<.175)&(eye[...,2]>.05)
    base=raw[subset]/alpha[subset].clamp_min(.01)
    q=valid.float()[...,None]
    avg=(q*col).sum(0)/q.sum(0).clamp_min(1)
    feat=t.cat([col,col-avg[None],col-base[None],parts[subset][None].expand(len(top),-1,-1),
                t.stack([err.clamp_max(.3)*6,occ,(1-dot)*10,1-rank[top,None]+0*err,grid.abs().amax(-1).clamp_max(2)],-1)],-1)
    return feat.transpose(0,1).contiguous(),col.transpose(0,1),cost.T,valid.T,base
def mix(data,method,net):
    feat,col,cost,valid,base=data
    logits=-cost*5.
    if method=='coherent':logits=-cost*15.
    if method=='learned':logits=-cost*2+net(feat).squeeze(-1)
    pred=(col*logits.masked_fill(~valid,-1e4).softmax(-1)[...,None]).sum(1)
    return t.where(valid.any(1)[:,None],pred,base)
def fit_net(c,bundle,labels):
    batch=[];idx,(poses,ks,depth,tex)=bundle
    for j in range(0,len(idx),3):
        V,K=poses[j],ks[j];buf=buffers(c,V,K,640,480,labels)
        s=t.where(buf[1][:,:,0]>.72)
        if len(s[0])<512:continue
        rnd=t.randint(0,len(s[0]),(4096,),device='cuda');sub=tuple(v[rnd]for v in s)
        y,x=sub
        ref=read(tex[j:j+1],(t.stack([x+.5,y+.5],-1)/gpu([320,240])-1)[None])[0]
        vals=sample(bundle,V,K,buf,sub,exclude=j)
        ok=(ref[:,3]>.98)&(vals[3].sum(1)>=2)
        batch.append(tuple(v[ok]for v in (*vals,ref[:,:3])))
    *data,ref=[t.cat(v)for v in zip(*batch)]
    net=nn.Sequential(nn.Linear(20,48),nn.SiLU(),nn.Linear(48,24),nn.SiLU(),nn.Linear(24,1)).cuda()
    opt=t.optim.AdamW(net.parameters(),lr=.003)
    trace=[]
    for i in range(1100):
        ii=t.randint(0,len(ref),(2048,),device='cuda')
        loss=(mix([a[ii] for a in data],'learned',net)-ref[ii]).abs().mean()
        opt.zero_grad();loss.backward();opt.step()
        if i%200==0 or i==1099:trace.append([i+1,float(loss.detach())])
    return net.eval(),dict(train_pixels=len(ref),history=trace)
def run(method,street):
    t.manual_seed(659);start=time.time();road=ROOT/'out'/street
    dest=HOME/'out'/(method+street);dest.mkdir(exist_ok=True)
    xyz,op,g,c=scene(CAR,road)
    labels=F.one_hot(t.load('out/data.pt',weights_only=True)[-1],6).float()
    os.chdir(ROOT);bundle=load_sources(CAR,c);os.chdir(HOME)
    net,train=fit_net(c,bundle,labels) if method=='learned' else (None,{})
    @t.no_grad()
    def render(V,K,w,h):
        buf=buffers(c,V,K,w,h,labels)
        raw,alpha,dep,parts=buf
        y,x=t.where(alpha[...,0]>.10)
        n=0
        for sy,sx in zip(y.split(24576),x.split(24576)):
            a=sample(bundle,V,K,buf,(sy,sx));pred=mix(a,method,net)
            n+=int(a[3].any(1).sum())
            raw[sy,sx]=pred*alpha[sy,sx]
        return raw,alpha,dep,parts,n/len(y)
    tests=[];shots=[];L=np.load(ROOT/'cache/pts.npz')
    for i in L['test']:
        V=gpu(np.linalg.inv(L['pose'][i]));K=gpu(L['K'][i])
        out,m,d,parts,coverage=render(V,K,640,480)
        ref=gpu(np.array(Image.open(ROOT/'cache'/('%03d.png'%i))))/255.
        mask=ref[...,3]>.5
        e=(ref[...,:3]*ref[...,3:]-out).abs().mean(-1)*255
        group=parts.argmax(-1);sel=mask&(m[...,0]>.5)
        mets=[dict(n=int((sel&(group==j)).sum()),mae=float(e[sel&(group==j)].mean()) if (sel&(group==j)).any() else None) for j in range(6)]
        tests.append(dict(index=int(i),masked_mae=float(e[mask].mean()),coverage=coverage,parts=mets))
        savepng(dest/('test-%02d.png'%i),out.cpu().numpy())
    for j,(i,a) in enumerate(zip(STATIONS,ANGLES),1):
        q,V,K,vis=frame(i,a,g,road,xyz,op)
        im,m,dep,_,coverage=render(V,K,800,600)
        im,m,dep=[x.cpu().numpy() for x in (im,m,dep)]
        bg=cv.imread(str(HOME/'out'/(street+'wide')/'pred'/('%02d.png'%i)))[:,:,::-1]/255.
        sh=stat(i,a,m,dep,vis,q);sh['mask_id']=__import__('hashlib').sha256((m>.5).tobytes()).hexdigest()
        sh['coverage']=coverage;shots.append(sh)
        savepng(dest/('%02d.png'%j),blend(bg,im,m,vis))
    data=dict(mode=method,street=street,tests=tests,shots=shots,trace=train,seconds=round(time.time()-start,2))
    (dest/'scores.json').write_text(json.dumps(data,indent=1,allow_nan=False)+'\n')
    print(method,street,np.mean([i['masked_mae'] for i in tests]),data['seconds'])
if __name__=='__main__':run(*sys.argv[1:3])
