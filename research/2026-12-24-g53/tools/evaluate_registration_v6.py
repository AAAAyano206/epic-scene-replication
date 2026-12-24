#!/usr/bin/env python3
"""Quantitative landing test: v6 registered masks vs v5 thresholded encoder weights.
Evaluation queries = the analyst-traced lower visible boundary points on actual base-s output.
Training-mask score is an in-sample geometric sanity check; leave-one-keyframe-out (LOO) scores
for interior frames 44/48/51 test interpolation on held-out outlines. Not a reviewer decision.
"""
from pathlib import Path
import importlib.util,json,cv2,numpy as np
ROOT=Path(__file__).resolve().parents[3]; R=ROOT/'research/2026-12-24-g53'; OUT=ROOT/'.runtime/g53/g2v6'
spec=importlib.util.spec_from_file_location('bm',R/'tools/build_registered_mask_v6.py'); bm=importlib.util.module_from_spec(spec); spec.loader.exec_module(bm)
toks=json.loads((OUT.parent/'mask/physics_residual_meta.json').read_text())['tokens']
def tok_at(f):
 if f==95: return 28
 return [x['token'] for x in toks if x['frame_start']<=f<=x['frame_end']][0]
def dist_to_mask(W,t,pts):
 ys,xs=np.where(W[t]>0); rect=np.c_[xs*32,ys*32,xs*32+32,ys*32+32]
 if len(rect)==0:return np.full(len(pts),np.inf)
 dx=np.maximum(0,np.maximum(rect[None,:,0]-pts[:,None,0],pts[:,None,0]-rect[None,:,2])); dy=np.maximum(0,np.maximum(rect[None,:,1]-pts[:,None,1],pts[:,None,1]-rect[None,:,3])); return np.sqrt(dx*dx+dy*dy).min(axis=1)
def score(W,s,f):
 pts=bm.resample(bm.A[s][f]); d=dist_to_mask(W,tok_at(f),pts); return {'n':len(d),'hit_fraction':float((d<=1e-9).mean()),'within16px':float((d<=16).mean()),'within32px':float((d<=32).mean()),'median_px':float(np.median(d)),'mean_px':float(d.mean()),'p90_px':float(np.percentile(d,90))}
w5=np.where(np.load('.runtime/g53/mask/physics_residual_weight_g2_v41.npz')['weights'].reshape(32,24,42)>=.8,np.load('.runtime/g53/mask/physics_residual_weight_g2_v41.npz')['weights'].reshape(32,24,42),0)
res={'schema':'g53-g2-v6-landing-registration-proof-v1','query':'analyst-traced visible lower-boundary points of actual seed base output, raw1344x768; distance in px to union of positive latent cells on same temporal token','seeds':{}}
for s in [1,2,3]:
 W=np.load(OUT/f'physics_residual_weight_g2_v6_registered_s{s}.npz')['weights'].reshape(32,24,42)
 rows={'in_sample':{},'v5_same_frames':{},'leave_one_keyframe_out':{}}
 for f in bm.K:
  rows['in_sample'][str(f)]=score(W,s,f); rows['v5_same_frames'][str(f)]=score(w5,s,f)
 for omit in [44,48,51]:
  Wl,info=bm.build(s,omit=omit); rows['leave_one_keyframe_out'][str(omit)]={'v6_predicted_from_other_frames':score(Wl,s,omit),'v5':score(w5,s,omit),'predicted_rows':info['rows']}
 # color-protection audit on actual frames at key anchors
 protect={}; path=R/'takes'/f'g1-base-s{s}.mp4'; cap=cv2.VideoCapture(str(path)); frames=[]
 while True:
  ok,fr=cap.read()
  if not ok:break
  frames.append(fr)
 for label,M in [('v6',W),('v5',w5)]:
  frac=[]; contaminated=0; total=0
  for f in [40,44,48,51,54]:
   t=tok_at(f); red,white=bm.color_masks(frames[f]); ys,xs=np.where(M[t]>0)
   for y,x in zip(ys,xs):
    rf=float(red[y*32:(y+1)*32,x*32:(x+1)*32].mean()); wf=float(white[y*32:(y+1)*32,x*32:(x+1)*32].mean()); frac.append(max(rf,wf)); contaminated+=int(max(rf,wf)>0.08); total+=1
  protect[label]={'cell_instances':total,'red_or_white_over_8pct_instances':contaminated,'fraction_contaminated':contaminated/total if total else None,'mean_max_red_white_pct':float(np.mean(frac)*100) if frac else None}
 rows['appearance_protection']=protect
 # counterexample: spatially shifted v6 (exclude boundary guard) or temporal shifted; compute hit on all keys
 for sh,dy in [('v6_rows_shifted_up_3',-3),('v6_rows_shifted_down_3',3)]:
  Ws=np.zeros_like(W);
  if dy<0: Ws[:,:24+dy,:]=W[:,-dy:,:]
  else: Ws[:,dy:,:]=W[:,:24-dy,:]
  rows[sh]={'mean_hit_fraction':float(np.mean([score(Ws,s,f)['hit_fraction'] for f in bm.K]))}
 res['seeds'][str(s)]=rows
# aggregate summary
for group in ['in_sample','v5_same_frames']:
 res[group+'_mean']={'v6':{k:float(np.mean([res['seeds'][str(s)][group][str(f)][k] for s in [1,2,3] for f in bm.K])) for k in ['hit_fraction','within16px','median_px','mean_px']},'v5':{k:float(np.mean([res['seeds'][str(s)]['v5_same_frames'][str(f)][k] for s in [1,2,3] for f in bm.K])) for k in ['hit_fraction','within16px','median_px','mean_px']}}
res['loo_mean']={'v6':{k:float(np.mean([res['seeds'][str(s)]['leave_one_keyframe_out'][str(f)]['v6_predicted_from_other_frames'][k] for s in [1,2,3] for f in [44,48,51]])) for k in ['hit_fraction','within16px','within32px','median_px','mean_px']},'v5':{k:float(np.mean([res['seeds'][str(s)]['leave_one_keyframe_out'][str(f)]['v5'][k] for s in [1,2,3] for f in [44,48,51]])) for k in ['hit_fraction','within16px','within32px','median_px','mean_px']}}
(OUT/'landing_evaluation.json').write_text(json.dumps(res,indent=2)); print(json.dumps({'in_sample_mean':res['in_sample_mean'],'loo_mean':res['loo_mean'],'protect':{str(s):res['seeds'][str(s)]['appearance_protection'] for s in [1,2,3]},'shift':{str(s):{k:res['seeds'][str(s)][k] for k in ['v6_rows_shifted_up_3','v6_rows_shifted_down_3']} for s in [1,2,3]}},indent=2))
