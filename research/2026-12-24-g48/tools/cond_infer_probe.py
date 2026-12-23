#!/usr/bin/env python3
"""Inference-only condition ablation on the tiny G48 physics-condition adapter.
Loads a trained adapter checkpoint, rebuilds the same holdout latents/conditions,
and compares holdout x0 RMSE with intact vs time-permuted vs zero conditions.
No H3 runtime is loaded; only the tiny local adapter class and saved tensors.
"""
import argparse, json, sys, time
from pathlib import Path
import numpy as np, torch
HERE=Path(__file__).resolve().parent; ROOT=HERE.parent
sys.path.insert(0,str(ROOT/'h3'))
from adapter import PhysicsConditionAdapter, make_cond_tensor, GRID_T, GRID_H, GRID_W, LATENT_CHANNELS
from train_adapter import sigma_schedule
ap=argparse.ArgumentParser(); ap.add_argument('--ckpt',required=True); ap.add_argument('--rows',required=True); ap.add_argument('--atlas',required=True); ap.add_argument('--out',required=True); ap.add_argument('--device',default='cpu'); ap.add_argument('--perm-from',default=''); a=ap.parse_args()
torch.manual_seed(4842); np.random.seed(4842); dev=torch.device(a.device)
pack=torch.load(a.ckpt,map_location='cpu',weights_only=False); cfg=pack['config']
t_map=cfg['t_map']; hold=sorted(int(x) for x in cfg['holdout']); hold_idx=hold
z=torch.from_numpy(np.load(a.rows,allow_pickle=False)['rows'].astype(np.float32).reshape(GRID_T,GRID_H,GRID_W,LATENT_CHANNELS))
cond=make_cond_tensor(a.atlas,t_map)
if a.perm_from:
 perm=json.loads(Path(a.perm_from).read_text())['cond_shuffle_perm']
else:
 g=torch.Generator().manual_seed(4842+1); perm=torch.randperm(GRID_T,generator=g).tolist()
m=PhysicsConditionAdapter(cfg['channels'],cfg['hidden']).to(dev); m.load_state_dict(pack['state_dict']); m.eval()
sigmas=sigma_schedule()
res={}
with torch.no_grad():
 for mode in ('intact','shuffled','zero'):
  cbase=cond if mode=='intact' else (cond[perm] if mode=='shuffled' else torch.zeros_like(cond))
  x0=z[hold_idx].to(dev); c=cbase[hold_idx].to(dev); vals=[]
  for si,sig in enumerate([sigmas[1],sigmas[4],sigmas[7],sigmas[9],sigmas[11],sigmas[13]]):
   torch.manual_seed(cfg['seed']+si+sum(hold_idx)); eps=torch.randn_like(x0)
   xt=(1.0-sig)*x0+sig*eps; ti=torch.tensor(hold_idx,device=dev,dtype=torch.long).unsqueeze(0)
   pred=m(xt.unsqueeze(0),c.unsqueeze(0),torch.tensor(sig,device=dev),t_idx=ti)[0]
   xp=xt+sig*pred
   vals.append({'sigma':round(sig,3),'x0_rmse':round(float((xp-x0).square().mean().sqrt().item()),5),'v_cos':round(float(torch.nn.functional.cosine_similarity(pred.flatten(),((x0-xt)/sig).flatten(),dim=0).item()),4)})
  res[mode]={'per_sigma':vals,'mean_x0_rmse':round(float(np.mean([v['x0_rmse'] for v in vals])),5),'mean_v_cos':round(float(np.mean([v['v_cos'] for v in vals])),4)}
out={'device':str(dev),'device_name':(torch.cuda.get_device_name(dev) if dev.type=='cuda' else str(dev)),'ckpt':a.ckpt,'perm':perm,'results':res}
Path(a.out).write_text(json.dumps(out,ensure_ascii=False,indent=2)); print(json.dumps({k:v for k,v in out.items() if k!='perm'},ensure_ascii=False))
