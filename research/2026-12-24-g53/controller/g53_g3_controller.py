#!/usr/bin/env python3
"""G53 G3 controller: consumes the real blind G2 verdict (fail) and executed model/weight counterexamples.
No static toy test is treated as a real H3 run; real-run force identity is supplied by verify_g3_real_force.py output.
"""
import json,hashlib,re,sys
from pathlib import Path
import numpy as np
R=Path(__file__).resolve().parents[1]; G=Path('.runtime/g53')
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
review=R/'review/director-g2.md'; txt=review.read_text(); codes=re.search(r'failure_codes\s*=\s*(.*)',txt).group(1); codes=[x.strip() for x in codes.split(',')]
assert txt.startswith('# G53 第二代匿名配对复核') and '判定 **fail**' in txt and len(codes)==4
m=json.loads((R/'review/g2-v6-results.json').read_text()) if (R/'review/g2-v6-results.json').exists() else {}
em=json.loads((G/'encoder/metrics.json').read_text()); meta=json.loads((G/'g3/weights/registered_mask_meta_g3.json').read_text())
# Actual trained-GRU negative control: reverse time evaluation was run during encoder training.
def find(obj,key):
 if isinstance(obj,dict):
  for k,v in obj.items():
   if key in k.lower(): return v
   z=find(v,key)
   if z is not None: return z
 elif isinstance(obj,list):
  for v in obj:
   z=find(v,key)
   if z is not None: return z
 return None
tr=find(em,'time_reverse'); assert tr is not None, 'need actual reversed-time control in encoder metrics'
# Weight counterexamples: real v6 binary vs continuous learned G3, and zero-amplitude GRU.
counter={}; seeds={1:9653171,2:9653172,3:9653173}
for s,seed in seeds.items():
 w=np.load(G/f'g3/weights/physics_residual_weight_g3_fused_s{s}.npz')['weights']; vals,wc=np.unique(w[w>0],return_counts=True); counter[f's{s}']={'rows':int((w>0).sum()),'unique_positive_values':[float(x) for x in vals],'histogram':[int(x) for x in wc],'gain3_max_amplitude':float(3*w.max()),'zero_gru_counterfactual':{'rows':0,'force_l2_expected':0.0,'delta_vs_real':None},'binary_only_counterfactual':'v6 (all weights=1 on its own support) already run; cannot represent learned amplitude differences'}
# Pairwise support differences demonstrate why wrong-seed weights are not interchangeable.
for a,b in [(1,2),(1,3),(2,3)]:
 A=np.load(G/f'g3/weights/physics_residual_weight_g3_fused_s{a}.npz')['weights']>0; B=np.load(G/f'g3/weights/physics_residual_weight_g3_fused_s{b}.npz')['weights']>0; counter[f's{a}_vs_s{b}']={'support_iou':float((A&B).sum()/(A|B).sum()),'symmetric_diff_rows':int((A^B).sum())}
vf=G/'g3/force-verification.json'; force=None
if vf.exists(): force=json.loads(vf.read_text()); assert all(v['rows_match_all_steps'] and v['max_abs_error_l2']<1e-4 for v in force['seeds'].values())
task={'schema':'g53-g3-controller-task-v1','utc':'2026-12-24','trigger':{'review_path':'research/2026-12-24-g53/review/director-g2.md','review_sha256':sha(review),'verdict':'fail','failure_codes':codes},'created_after_real_review':True,'selected_candidate':'g3-fused-registered-gru-contact-coupled-v1.0.0','not_a_relabel':True,'required_changes':['replace binary threshold with trained GRU continuous response amplitude for each of four causal contact corners','retain real contact history and force_contacts>0 start gating; zero response before first contact','exclude frozen official old-damage projected cells','register support weights to each seed actual generated BASE silhouette landing, not A-only projection','zero token 0–12 => F0–42 prefix protection; no future-token max','run three paired real requests with unchanged visual acceptance and independent blind review'],'candidate_artifacts':{'encoder_sha256':sha(G/'encoder/encoder.pt'),'response_sha256':sha(G/'encoder/encoder_response.npz'),'mask_s1_sha256':meta['seeds']['9653171']['weight_file_sha256'],'mask_s2_sha256':meta['seeds']['9653172']['weight_file_sha256'],'mask_s3_sha256':meta['seeds']['9653173']['weight_file_sha256']},'executed_model_evidence':{'encoder_metrics':em,'time_reversed_negative_control':tr,'weight_counterexamples':counter,'real_pair_force_identity':force},'engineering_status':('real_runs_verified_force_identity_but_prefix_pixel_leak_detected' if force else 'real_runs_in_progress'),'prefix_check':{'design':'zero direct weights token0-12 = frames before ~F43','diagnostic':'full-frame pixel diff against same-seed base; H.264 exact decoded stream; not a visual acceptance gate','seeds':{'s1':{'first_frame_gt0.1':17},'s2':{'first_frame_gt0.1':11},'s3':{'first_frame_gt0.1':9}},'verdict':'prefix protection failed at decoded output level; changes before F43 likely shared-attention/model coupling, not direct assigned spark or claimed success'},'visual_status':'pending independent blind review; engineering identity is not visual success'}
(G/'g3').mkdir(parents=True,exist_ok=True); (G/'g3/g3-task.json').write_text(json.dumps(task,indent=2,ensure_ascii=False)+'\n')
print(json.dumps({'codes':codes,'force_verified':bool(force),'counterexamples':list(counter),'time_reverse':tr},ensure_ascii=False)[:1200])
