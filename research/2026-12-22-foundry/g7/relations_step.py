"""Load reviewed operator once per isolated job. State is attached to the video request."""
from pathlib import Path
import torch,numpy as np,runpy,hashlib

def initialize(bank):
    p=bank.with_suffix('.state.npz')
    if not p.is_file():return None
    m=bank.with_suffix('.py')
    with np.load(p,allow_pickle=False) as z:
        a={k:torch.from_numpy(z[k].copy()) for k in z.files}
    return runpy.run_path(str(m))['update'],a,dict(program=hashlib.sha256(m.read_bytes()).hexdigest(),
            state=hashlib.sha256(p.read_bytes()).hexdigest())

def apply(job,target,velocity,sigma,step,base,reference):
    program,state,info=job
    for k,v in state.items():state[k]=v.to(target.device)
    x=target.float()+sigma*velocity.float()+base
    delta=program(x,state,step,reference)
    assert delta.shape==x.shape and torch.isfinite(delta).all()
    scale=delta.square().mean(1).sqrt()
    assert scale.max()<4
    return delta,dict(**info,step=step,rms=float(scale.square().mean().sqrt()),
               peak=float(scale.max()),changed=int((scale>1e-5).sum()))
