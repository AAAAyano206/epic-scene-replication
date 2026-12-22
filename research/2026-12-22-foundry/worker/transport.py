"""New H3 conditioning interface. Act on the 24-channel, unpacked VAE field only."""
import numpy as np
import torch
from torch.nn import functional as F
import hashlib
import ast


def unpack(rows,t,h,w):
    # SGLang packs [C,1,2,2] in the channel tail, with time-major spatial rows.
    return rows.view(t,h,w,24,2,2).permute(0,3,1,4,2,5).reshape(t,24,h*2,w*2)


def pack(x):
    t,c,H,W=x.shape
    return x.reshape(t,c,H//2,2,W//2,2).permute(0,2,4,1,3,5).reshape(-1,c*4)


def run(rows,bank,t,h,w):
    # The generator emits only arithmetic over named, bounded input tensors.
    file=bank.with_suffix('.field.npz')
    if not file.exists():return rows,None
    code=bank.with_suffix('.expr').read_text()
    names={'body','roof','rear','axle','wear','confidence','reveal','motion','contact','history','error','decel'}
    with np.load(file,allow_pickle=False) as schema:
        if 'trust' in schema.files:
            assert 'structure' in schema.files
            names.update(('trust','structure'))
    tree=ast.parse(code,mode='eval')
    assert len(list(ast.walk(tree)))<=1600
    for node in ast.walk(tree):
        assert isinstance(node,(ast.Expression,ast.Load,ast.BinOp,ast.Mult,ast.Add,ast.Sub,ast.Name,ast.UnaryOp,ast.USub,ast.Constant))
        if isinstance(node,ast.Name):assert node.id in names
        if isinstance(node,ast.Constant):assert type(node.value) in (int,float) and abs(node.value)<=20
    with np.load(file,allow_pickle=False) as z:
        assert (t,h,w)==(32,24,42)
        terms={k:torch.tensor(z[k],dtype=torch.float32) for k in names}
        for a in terms.values():
            assert a.shape in ((t,h*2,w*2,2),(t,h*2,w*2,1)) and bool(torch.isfinite(a).all())
        flow=eval(compile(tree,'equation','eval'),{'__builtins__':{}},terms)
        assert flow.shape==(t,h*2,w*2,2) and bool(torch.isfinite(flow).all())
        limit=float(z['limit'])
        assert 0<limit<=34
        flow=flow/torch.clamp(torch.linalg.vector_norm(flow,dim=-1,keepdim=True)/limit,min=1.)
        features=unpack(rows.contiguous(),t,h,w)
        assert torch.equal(rows,pack(features))
        y,x=torch.meshgrid(torch.linspace(-1,1,h*2),torch.linspace(-1,1,w*2),indexing='ij')
        grid=torch.stack((x,y),-1)[None]-flow*torch.tensor([2/(16*(w*2-1)),2/(16*(h*2-1))])
        moved=F.grid_sample(features,grid,mode='bicubic',padding_mode='border',align_corners=True)
        out=torch.where(flow.abs().sum(-1)[:,None]>0.025,moved,features)
        # Optional second-generation innovation fields. Never combine adjacent RGB frames.
        if 'innovation' in z.files:
            gain=torch.tensor(z['innovation'],dtype=torch.float32).permute(0,3,1,2)
            assert gain.shape==(t,1,h*2,w*2) and float(gain.abs().max())<=.45
            high=out-F.avg_pool2d(out,3,1,1,count_include_pad=False)
            out=out+gain*high
        updated=pack(out)
        changed=(updated-rows).square().mean(1).sqrt()
        assert torch.isfinite(updated).all() and changed.max()>0
        meta=dict(expr_sha256=hashlib.sha256(code.encode()).hexdigest(),
                  file_sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
                  rows_changed=int((changed>.0001).sum()),peak=float(changed.max()),
                  event_rms=float((out[10:17]-features[10:17]).square().mean().sqrt()),
                  outside_rms=float((out[:6]-features[:6]).square().mean().sqrt()),
                  peak_px=float(flow.norm(dim=-1).max()),inputs=sorted({a.id for a in ast.walk(tree) if isinstance(a,ast.Name)}))
    return updated,meta
