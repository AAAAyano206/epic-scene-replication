"""Clean-state object memory at each flow step. Never mix decoded video frames."""
import torch
import torch.nn.functional as F
from transport import unpack,pack

def update(x,bank,step):
    y=unpack(x.contiguous(),32,24,42)
    seq=y.permute(0,2,3,1).reshape(-1,24)
    dst,src,w=bank['dst'],bank['src'],bank['weight'][:,None]
    q,v=seq[dst],seq[src]
    # Nonlocal means with an angular gate and a residual cap. Time axis stays unchanged.
    sim=F.cosine_similarity(q,v,dim=1)[:,None]
    alpha=w*torch.sigmoid((sim-.23)*6)
    sums=seq.new_zeros((len(seq),1)).index_add_(0,dst,alpha)
    residual=torch.zeros_like(seq).index_add_(0,dst,alpha*(v-q))/sums.clamp_min(.60)
    rms=residual.square().mean(1,keepdim=True).sqrt()
    limit=.38*seq.square().mean(1,keepdim=True).sqrt().clamp_min(.10)
    correction=residual*torch.clamp(limit/rms.clamp_min(1e-6),max=1.)
    strength=[0,0,0,.06,.10,.18,.26,.34,.40,.47,.51,.50,.36,.14][step]
    return pack((correction*strength).view(32,48,84,24).permute(0,3,1,2))
