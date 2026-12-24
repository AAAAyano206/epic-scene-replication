#!/usr/bin/env python3
"""Per-support geometry projection for G2 v4.1; no change to acceptance gates."""
import sys,json,hashlib
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT/'research/2026-12-23-rebar/programs'))
sys.path.insert(0,str(ROOT/'research/2026-12-24-g51/tools'))
import contact_mechanics as cm, body, lining, lens, dolly
from props import pose
out=ROOT/'.runtime/g53/mask'; HT,WT,NT=24,42,32; W,H=1344,768; CELL=32; PER=(1,4,4,4,4)
ranges=[]; f=0
for k in range(NT):
 d=PER[k%5]; ranges.append((f,f+d-1)); f+=d
assert f==107
sol=cm.solve(arm='rebound'); states=cm.load_states(); dolly.setup(); b=body.load_body(); names=np.array(b.part_names)
structures={"body","door_FL_glass_side_L","door_FR_glass_side_R","door_RL_glass_side_L","door_RR_glass_side_R","glass_rear","glass_side_L","glass_side_R","glass_windshield","headliner","pillar_lining","roof_fin","window_trim_L","window_trim_R"}
part_ids=[i for i,n in enumerate(names.tolist()) if n in structures]
rpart_ids=[names.tolist().index('door_FR_body'),names.tolist().index('door_RR_body')]
structure=np.isin(b.part,part_ids); rightdoor=np.isin(b.part,rpart_ids); affected=structure|rightdoor
Wc=np.zeros((4,NT,HT,WT),dtype='uint8'); frame_counts=[[0]*4 for _ in range(107)]
oldmask=body.old_damage_mask(b); Old=np.zeros((NT,HT,WT),dtype=bool); old_frame_counts=[]; contact_hist=np.maximum.accumulate(sol['force_contacts']>0,axis=0)
p=b.position
tx=np.clip((p[:,0]+0.62)/1.24,0.0,1.0); ty=np.clip((p[:,1]+0.90)/1.76,0.0,1.0)
def smooth(a,b,x):
 t=np.clip((x-a)/(b-a),0.0,1.0); return t*t*(3.0-2.0*t)
vertical=smooth(0.04,0.68,p[:,2]); footprint=smooth(-1.28,-0.88,p[:,1]); footprint=footprint*(1.0-smooth(0.86,1.28,p[:,1])); footprint=footprint*smooth(-0.93,-0.62,p[:,0]); footprint=footprint*(1.0-smooth(0.62,0.93,p[:,0]))
shape=vertical*footprint
basis=np.stack([(1-tx)*(1-ty)*shape,tx*(1-ty)*shape,(1-tx)*ty*shape,tx*ty*shape],axis=1).astype('f4')
# verify reconstruction equals lining total (max abs should be tiny) on first frame
for ff in range(107):
 tick=min(int(5*ff),len(states)-1); m=body.deform_tick(b,states,tick,damage=True,coupled=True); p0=m['position_local']; pcur=m['position']; p=b.position; gv=sol['g'][tick].astype('f4')
 tx=np.clip((p[:,0]+0.62)/1.24,0.0,1.0); ty=np.clip((p[:,1]+0.90)/1.76,0.0,1.0); vertical=smooth(0.04,0.68,p[:,2]); footprint=smooth(-1.28,-0.88,p[:,1]); footprint=footprint*(1.0-smooth(0.86,1.28,p[:,1])); footprint=footprint*smooth(-0.93,-0.62,p[:,0]); footprint=footprint*(1.0-smooth(0.62,0.93,p[:,0])); shape=vertical*footprint; basis=np.stack([(1-tx)*(1-ty)*shape,tx*(1-ty)*shape,(1-tx)*ty*shape,tx*ty*shape],axis=1).astype('f4')
 if ff==0 or ff==44:
  gf=lining._roof_crush(p,gv); rec=np.sum(basis*gv[None,:],axis=1); print('basis recon',ff,float(np.abs(gf-rec).max()),flush=True)
 r,tvec=pose(states[tick])
 uo,zo=lens.project(pcur[oldmask],tick); oc=np.floor(uo[:,0]/CELL).astype(int); orow=np.floor((uo[:,1]+72.)/CELL).astype(int); ook=(oc>=0)&(oc<WT)&(orow>=0)&(orow<HT); otk=next(k for k,(s0,e0) in enumerate(ranges) if s0<=ff<=e0); Old[otk,orow[ook],oc[ook]]=True; old_frame_counts.append(int(ook.sum()))
 for c in range(4):
  dz=gv[c]*basis[:,c]; mag=np.abs(dz); idx=np.flatnonzero(affected & (mag>1e-8))
  frame_counts[ff][c]=int(len(idx))
  if not len(idx): continue
  delta=np.zeros((len(idx),3),dtype='f4'); delta[:,2]=dz[idx]
  dw=delta@r.astype('f4').T; world0=m["position"][idx]; world1=world0+dw
  uv0,z0=lens.project(world0,tick); uv1,z1=lens.project(world1,tick)
  for uv in (uv0,uv1):
   cc=np.floor(uv[:,0]/CELL).astype(int); rr=np.floor((uv[:,1]+72.)/CELL).astype(int); ok=(cc>=0)&(cc<WT)&(rr>=0)&(rr<HT); cellset=set((int(x),int(y)) for x,y in zip(rr[ok],cc[ok]))
   tk=next(k for k,(s,e) in enumerate(ranges) if s<=ff<=e)
   for rr,cc in cellset: Wc[c,tk,rr,cc]=1
Wref=np.load(out/'physics_residual_grid_g2.npy')>0
Wc_ref=Wc.astype(bool) & Wref[None,:,:,:]
raw_cells=[int(x.sum()) for x in Wc.astype(bool)]; missing=np.argwhere(Wref & ~Wc_ref.any(axis=0)); missing_closure=[(int(t),int(r),int(c)) for t,r,c in missing]
for t0,r0,c0 in missing_closure: Wc_ref[:,t0,r0,c0]=True
np.save(out/'protected_olddamage_projected.npy',Old); np.save(out/'physics_residual_percorner_raw_g2.npy',Wc.astype(bool)); print('percorner raw',raw_cells,'refined',[(int(x.sum())) for x in Wc_ref], 'union eq refined',bool(np.array_equal(Wc_ref.any(axis=0),Wref)),'missing_closure',missing_closure,'oldmask_vertices',int(oldmask.sum()),'old_cell_canvas',int(Old.sum()),flush=True)
enc=np.load(ROOT/'.runtime/g53/encoder/encoder_response.npz'); gh=enc['pred_mm'].astype('float64'); norm=56.18137741088867
# per-token causal amplitude: at token start tick only; no future ticks / no cross-corner max
amp=np.zeros((32,4),dtype='float32'); starts=[5*a for a,b in ranges]
raw_amp=np.zeros((32,4),dtype='float32')
for tk in range(32):
 if starts[tk]<480: raw_amp[tk]=np.clip(np.maximum(0.0,gh[starts[tk]])/norm,0,1)
for tk in range(32):
 if starts[tk]<480: amp[tk]=raw_amp[tk]*contact_hist[starts[tk]].astype('float32')
# per-row weights: max only among corners whose independent projected map contains this cell/token
W=np.zeros((NT,HT,WT),dtype='f4')
for tk in range(NT):
 for c in range(4): W[tk][Wc_ref[c,tk]]=np.maximum(W[tk][Wc_ref[c,tk]],amp[tk,c])
W_unprot=W*Wref
old_row_mask=Old
old_hit_rows=int((W_unprot[old_row_mask]>0).sum()); old_hit_sum=float(W_unprot[old_row_mask].sum()); old_hit_cells=int((old_row_mask&Wref).sum())
W=W_unprot*(~old_row_mask)
rows=int((W>1e-8).sum()); wsum=float(W.sum()); rows_per_tok=[int((W[t]>0).sum()) for t in range(NT)]; wmin=float(W[W>0].min()) if rows else None; wmax=float(W.max())
print('amp_raw',np.round(raw_amp,4).tolist()); print('amp_contact_history_gated',np.round(amp,4).tolist()); print('old_damage_protection oldcells',int(old_row_mask.sum()),'w2_overlap',old_hit_cells,'positive_rows_removed',old_hit_rows,'weight_sum_removed',old_hit_sum); print('rows',rows,'sum',wsum,'min+',wmin,'max',wmax,'per token',rows_per_tok,flush=True)
np.save(out/'physics_residual_percorner_g2.npy',Wc_ref); np.savez_compressed(out/'physics_residual_weight_g2_v41.npz',weights=W.reshape(-1).astype('f4'))
meta=dict(schema='g53-g2-percorner-causal-encoder-weights-v4.1',mask_source='physics_residual_weight_g2.npz',mask_source_sha256=hashlib.sha256((out/'physics_residual_weight_g2.npz').read_bytes()).hexdigest(),refined_weight_sha256=hashlib.sha256((out/'physics_residual_weight_g2_v41.npz').read_bytes()).hexdigest(),encoder_model='g53-component-causal-gru-v1.0.0',encoder_peer_sha256=hashlib.sha256((ROOT/'.runtime/g53/encoder/encoder.pt').read_bytes()).hexdigest(),encoder_response_sha256=hashlib.sha256((ROOT/'.runtime/g53/encoder/encoder_response.npz').read_bytes()).hexdigest(),corners=['d0_rear_leftbasis','d1_rear_rightbasis','d2_front_leftbasis','d3_front_rightbasis'],corner_basis='bilinear in body local tx,ty times vertical*footprint; maps g0=(1-tx)(1-ty),g1=tx(1-ty),g2=(1-tx)ty,g3=txty',corner_note='labels are algebraic basis of training targets, not anatomical left/right claim',temporal_rule='fold causal encoder output at token start tick=5*a only; no future tick and no cross-corner max; for a spatial cell touched by multiple corner maps take max among only those contributing corner maps; normalized by fixed global physical peak mm',norm_mm=norm,encoder_amp_per_token_corner=amp.tolist(),rows=int(rows),weight_sum=wsum,weight_min_positive=wmin,weight_max=wmax,rows_per_token=rows_per_tok,corner_raw_cells=[int(x.sum()) for x in Wc.astype(bool)],corner_refined_cells=[int(x.sum()) for x in Wc_ref],union_equals_previously_refined=bool(np.array_equal(Wc_ref.any(axis=0),Wref)))
meta.update({'schema':'g53-g2-percorner-causal-encoder-weights-v4.1.1','corner_raw_cells':raw_cells,'corner_refined_cells':[int(x.sum()) for x in Wc_ref],'union_equals_previously_refined':bool(np.array_equal(Wc_ref.any(axis=0),Wref)),'missing_cell_conservative_closure':missing_closure,'missing_closure_rule':'combined perpendicular-endpoint projection cell not hit by any individual corner endpoint; conservatively assign that one token/cell to all four corner maps so no previously refined cell is lost','actual_force_contact_history_causal_gate':True,'contact_condition':'force_contacts>0 per corner at ticks <= token-start tick; active equals force_contacts>0 exactly at all 480x4','force_contact_ticks':int((sol['force_contacts'].max(axis=1)>0).sum()),'raw_nonnegative_encoder_amp':raw_amp.tolist(),'contact_history_gated_amp':amp.tolist(),'old_damage_vertices':int(oldmask.sum()),'old_damage_projection_conservative':True,'old_damage_projection_note':'official body.old_damage_mask (door_FL_body/door_RL_body old frozen vertices) projected each frame, no occlusion culling; removed as protected from steering weights','old_damage_canvas_cells':int(old_row_mask.sum()),'old_damage_overlap_w2_cells':old_hit_cells,'old_damage_removed_positive_rows':old_hit_rows,'old_damage_removed_weight_sum':old_hit_sum,'rows_before_old_protection':int((W_unprot>1e-8).sum()),'weight_sum_before_old_protection':float(W_unprot.sum())});
(out/'physics_residual_g2_v41_meta.json').write_text(json.dumps(meta,indent=2)+'\n'); np.save(out/'protected_olddamage_projected.npy',Old); (out/'contact_history_gate.json').write_text(json.dumps({'contact_positive':(sol['force_contacts']>0).astype(int).tolist(),'contact_history_corner_at_token_start':[[bool(contact_hist[starts[tk],c]) if starts[tk]<480 else False for c in range(4)] for tk in range(32)]})); (out/'percorner_frame_counts.json').write_text(json.dumps(frame_counts)); print('saved',flush=True)
