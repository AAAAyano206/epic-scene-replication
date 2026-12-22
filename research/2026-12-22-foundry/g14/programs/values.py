"""Per-head same-part memory with cross-edge repulsion and a physical event gate."""
import torch
import torch.nn.functional as F
def edit(x,prev,other,z,step,layer):
    a,b,c=[F.normalize(t,dim=-1) for t in (x,prev,other)]
    similarity=(a*b).sum(-1,keepdim=True)
    cross=(a*c).sum(-1,keepdim=True)
    strength=z['gain'][:,None,None]
    protection=z['freeze'][:,None,None]
    schedule=[0,0,.2,.44,.75,1.,1.,.95,.86,.7,.45,.28,.15,0][step]
    follow=torch.sigmoid(5*(similarity-.22))
    repel=(cross-.12).clamp(0,.7)
    term=(.32+.14*protection)*follow*(b-similarity*a)-.29*repel*(c-cross*a)
    direction=term*strength*schedule*{12:.75,24:1.,36:.8}[layer]
    return x.norm(dim=-1,keepdim=True)*F.normalize(a+direction,dim=-1)
