"""Per-edge corrections in tangent space. Only scalar correlations cross time."""
import torch
import torch.nn.functional as F
from transport import unpack,pack
def update(x,bank,step,reference):
    def flatten(z):
        return unpack(z.contiguous(),32,24,42).permute(0,2,3,1).reshape(-1,24)
    seq=flatten(x)
    a,b=bank['a'],bank['b']
    u=F.normalize(seq,dim=1)
    ua,ub=u[a],u[b]
    actual=(ua*ub).sum(1)
    ref=F.normalize(flatten(reference),dim=1)
    source=(ref[a]*ref[b]).sum(1)
    index=bank['peer']
    values=actual[index.clamp_min(0)].masked_fill(index<0,float('nan'))
    consensus=torch.nanmedian(values,dim=1).values.nan_to_num()
    spread=torch.nanmedian((values-consensus[:,None]).abs(),dim=1).values.nan_to_num().clamp(0,1)
    error=torch.zeros_like(actual)
    error = error + (bank["part"]==1) * 0.79301 * (torch.tanh(2*(0.54053*(actual-consensus)+0.45947*(actual-source)))*.5*(1+.4*spread))
    error = error + (bank["part"]==2) * 0.75389 * ((0.60050*(actual-consensus)+0.39950*(actual-source))*(1+.4*spread))
    error = error + (bank["part"]==0) * 0.61426 * (actual-consensus)
    error = error + (bank["part"]==3) * 0.54298 * (actual-consensus)
    weight=bank['risk'][:,None]
    err=error[:,None]*weight
    grad=torch.zeros_like(u).index_add_(0,a,-err*ub).index_add_(0,b,-err*ua)
    degree=torch.zeros_like(u[:,:1]).index_add_(0,a,weight).index_add_(0,b,weight)
    tangent=(grad-u*(u*grad).sum(1,keepdim=True))/degree.clamp_min(1.)
    t=[0,0,.06,.1,.22,.35,.52,.61,.7,.79,.82,.74,.46,.16][step]
    tangent=tangent/tangent.norm(dim=1,keepdim=True).clamp_min(1.)
    corrected=F.normalize(u+t*tangent,dim=1)*seq.norm(dim=1,keepdim=True)
    delta=torch.where((degree>0)&(t>0),corrected-seq,0.)
    return pack(delta.view(32,48,84,24).permute(0,3,1,2))
