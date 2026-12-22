"""Compiled sparse per-head intervention. Only receives value features from the hook."""
import torch
import torch.nn.functional as F
def edit(x,prev,other,z,step,layer):
    a,b,c=[F.normalize(t,dim=-1) for t in (x,prev,other)]
    early=(z['stamp']<=38).float()
    pressure,plastic,visibility,old=[z[k] for k in ('pressure','plastic','visibility','old')]
    risk=0.7832667
    shortage=torch.clamp(torch.zeros_like(early)+(0.0448773*1.0)+(0.5146799*plastic)+(0.5521325*risk),0.,1.)
    sim=(a*b).sum(-1,keepdim=True)
    cross=(a*c).sum(-1,keepdim=True)
    agreement=torch.sigmoid((sim-.18)*6.)
    heads=torch.where(sim>sim.median(dim=1,keepdim=True).values,agreement,agreement*.10)
    scale=z['gain']*(1.-.45*shortage)*(1.-.35*pressure)
    update=0.4716667*heads*(b-a*sim)-.32*(c-a*cross)*torch.relu(cross-sim+.18)
    schedule=[0,0,.25,.50,.78,.96,1.,.98,.90,.72,.58,.35,.18,0][step]
    move=scale[:,None,None]*schedule*update*{12:.7,24:1.,36:.82}[layer]
    move=move/(1.+move.norm(dim=-1,keepdim=True))
    changed=x.norm(dim=-1,keepdim=True)*F.normalize(a+move,dim=-1)
    return torch.where(z['allow'][:,None,None],changed,x)
