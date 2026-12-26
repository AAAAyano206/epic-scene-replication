"""Predict when a camera's high-frequency observation can safely refine the decoder.
The rays used to train this head are distinct from the R70 gate's training rays.
"""
from common import *
from optical import resolve

def inputs(v,parts,gate):
    feat,col,cost,good,prior=v
    first,primary=gate(*v)
    central,trust=resolve(*v,parts)
    z=(cost+feat[...,15].abs()*.35+feat[...,18]*27)
    weights=(-12*z).masked_fill(~good,-1e4).softmax(-1)
    sharp=t.where(good.any(1)[:,None],(weights[...,None]*col).sum(1),first)
    var=t.sqrt((((col-first[:,None]).square()*good[:,:,None]).sum(1)/good.sum(1,keepdim=True).clamp_min(1))+.0001)
    k=t.cat([first,sharp-first,central-first,prior-first,var,trust,primary,
             good.float().mean(1,keepdim=True),weights.amax(1,keepdim=True),
             z.masked_fill(~good,10.).amin(1,keepdim=True).clamp(0,4)],1)
    return k,first,sharp,central
def estimate(net,k,first,sharp,central,variant):
    logits=net(k)
    if variant=='conservative':
        # Only interpolate between the learned prior and measured colours.
        w=logits[:,:3].softmax(-1)
        return first+(sharp-first)*w[:,1:2]+(central-first)*w[:,2:3]
    # The low-amplitude residual is tied to observations, with an independent
    # colour correction for exposure mismatch. No new geometry is introduced.
    return first+.16*t.tanh(logits[:,:3])+.24*(sharp-first)*logits[:,3:4].sigmoid()+.24*(central-first)*logits[:,4:5].sigmoid()

def fit_residual(variant,bundle,make,gate):
    t.manual_seed(760);idx,(poses,ks,depth,tex)=bundle
    batches=[]
    with t.no_grad():
        for j in range(0,len(idx),2):
            V,K=poses[j],ks[j];buf=make(V,K,640,480)
            raw,m,d,part=buf
            inside=t.where((part[...,1]>.95)&(m[...,0]>.88))
            if len(inside[0])<512:continue
            rows=t.randint(0,len(inside[0]),(3072,),device='cuda')
            y,x=[a[rows]for a in inside]
            ref=read(tex[j:j+1],(t.stack([x+.5,y+.5],-1)/gpu([320,240])-1)[None])[0]
            v=sample(bundle,V,K,buf,(y,x),exclude=j)
            a=inputs(v,part[y,x],gate)
            ok=(ref[:,3]>.98)&(v[3].sum(1)>=2)
            batches.append([i[ok]for i in (*a,ref[:,:3])])
    *data,target=[t.cat(z) for z in zip(*batches)]
    net=nn.Sequential(nn.Linear(20,48),nn.SiLU(),nn.Linear(48,32),nn.SiLU(),nn.Linear(32,5)).cuda()
    opt=t.optim.AdamW(net.parameters(),lr=.0025)
    trace=[]
    for i in range(1000):
        sel=t.randint(0,len(target),(2048,),device='cuda')
        pred=estimate(net,*[v[sel]for v in data],variant)
        loss=((pred-target[sel]).square()+.000009).sqrt().mean()
        opt.zero_grad();loss.backward();opt.step()
        if i%200==0 or i==999:trace.append([i+1,float(loss.detach())])
    net.eval()
    def apply(v,parts):
        vals=inputs(v,parts,gate)
        out=estimate(net,*vals,variant).clamp(0,1)
        return t.where((v[3].sum(1)>=2)[:,None],out,vals[1])
    return apply,dict(train=len(target),steps=trace)
