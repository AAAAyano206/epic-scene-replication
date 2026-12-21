"""Coarsened structural shell. Driven by cached vault and road contact. No rigid-body feedback."""
import numpy as np, torch, json, time
from pathlib import Path
from torch.nn import functional as F
torch.set_num_threads(1)
def graph():
 m=np.load('body/taurus-structure.npz')['mesh']
 # Only the load-bearing steel proxy, excluding laminated glass.
 t=m.reshape(-1,3,16);p=t[t[:,0,8]!=3,:,:3].reshape(-1,3).astype(float)
 cell=np.clip(np.rint((p+[1.15,2.55,.75])/.10),0,[23,51,17]).astype('i')
 q,group=np.unique(cell,axis=0,return_inverse=True);group=group.ravel()
 x=np.array([np.bincount(group,weights=p[:,k])/np.bincount(group)for k in range(3)]).T
 tri=group.reshape(-1,3)
 e=np.unique(np.sort(np.stack((tri,np.roll(tri,-1,axis=1)),axis=-1).reshape(-1,2),axis=1),axis=0)
 e=e[e[:,0]!=e[:,1]]
 return q,x,e
def solve():
 t=time.monotonic()
 q,x,e=graph()
 device='cuda'
 asgpu=lambda a:torch.as_tensor(a,dtype=torch.float32,device=device)
 X=asgpu(x);a,b=torch.as_tensor(e.T,device=device)
 z=X[:,2];side=X[:,0].sign()
 base=(X[a]-X[b]).norm(dim=1).clamp_min(.001)
 weight=1./torch.bincount(torch.cat([a,b]),minlength=len(x)).float().clamp_min(1.)
 roof=((z-.35)/.35).clamp(0,1)
 wall=((X[:,0].abs()-.49)/.23).clamp(0,1)*((z+.41)/.31).clamp(0,1)
 span=torch.exp(-((X[:,1]+.12)/1.17)**4)
 w=np.load('world.npz');duration=690
 reaction=asgpu(w['roof_reaction'][:duration])
 load=asgpu(w['crush'][:duration])
 vault=asgpu(w['ledger'][:duration,0]);vault=vault/vault.max().clamp_min(1.)
 maximum=torch.zeros_like(X);rest=base.clone();offset=maximum.clone();speed=maximum.clone()
 # Use a reduced elastic lattice fitted directly to imported shell connectivity.
 # Yield values and attachment rates are assumed. Rest lengths retain plastic deformation.
 idx=torch.as_tensor(q[:,0]+24*(q[:,1]+52*q[:,2]),device=device)
 occ=asgpu(np.zeros((1,1,18,52,24)));occ.flatten()[idx]=1.
 smooth=lambda v:F.avg_pool3d(v,3,1,1,count_include_pad=False)
 density=smooth(smooth(occ)).clamp_min(.03)
 bins=torch.zeros((3,24*52*18),device=device);stats=[];out=[]
 for frame in range(duration):
  if frame>=72:
   strength=load[frame,(side>0).long()]
   drive=reaction[frame,(side>0).long()]/90000.
   phase=wall*span
   # Local impact from the vault at negative X, frictional scrape on the opposite sill.
   stress=vault[frame]*(side<0).float()*phase
   scrape=phase*(side>0).float()*min(1.,max(0,(frame-124)/12))
   target=maximum.clone()
   target[:,0]+=-side*wall*strength*.58*roof
   target[:,1]+=side*span*strength*.21*roof
   target[:,2]-=roof*strength*.31
   for sub in range(4):
    pos=X+offset
    v=pos[a]-pos[b];length=v.norm(dim=1).clamp_min(.001)
    strain=(length-rest)/base
    plastic=(strain-strain.clamp(-.04,.055))*.18
    rest=(rest+base*plastic).maximum(base*.68).minimum(base*1.25)
    forces=v*((length-rest)/length)[:,None]
    elastic=torch.zeros_like(X).index_add_(0,a,-forces).index_add_(0,b,forces)*weight[:,None]
    speed=.8*speed+.49*elastic+.078*(target-offset)
    speed[:,0]+=.009*stress-.00058*scrape
    speed[:,2]-=.0038*drive*roof
    offset=(offset+speed).clamp(-.097,.097)
    # Permanent buckling at two loaded skins with different support conditions.
    maximum[:,0]=torch.where(side<0,torch.maximum(maximum[:,0],offset[:,0]*.86),torch.minimum(maximum[:,0],offset[:,0]*.73))
   bins[:,idx]=offset.T
  field=smooth(smooth(bins.reshape(1,3,18,52,24)))/density
  out.append(field[0].permute(1,2,3,0).half())
  stats.append(torch.stack([offset.norm(dim=1).max(),((rest/base-1.).abs()>.002).sum().float(),(rest-base).abs().sum()]))
 result=torch.stack(out).cpu().numpy()
 stats=torch.stack(stats).cpu().numpy();assert np.isfinite(result).all() and np.max(abs(result[:72]))==0
 np.savez_compressed('assets/buckle.npz',offset=result)
 np.savetxt('logs/buckle.tsv',stats,fmt=['%.6f','%d','%.6f'],delimiter='\t',header='max_node_displacement_m\tyielded_edges_above_0.2pct\tpermanent_length_change_abs_sum_m')
 report=dict(nodes=len(x),edges=len(e),max_displacement_m=float(stats[:,0].max()),plastic_edges_last=int(stats[-1,1]),seconds=time.monotonic()-t,device=torch.cuda.get_device_name(),substeps=4,model='coarse edge springs, clamped plastic rest strain, imposed loads, one way')
 Path('logs/buckle.json').write_text(json.dumps(report,indent=2)+'\n')
 print(report)
if __name__=='__main__':solve()
