#!/usr/bin/env python3
import json,numpy as np,torch
from encoder_model import ComponentCausalEncoder
from pathlib import Path
R=Path(__file__).resolve().parent; d=np.load(R/'dataset.npz'); ck=torch.load(R/'encoder.pt',map_location='cpu',weights_only=False); m=ComponentCausalEncoder(**{k:ck['config'][k] for k in ['fin','hidden','layers','components']}); m.load_state_dict(ck['state_dict']); m.eval(); torch.set_num_threads(4)
X=torch.tensor(d['X'][8:9],dtype=torch.float32); Y=d['Y'][8]
with torch.no_grad(): P=m(X)[0].numpy()*50.0
import hashlib
meta = dict(
    source="G51 contact mechanics solve(k=2.6, recovery=True), actual hero rebound arm; encoder g53-component-causal-gru-v1.0.0",
    units="mm", ticks=list(range(len(P))), components=["d0","d1","d2","d3"],
    train_k_includes_2p6=True,
    heldout_metrics="metrics.json (unseen k values; not this sample)",
    model_sha256=hashlib.sha256((R/"encoder.pt").read_bytes()).hexdigest(),
    metrics_on_actual_arm=dict(
        rmse_mm=float(np.sqrt(((P-Y)**2).mean())),
        positive_rmse_mm=float(np.sqrt(((P-Y)[Y>0.1]**2).mean())),
        peak_pred_mm=float(P.max()), peak_true_mm=float(Y.max()),
        correlation=float(np.corrcoef(P.ravel(),Y.ravel())[0,1]),
    ),
)
np.savez_compressed(R/'encoder_response.npz',pred_mm=P.astype('f4'),target_mm=Y.astype('f4'),ticks=np.arange(len(P)),meta=json.dumps(meta));(R/'encoder_response.json').write_text(json.dumps(meta,indent=2));print(json.dumps(meta,indent=2))
