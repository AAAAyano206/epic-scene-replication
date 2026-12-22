"""Exercise the actual transport and untouched-area invariant without loading model weights."""
import sys,torch
from pathlib import Path
from transport import run,pack,unpack
torch.set_num_threads(2)
g=torch.Generator().manual_seed(297)
a=torch.randn((32*24*42,96),generator=g)
assert torch.equal(pack(unpack(a,32,24,42)),a)
assert run(a,Path('untouched.npz'),32,24,42)[0] is a
for name in sys.argv[1:]:
    out,meta=run(a,Path(name),32,24,42)
    assert meta['outside_rms']==0 and meta['rows_changed']>0 and torch.isfinite(out).all()
    print(name,meta,flush=True)
