"""Finite round-trip and energy tests for the injected operator on CUDA. No H3 call."""
from pathlib import Path
import sys,torch,json
from transport import run,unpack,pack
torch.set_num_threads(1)
torch.manual_seed(9021)
dev=torch.device('cuda')
a=torch.randn((32*24*42,96))
assert torch.equal(pack(unpack(a.cuda(),32,24,42)),a.cuda())
for item in sys.argv[1:]:
    b,stats=run(a,Path(item),32,24,42)
    ref=b.to(dev)
    v=torch.zeros_like(ref)
    v.add_((ref-a.to(dev))/.88)
    assert v.isfinite().all() and (v[:6048]==0).all()
    stats.update(device=torch.cuda.get_device_name(),type='synthetic_operator_check',cuda_correction=float(v.square().mean().sqrt()))
    print(json.dumps(stats))
