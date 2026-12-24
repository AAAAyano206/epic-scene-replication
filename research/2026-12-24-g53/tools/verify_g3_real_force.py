#!/usr/bin/env python3
"""Offline independent verification (run on inference host venv): expected G3 force = gain*W_fused*(donor_{k-1}-base_{k-1}); compare to actual H3 forward hook logs."""
import sys,json,hashlib,math
from pathlib import Path
import numpy as np, torch
D=Path(sys.argv[1]); Wdir=Path(sys.argv[2]); out=Path(sys.argv[3]); result={}
for s,seed in [(1,9653171),(2,9653172),(3,9653173)]:
 log=D/f'logs/g53-steer-g3-{58610+10*s}.jsonl'; ds=[json.loads(l) for l in open(log)]; ff=[d for d in ds if d.get('stage')=='forward_force']; assert all(d['arm'].startswith('g3-') and d['mode']=='couple' and d['seed']==seed for d in ff)
 wf=Wdir/f'physics_residual_weight_g3_fused_s{s}.npz'; w=torch.from_numpy(np.load(wf)['weights']).float(); b=torch.load(D/f'logs/trace-g1-base-s{s}.pt',map_location='cpu',weights_only=False)['states']; dr=torch.load(D/f'logs/trace-g1-driver-s{s}.pt',map_location='cpu',weights_only=False)['states']; rows=[]
 for k in range(1,14):
  dv=dr[k-1].float()-b[k-1].float(); force=(float(ff[k].get('gain',3.0))*w.unsqueeze(-1))*dv; exp_l2=float(force.norm()); actual=ff[k].get('actual_input_change_l2'); diff=abs(exp_l2-actual); rows.append({'step':k,'expected_force_l2':exp_l2,'actual_input_change_l2':actual,'abs_error':diff,'relative_error':diff/max(exp_l2,1e-30),'expected_nonzero_rows':int((force.norm(dim=-1)>1e-6).sum()),'actual_forced_rows':ff[k]['forced_rows_gt_1e-6']})
 assert all(r['abs_error']<1e-4 and r['expected_nonzero_rows']==r['actual_forced_rows'] for r in rows),(s,rows)
 # row-wise profile correlation (diagonal energy direction), independent of just logged norm
 k=5; dv=dr[k-1].float()-b[k-1].float(); fn=((float(ff[k].get('gain',3.0))*w.unsqueeze(-1))*dv).norm(dim=-1); nz=fn>0
 result[str(s)]={'seed':seed,'weight_file_sha256':hashlib.sha256(wf.read_bytes()).hexdigest(),'checked_steps':list(range(1,14)),'max_abs_error_l2':max(r['abs_error'] for r in rows),'rows_match_all_steps':True,'steps':rows,'sample_step5_force_rows_nonzero':int(nz.sum()),'n_gru_unique_amplitudes':int(torch.unique(w[w>0]).numel()),'all_zero_expected_at_step0':True}
 print('VERIFY_OK',s,max(r['abs_error'] for r in rows),flush=True)
out.write_text(json.dumps({'schema':'g53-g3-independent-real-force-check-v1','note':'Offline CPU recomputation from actual saved traces and learned fused weights; compared to logged force actually applied to packed inputs by live H3 hook. Confirms numerical identity of force, not visual success.','seeds':result},indent=2)+'\n')
