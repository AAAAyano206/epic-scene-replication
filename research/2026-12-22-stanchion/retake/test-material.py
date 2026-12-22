"""Check the actual CUDA kernels and disjoint support before a model call."""
from pathlib import Path
import torch, numpy as np, json, runpy
root=Path(__file__).resolve().parent
fields=root/'evidence' if (root/'evidence').exists() else root.parent/'clips'
m=runpy.run_path(str(root/'material.py'))
torch.manual_seed(9652259)
a=torch.randn(32256,96,device='cuda')
b=torch.randn_like(a)
assert torch.equal(a,m['pack'](m['unpack'](a)))
# Check spatial layout independently, including the channel and corner indices.
ix=m['unpack'](b).reshape(32,48,84,24)
assert torch.equal(ix[13,17,42],b[13*1008+8*42+21].reshape(24,2,2)[:,1,0])
diff={};stats={}
for name in ['memory','strain','coupled']:
    with np.load(fields/(name+'.material.npz')) as f:
        z={k:torch.from_numpy(f[k]).cuda() for k in f.files}
    y,s=m['apply'](a,b,z,7)
    live=m['unpack'](y).abs().sum(1)>0
    mask=torch.zeros_like(live)
    mask[z['dst']]=True
    assert not (live & ~mask).any() and live.any() and torch.isfinite(y).all()
    diff[name]=y
    stats[name]=s
assert torch.allclose(diff['memory']+diff['strain'],diff['coupled'],atol=1.e-6)
print(json.dumps(dict(test='synthetic_float32',layout=True,no_spill=True,disjoint=True,stats=stats)))
