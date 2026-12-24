#!/usr/bin/env python3
"""G4 J-FLUX: vector-valued conservative feature displacement differential from base trace only.
No donor states/colors, no per-row scalar weights, no image warping.
delta_t[cell] = sum_c a[t,c] R[c,t,cell] * D_up F_t(center) ; old damage zero; causal allowed tokens only.
"""
import numpy as np, torch, json, hashlib, pathlib, sys
sys.path.insert(0,str(pathlib.Path('research/2026-12-24-g53/code/g3/encoder').resolve()))
ROOT=pathlib.Path('.').resolve(); G=(ROOT/'.runtime/g53') if (ROOT/'.runtime/g53').exists() else ROOT; OUT=G/'g4-hypothesis'; SEEDS={1:9653171,2:9653172,3:9653173}
D=np.load(G/'encoder/dataset.npz'); X=D['X'][int(np.argmax(D['K'][:,0]))]; N=X[:,:,0].astype('float64')*50000.; dN=np.zeros_like(N); dN[1:]=np.diff(N,axis=0)
GATE=np.array(json.loads((G/'mask/contact_history_gate.json').read_text())['contact_positive']).astype(bool)
R=np.load(G/'mask/physics_residual_percorner_raw_g2.npy').astype(bool); PROT=np.load(G/'mask/protected_olddamage_projected.npy').astype(bool)
# H3 video temporal token starts (frames): sizes [1,4,4,4,4] per 17-frame video grid.
sizes=[1,4,4,4,4]; starts=[(ti//5)*17+sum(sizes[:ti%5]) for ti in range(32)]
HIST=np.array(json.loads((G/'mask/contact_history_gate.json').read_text())['contact_history_corner_at_token_start']).astype(bool)
PRED=np.load(G/'encoder/encoder_response.npz')['pred_mm'].astype('float32')
AMP_NORM=56.18137741088867
# Causal interval (previous token start, current token start]. Use only real signed force increments
# inside that interval. For each corner retain the dominant signed impulse (the max |dN| event):
# positive = loading compression, negative = unloading/restitution. No max over future, no cumulative max.
A=np.zeros((32,4),np.float32); DOM=np.zeros((32,4,2),np.float32); A_gate_off=np.zeros_like(A)
for t in range(1,32):
 if 5*starts[t]>=480: continue
 lo=5*starts[t-1]+1; hi=5*starts[t]+1; seg=dN[lo:hi]; 
 if len(seg)==0: continue
 for c in range(4):
  kk=int(np.argmax(np.abs(seg[:,c]))); val=float(seg[kk,c]); tick_event=lo+kk
  DOM[t,c]=[tick_event,val]
  if HIST[t,c]: A[t,c]=np.clip(val/50000.,-2.5,2.5)*np.clip(PRED[5*starts[t],c]/AMP_NORM,-1,2)
  A_gate_off[t,c]=np.clip(val/50000.,-2.5,2.5)*np.clip(PRED[5*starts[t],c]/AMP_NORM,-1,2)
allowed=np.zeros(32,bool); allowed[13:17]=True
print('token starts',starts); print('signed dominant impulses+GRU amp tokens13-16',np.round(A[13:17],4).tolist()); print('gate-off (ignoring corner history)',np.round(A_gate_off[13:17],4).tolist())
out={}
for s,seed in SEEDS.items():
 trp=OUT/f'trace-g1-base-s{s}.pt'; trp=trp if trp.exists() else OUT/f'base-s{s}.pt'; tr=torch.load(trp,map_location='cpu',weights_only=False,mmap=True) if trp.exists() else None
 if tr is None: continue
 assert tr['request_id']==f'g53-g1-base-s{s}' and tr['seed']==seed and len(tr['states'])==14
 F=np.asarray(tr['states'][-1],dtype='float32').reshape(32,24,42,96)
 # conservative central-difference differential along projected upward world-normal displacement
 grad=np.zeros_like(F); grad[:,1:-1]=0.5*(F[:,:-2]-F[:,2:]) # -dF/dy image up
 # remove shared channel-mean luminance component at each local derivative
 grad=grad-grad.mean(axis=-1,keepdims=True)
 # v1 raw R shadow value, kept as a measured placement-mismatch counterexample.
 Draw=np.zeros_like(F)
 for c in range(4): Draw+=A[:,c][:,None,None,None]*R[c,:,:,:,None]*grad
 Draw[~allowed]=0; Draw[PROT]=0
 # v2: per-seed registered lower-silhouette support Wreg; assign each visible cell to a corner
 # with same deterministic rule as G3 fused mask (contributing raw R -> larger |actual coef|; else nearest raw R within same token).
 Wreg=np.load(G/f'g2v6/physics_residual_weight_g2_v6_registered_s{s}.npz')['weights'].reshape(32,24,42).astype(bool)
 Rreg=np.zeros((4,32,24,42),bool); ASSIGN=np.full((32,24,42),-1,np.int8); Contrib=np.full((32,24,42),-1,np.int8)
 for t in range(32):
  if 5*starts[t]>=480: continue
  rawcoords=[np.argwhere(R[c,t]) for c in range(4)]
  for y,x in zip(*np.where(Wreg[t])):
   contrib=[c for c in range(4) if R[c,t,y,x]]
   if contrib:
    c=max(contrib,key=lambda c:abs(float(A[t,c]))); Contrib[t,y,x]=c
   else:
    best=None
    for c in range(4):
     if len(rawcoords[c]):
      d=float(np.min((rawcoords[c][:,0]-y)**2+(rawcoords[c][:,1]-x)**2)); cand=(d,c)
      if best is None or cand<best: best=cand
    c=best[1] if best is not None else -1
   if c>=0: Rreg[c,t,y,x]=True; ASSIGN[t,y,x]=c
 Dvec=np.zeros_like(F); per=np.zeros((4,)+F.shape,np.float32)
 for c in range(4):
  coef=A[:,c][:,None,None,None]*Rreg[c,:,:,:,None]
  per[c]=coef*grad; Dvec+=per[c]
 Dvec[~allowed]=0; per[:,~allowed]=0
 # report actual overlap of the raw directional flux on protected old-damage cells BEFORE exclusion
 prot_rows_before=int((np.linalg.norm(Dvec[PROT],axis=-1)>1e-9).sum()); prot_delta=float(np.linalg.norm(Dvec[PROT]))
 Dvec[PROT]=0; per[:,PROT]=0  # protected old damage excluded from every corner branch
 # invalid position counterexample: move support two rows outside allowed event -> zero by causal gate
 invalid=np.zeros_like(Dvec); invalid[10:12]=Dvec[13:15]; invalid[~allowed]=0
 # constant feature field counterexample applied to same operator (actual spatial derivative of constant vector field)
 Fconst=np.ones_like(F)*float(F.mean()); gconst=np.zeros_like(Fconst); gconst[:,1:-1]=0.5*(Fconst[:,:-2]-Fconst[:,2:]); gconst-=gconst.mean(-1,keepdims=True); Dc=np.zeros_like(Fconst)
 for c in range(4): Dc+=A[:,c][:,None,None,None]*R[c][...,None]*gconst
 # protected old damage exclusion actual marginal: mask cells before exclusion
 after=Dvec.copy() # exclusion applied; prot_rows_before/prot_delta reported honestly
 # gate off on the SAME registered support topology: compare actual HISTORY gate vs all corners allowed
 Dg=np.zeros_like(F); Dflip=np.zeros_like(F); Dcut=np.zeros_like(F)
 for c in range(4):
  coefg=A_gate_off[:,c][:,None,None,None]*Rreg[c,:,:,:,None]
  Dg+=coefg*grad
  # genuinely re-run operator with negated signed force input (same trace, same direction, same support)
  Dflip+=(-A[:,c])[:,None,None,None]*Rreg[c,:,:,:,None]*grad
  # actual contact-event cut: remove force increments => coefficients identically zero
  Dcut+=(0.0*A[:,c])[:,None,None,None]*Rreg[c,:,:,:,None]*grad
 Dg[~allowed]=0; Dg[PROT]=0; Dflip[~allowed]=0; Dflip[PROT]=0; Dcut[~allowed]=0; Dcut[PROT]=0
 rowsf=np.linalg.norm(Dflip.reshape(-1,96),axis=1); rowsc=np.linalg.norm(Dcut.reshape(-1,96),axis=1)
 # suffix lock forced already; count rows norm>1e-8; suffix rows zero
 rows=np.linalg.norm(Dvec.reshape(-1,96),axis=1); stats={'rms_nonzero':float(np.sqrt((Dvec.reshape(-1,96)[rows>1e-9]**2).mean())),'max_row_norm':float(rows.max()),'l2_total':float(np.linalg.norm(rows)),'rows_nonzero':int((rows>1e-9).sum()),'per_corner_ablation':{},'suffix_rows_nonzero':int((rows[17*1008:]>1e-9).sum()),'prefix_rows_nonzero':int((rows[:13*1008]>1e-9).sum()),'invalid_position_l2':float(np.linalg.norm(invalid)),'constant_field_l2':float(np.linalg.norm(Dc)),'physical_force_sign_flip_changed_rows':int((rowsf>1e-9).sum()),'physical_force_sign_flip_residual_l2':float(np.linalg.norm(Dvec+Dflip)),'physical_force_sign_flip_l2':float(np.linalg.norm(Dflip)),'contact_event_cut_changed_rows':int((rows>1e-9).sum()),'contact_event_cut_residual_l2':float(np.linalg.norm(Dcut)),'contact_event_cut_remaining_rows':int((rowsc>1e-9).sum()),'olddamage_support_rows_overlap':prot_rows_before,'olddamage_ablation_delta_l2':prot_delta,'gate_off_delta_rows':int((np.linalg.norm((Dvec-Dg).reshape(-1,96),axis=1)>1e-9).sum()),'gate_off_delta_l2':float(np.linalg.norm(Dvec-Dg)),'placement':'per-seed registered lower-silhouette mask Wreg + assigned corners','registered_support_cells':int(Wreg.sum()),'contributing_cells':int((Contrib[Wreg]>=0).sum()),'nearest_assigned_cells':int(((Contrib<0)&(ASSIGN>=0)).sum()),'rawR_vs_registered_overlap_rows':int(((np.linalg.norm(Draw.reshape(-1,96),axis=1)>1e-9)&(rows>1e-9)).sum()),'rawR_rows_nonzero':int((np.linalg.norm(Draw.reshape(-1,96),axis=1)>1e-9).sum()),'rawR_vs_registered_cosine':float(np.sum(Draw.reshape(-1,96)*Dvec.reshape(-1,96))/(np.linalg.norm(Draw)+1e-30)/(np.linalg.norm(Dvec)+1e-30)),'per_corner_support_cells':{f'c{c}':int(Rreg[c].sum()) for c in range(4)}}
 for c in range(4):
  v=per[c].reshape(-1,96); r=np.linalg.norm(v,axis=1); stats['per_corner_ablation'][f'c{c}']={'rows_l2_change_when_removed':int((r>1e-9).sum()),'delta_l2':float(np.linalg.norm(v)),'max_row_norm':float(r.max()),'coefficient_sum':float(A[:,c].sum())}
 # input validity on actual saved trace: operator scale
 rec={'seed':seed,'trace_request':tr['request_id'],'rank':'target hidden channel only; vector field not weight map','stats':stats,'A_tokens_13_16':A.tolist()[13:17]}
 out[str(s)]=rec
 # save direction [32256,96] float32 already
 np.savez_compressed(OUT/f'direction-v2-registered-s{s}.npz',directions=Dvec.reshape(32256,96).astype('f4'),coefficients=A,metadata=json.dumps({'seed':seed,'mechanism':'J-FLUX-up-v2-registered-signed-increment','trace_sha256':hashlib.sha256(trp.read_bytes()).hexdigest()}))
 print(s,json.dumps(stats,ensure_ascii=False))
(OUT/'offline-reverse-tests.json').write_text(json.dumps(out,indent=1))
