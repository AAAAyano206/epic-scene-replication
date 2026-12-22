"""Single-shot clean-latent corrections. Work on spatial cells, not output pixels."""
import torch
import torch.nn.functional as F
def unpack(x):
    assert x.shape==(32256,96)
    return x.reshape(32,24,42,24,2,2).permute(0,1,4,2,5,3).reshape(-1,24)
def pack(x):
    return x.reshape(32,24,2,42,2,24).permute(0,1,3,5,2,4).reshape(-1,96)
def band(x):
    m=x.reshape(32,48,84,24).permute(0,3,1,2)
    return x-F.avg_pool2d(m,3,1,1,count_include_pad=False).permute(0,2,3,1).reshape(-1,24)
def apply(ref,pred,z,step):
    dest=z['dst']
    door=(z['part']==3)[:,None]
    x=unpack(pred)
    def pull(v):return (v[z['donor']]*z['weight'][:,:,None]).sum(1)
    # Upper spatial band of the original appearance reference, no DC copy.
    prior=pull(band(unpack(ref)))
    now=band(x)[dest]
    similarity=F.cosine_similarity(prior,now,dim=1)[:,None]
    hold=(prior-now)*(.48+.52*torch.sigmoid(4*(similarity-.12)))
    # Same-time local contraction of the estimated clean sample; no recurrence.
    pressure=pull(x)-x[dest]
    taper=[.25,.55,.76,.93,1.,1.,.96,.85,.70,.42][step-3]
    change=z['gain'][:,None]*taper*torch.where(door,hold,pressure)
    limit=.47*x[dest].norm(dim=1,keepdim=True)
    change=change*(limit/change.norm(dim=1,keepdim=True).clamp_min(1.e-7)).clamp_max(1.)
    delta=torch.zeros_like(x)
    delta[dest]=change
    return pack(delta),dict(rms=float(change.square().mean().sqrt()),cells=len(dest),
        door=int(door.sum()),maximum=float(change.norm(dim=1).max()))
