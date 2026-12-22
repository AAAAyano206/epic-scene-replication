"""Independent material-memory and strain-transport terms in H3 V heads."""
import torch
import torch.nn.functional as F
def edit(x,prev,other,z,step,layer):
    a,b,c=[F.normalize(t,dim=-1) for t in (x,prev,other)]
    sim=(a*b).sum(-1,keepdim=True)
    cross=(a*c).sum(-1,keepdim=True)
    held=(z['part']==3)[:,None,None]
    # Memory is keyed by body vertex. Reject low affinity to avoid copying road.
    affinity=torch.sigmoid(6*(sim-.10))
    edge=(cross-.18).clamp(0,.7)
    repel=(c-cross*a)*edge
    keep=(.44+.44*affinity)*(b-sim*a)-.22*repel
    # For roof cells b is sampled upstream of the projected local displacement.
    press=(.52+.22*z['force'][:,None,None])*(b-sim*a)
    t=[0.,0.,.22,.5,.72,.9,1.,1.,.96,.88,.75,.6,.4,0.][step]
    d=torch.where(held,keep,press)*z['gain'][:,None,None]*t*{12:.8,24:1.,36:.94}[layer]
    d=d*(.56/d.norm(dim=-1,keepdim=True).clamp_min(.56))
    return x.norm(dim=-1,keepdim=True)*F.normalize(a+d,dim=-1)
