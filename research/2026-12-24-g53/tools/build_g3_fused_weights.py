#!/usr/bin/env python3
"""G53 G3 fused weights: actual-seed visible landing registration × trained causal GRU residual amplitude.
Local-only builder; no inference. The same native forward entry as v6 is hot-loaded with these continuous weights.
"""
from pathlib import Path
import hashlib,json
import numpy as np
ROOT=Path(__file__).resolve().parents[3]; G=ROOT/'.runtime/g53'; OUT=G/'g3/weights'; OUT.mkdir(parents=True,exist_ok=True)
meta41=json.loads((G/'mask/physics_residual_g2_v41_meta.json').read_text())
assert meta41['schema']=='g53-g2-percorner-causal-encoder-weights-v4.1.1'
amp=np.array(meta41['contact_history_gated_amp'],dtype='float32')  # causal: GRU at token start tick; contact history gate
assert amp.shape==(32,4)
R=np.load(G/'mask/physics_residual_percorner_raw_g2.npy').astype(bool) # 4 x 32 x 24 x 42 physics-projected corner maps
prot=np.load(G/'mask/protected_olddamage_projected.npy').astype(bool)
model_sha=hashlib.sha256((G/'encoder/encoder.pt').read_bytes()).hexdigest(); resp_sha=hashlib.sha256((G/'encoder/encoder_response.npz').read_bytes()).hexdigest()
assert model_sha==meta41['encoder_peer_sha256'] and resp_sha==meta41['encoder_response_sha256']
seeds={1:9653171,2:9653172,3:9653173}; outmeta={'schema':'g53-g2-seed-registered-lower-silhouette-v6.0.0','g3_extension':{'schema':'g53-g3-fused-landing-gru-contact-weights-v1.0.0','forward_entry':'pre-forward packed-target input coupling; selected rows retain native update','grn':'g53-component-causal-gru-v1.0.0','grn_model_sha256':model_sha,'grn_response_sha256':resp_sha,'token_start_ticks':list(range(0,160,5)),'contact_history_gate':'actual force_contacts>0 per corner at ticks <= token-start tick (provided contact_history_gated_amp)','temporal_rule':'GRU/contact amplitude at tick=5*a only; no future tick and no max across corners when a cell is covered','registered_mask_method':'per-seed visible lower-outline geometry; same binary registered support for all denoise steps','corner_assignment':'if raw projected corner map covers the registered cell at same token use only contributing corners (take max amplitude among them); otherwise nearest same-token raw corner cell in cell-center Euclidean distance, tie low index','prefix_protection':'token indices 0..12 zero (frames 0..42 protected; F39-42 prefix explicitly zero)','old_injury_protection':'existing conservative projected frozen old door/damage cells excluded; assert zero weight on protected cells','amplitude_source':'contact_history_gated_amp from encoder meta; pred_mm of trained GRU on k=2.6 actual rebound arm','gain_note':'gain fixed 3.0 across all three seeds; continuous amplitude in [0,1], no binary-only fallback'},'seeds':{}}
for s,seed in seeds.items():
 Wreg=np.load(G/f'g2v6/physics_residual_weight_g2_v6_registered_s{s}.npz')['weights'].reshape(32,24,42)
 assert Wreg.shape==(32,24,42) and np.array_equal(Wreg>0,(Wreg>1e-8))
 W=np.zeros((32,24,42),dtype='float32'); rows_detail={}
 for t in range(13,17):
  cells=list(zip(*np.where(Wreg[t]>0)))
  if not cells: continue
  rawcoords=[np.argwhere(R[c,t]) for c in range(4)]
  for y,x in cells:
   contrib=[c for c in range(4) if R[c,t,y,x]]
   if contrib:
    c=max(contrib,key=lambda c:float(amp[t,c])); rule='contributing'
   else:
    best=None
    for c in range(4):
     if len(rawcoords[c]):
      d=float(np.min((rawcoords[c][:,0]-y)**2+(rawcoords[c][:,1]-x)**2)); cand=(d,c)
      if best is None or cand<best: best=cand
    c=best[1]; rule='nearest_same_token'
   val=float(amp[t,c]); W[t,y,x]=val
   rows_detail[f'{t},{y},{x}']={'corner':int(c),'amp':val,'rule':rule}
 W[prot]=0.0; assert W.min()>=0 and W.max()<=1.000001
 f=OUT/f'physics_residual_weight_g3_fused_s{s}.npz'; np.savez_compressed(f,weights=W.reshape(-1).astype('f4'))
 data=f.read_bytes(); sha=hashlib.sha256(data).hexdigest(); nz=(W>1e-8)
 outmeta['seeds'][str(seed)]={'seed':seed,'weight_file_sha256':sha,'rows':int(nz.sum()),'weight_sum':float(W.sum()),'weight_min_positive':float(W[nz].min()) if nz.any() else None,'weight_max':float(W.max()),'rows_per_token':[int(nz[t].sum()) for t in range(32)],'nonzero_token_indices':sorted(set(np.where(nz)[0].tolist())),'old_injury_overlap_cells':int((nz&prot).sum()),'protected_overlap_rows':int((nz&prot).sum()),'corner_usage':{str(c):sum(1 for v in rows_detail.values() if v['corner']==c) for c in range(4)},'nearest_assigned_rows':sum(1 for v in rows_detail.values() if v['rule']=='nearest_same_token'),'continuous_positive_values':int(np.unique(W[nz]).size)}
 print(s,seed,json.dumps(outmeta['seeds'][str(seed)]),flush=True); (OUT/f'row_detail_s{s}.json').write_text(json.dumps(rows_detail,indent=1)+'\n')
meta={'schema':outmeta['schema'],'seeds':outmeta['seeds'],'g3_extension':outmeta['g3_extension']}
(OUT/'registered_mask_meta_g3.json').write_text(json.dumps(meta,indent=2)+'\n'); (OUT/'g3_meta_full.json').write_text(json.dumps(outmeta,indent=2)+'\n')
