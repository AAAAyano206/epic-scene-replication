"""Output correction inside H3 attention, using only target video rows."""
import torch
import torch.nn.functional as F

def edit(out,pos,z,step,layer):
    # Norm-preserving agreement with temporally linked, visible structure tokens.
    r=pos[z['rows']]
    x=out.index_select(0,r).float()
    peer=out.index_select(0,pos[z['src']]).float()
    u=F.normalize(x,dim=1)
    v=F.normalize(peer,dim=1)
    rev=z['back']
    cosine=(u[rev]*v).sum(1,keepdim=True)
    alpha=z['weight'][:,None]*torch.sigmoid((cosine-.20)*6.)
    norm=x.norm(dim=1,keepdim=True)
    total=alpha.new_zeros((len(x),1)).index_add_(0,rev,alpha)
    m=torch.zeros_like(u).index_add_(0,rev,alpha*v)/total.clamp_min(.30)
    tangent=m-u*(u*m).sum(1,keepdim=True)
    schedule=[0,0,.14,.31,.56,.76,.86,.92,.88,.72,.52,.30,.10,0][step]
    gain=schedule*{12:.66,24:1.,36:.81}[layer]*z['strength'][:,None]
    y=norm*F.normalize(u+gain*tangent,dim=1)
    unchanged=torch.where(gain>0,y,x).to(out.dtype)
    # Distinguish two visible edges even under poor temporal tracking.
    ix,neighbor=z['contact'].T
    right=F.normalize(out.index_select(0,pos[neighbor]).float(),dim=1)
    left=u[ix]
    sim=(right*left).sum(1,keepdim=True)
    target=sim.median().detach()
    conf,pressure,plastic=z['signals'].T
    error=(sim-target).clamp(-.45,.45)
    wt=(conf*(.25+.75*pressure)*(.72+.28*plastic))[:,None]
    edge=-(right-left*sim)*error*wt
    direction=torch.zeros_like(u).index_add_(0,ix,edge)
    scale=direction.norm(dim=1,keepdim=True).clamp_min(.5)
    active=direction.abs().sum(1,keepdim=True)>0
    y=torch.where(active,norm*F.normalize(F.normalize(y,dim=1)+0.336057*schedule*direction/scale,dim=1),y)
    gain=torch.where(active,torch.ones_like(gain),gain)
    z['_extra']=(torch.where(gain>0,y,x).to(out.dtype).float()-unchanged.float()).square().mean(1).sqrt()
    return r,torch.where(gain>0,y,x).to(out.dtype),cosine.mean()
