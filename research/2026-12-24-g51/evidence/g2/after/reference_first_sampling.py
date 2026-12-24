#!/usr/bin/env python3
"""G2 Reference-First Velocity Winsorization (RFVW) for MiniMax-H3 inference.

Failure being treated: G1 no-effect reference still produced large warm flashes in all 3 seeds,
and timing prompt explicitly enumerated transient orange sparks.  We reduce the prompt prior
(no transient-effect enumeration) and add an output-side robust velocity guard: for each
denoise step, row norms of the predicted video velocity are winsorized at cap_mult x the
cross-row median.  This is adapted from percentile/dynamic clipping of x0 predictions
(Imagen, Saharia et al. 2022) to velocity predictions, leaving ordinary rows untouched and
preserving their directions.  It is deliberately model-agnostic, parameter-light and
fail-open; it never modifies upstream files or weights.

The public helper `winsorize_numpy` is the reference arithmetic. The runtime wrapper uses
Torch on the serving GPU and appends per-step diagnostics for audit. Environment flags:
G51_RFVW=1 to enable; G51_RFVW_CAP=3.0 cap multiple; G51_RFVW_LOG optional JSONL path.
"""
from __future__ import annotations
import json, os, time
from pathlib import Path
import numpy as np

VERSION = "g51-reference-first-rfvw-v2.0.0"

def winsorize_numpy(v, cap_mult=3.0):
    """Limit each token's last-axis vector norm to cap_mult * median(norm)."""
    a=np.asarray(v,dtype=np.float32)
    if a.size==0: return a.copy(), {'median_norm':0.,'max_norm':0.,'clipped':0,'cap':0.}
    norms=np.linalg.norm(a,axis=-1)
    med=float(np.median(norms)); cap=float(med*cap_mult)
    if not np.isfinite(cap) or cap<=0: return a.copy(), {'median_norm':med,'max_norm':float(norms.max()),'clipped':0,'cap':cap}
    fac=np.minimum(1.0,cap/np.maximum(norms,1e-12))
    out=a*fac[...,None]
    return out, {'median_norm':med,'max_norm':float(norms.max()),'clipped':int((fac<0.9999).sum()),'cap':cap}

def _torch_winsorize(x, cap_mult, torch):
    f=x.float()
    norms=f.norm(dim=-1)
    if norms.numel()==0: return x
    med=torch.median(norms.reshape(-1))
    cap=med*cap_mult
    if not bool(torch.isfinite(cap)) or float(cap)<=0: return x
    fac=torch.clamp(torch.maximum(norms, torch.tensor(1e-12,device=norms.device,dtype=norms.dtype)).div(cap),min=1.0)  # >1 means shrink factor
    # clamp is inverted below for numerical safety; fac is never < 1
    inv=1.0/fac
    out=(f*inv.unsqueeze(-1)).to(x.dtype)
    stats={'median_norm':float(med),'max_norm':float(norms.max()),'clipped':int((fac>1.0001).sum()),'cap':float(cap)}
    return out,stats

def wrap_denoise_loop(orig):
    def wrapped(*args, **kwargs):
        if os.environ.get("G51_RFVW") != "1":
            return orig(*args, **kwargs)
        import torch
        cap=float(os.environ.get("G51_RFVW_CAP","3.0"))
        log=Path(os.environ.get("G51_RFVW_LOG", str(Path(__file__).resolve().parents[3]/".runtime/g51/logs/rfvw-runtime.jsonl")))
        prior=kwargs.get("model_forward", None)
        def guarded(model, fk, step):
            va=prior(model, fk, step) if prior is not None else model(**fk)
            try:
                if isinstance(va,(tuple,list)) and len(va)>=1 and torch.is_tensor(va[0]):
                    out,stats=_torch_winsorize(va[0],cap,torch)
                    ev={'utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'pid':os.getpid(),'version':VERSION,'step':int(step),'shape':list(va[0].shape),'cap_mult':cap,**stats}
                    try:
                        log.parent.mkdir(parents=True,exist_ok=True)
                        with log.open('a') as f: f.write(json.dumps(ev)+'\n')
                    except Exception: pass
                    return (out,*va[1:])
            except Exception as e:
                try:
                    log.parent.mkdir(parents=True,exist_ok=True)
                    with log.open('a') as f: f.write(json.dumps({'utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),'pid':os.getpid(),'version':VERSION,'error':repr(e),'fail_open':True})+'\n')
                except Exception: pass
            return va
        kwargs['model_forward']=guarded
        return orig(*args,**kwargs)
    wrapped.__name__='minimax_h3_denoise_loop_rfvw'
    wrapped.__wrapped__=orig
    return wrapped
