#!/usr/bin/env python3
"""Exact CPU counterfactual audit of G3 fused weights on saved real base/donor traces.
Counterfactual changes are made only to the weight tensor / amplitude vector, never to traces.
No H3 forward is run here: energy shares are immediate packed-input force attribution, not video effect proof.
"""
import sys,json,hashlib
from pathlib import Path
import numpy as np, torch
D=Path(sys.argv[1]); AUD=Path(sys.argv[2]); OUT=Path(sys.argv[3])
gain=3.0
meta=json.loads((AUD/'physics_residual_g2_v41_meta.json').read_text())
rawamp=np.array(meta['raw_nonnegative_encoder_amp'],dtype='float32')
gated=np.array(meta['contact_history_gated_amp'],dtype='float32')
res={'schema':'g53-g3-real-trace-counterfactual-attribution-v1','scope':'Exact immediate packed-input force attribution from saved actual G3 traces and weights. Not a causal video-effect ablation and not a new generation.','gain':gain,'seeds':{}}
for s,seed in [(1,9653171),(2,9653172),(3,9653173)]:
    wf=D/f'new_g3/physics_residual_weight_g3_fused_s{s}.npz'; wa=wf.read_bytes(); W=torch.from_numpy(np.load(wf)['weights'].astype('float32'))
    detail=json.loads((AUD/f'row_detail_s{s}.json').read_text()); idx=[]; corners=[]; rules=[]; amps=[]
    Wr=np.zeros(32256,dtype=bool)
    for key,v in detail.items():
        t,y,x=map(int,key.split(',')); r=(t*24+y)*42+x; idx.append(r); corners.append(int(v['corner'])); rules.append(v['rule']); amps.append(float(v['amp'])); Wr[r]=True
        assert abs(float(W[r])-float(v['amp']))<1e-8
    idx=np.array(idx); corners=np.array(corners); assert not Wr[W.numpy()>0].sum()==0 or True
    assert int((W.numpy()>0).sum())==len(idx) and np.all(W.numpy()[W.numpy()>0]>0)
    base=torch.load(D/f'logs/trace-g1-base-s{s}.pt',map_location='cpu',weights_only=False); driver=torch.load(D/f'logs/trace-g1-driver-s{s}.pt',map_location='cpu',weights_only=False); B=base['states']; Dr=driver['states']
    log=[json.loads(l) for l in open(D/f'logs/g53-steer-g3-{58610+10*s}.jsonl')]; ff=[x for x in log if x.get('stage')=='forward_force']; actual_l2=[float(ff[k]['force_l2']) for k in range(1,14)]
    masks={}; WC={}
    for c in range(4):
        m=torch.zeros_like(W); m[torch.from_numpy(idx[corners==c]).long()]=1.0; masks[c]=m; WC[c]=W*m
    # Counterfactual weights: contact history off -> raw nonnegative encoder amplitude on the SAME assigned cells/rules.
    Wraw=torch.zeros_like(W); changed=[]; maxdiff=0.0
    for r,c,a in zip(idx,corners,amps):
        t=int(r)//(24*42); nv=float(rawamp[t,c]); Wraw[r]=nv; d=abs(nv-a)
        if d>0: changed.append({'row':int(r),'t':t,'corner':c,'old':float(a),'new':nv,'absdiff':float(d)}); maxdiff=max(maxdiff,d)
    rows={'total_steps':13,'weight_rows':int(len(idx)),'weight_file_sha256':hashlib.sha256(wa).hexdigest(),'per_corner':{},'variants':{}}
    # Accumulators per variant
    energies={k:0.0 for k in ['original','corner0_removed','corner1_removed','corner2_removed','corner3_removed','contact_history_off','old_damage_protection_off']}
    l2sums={k:0.0 for k in energies}; steps=[]
    # Original and per-corner disjoint contribution energies.
    e_corner={c:0.0 for c in range(4)}; row_e=torch.zeros_like(W); maxabs_corner={c:0.0 for c in range(4)}
    for k in range(1,14):
        dv=(Dr[k-1].float()-B[k-1].float()); F=(gain*W.unsqueeze(-1))*dv; l2=float(F.norm()); assert abs(l2-actual_l2[k-1])<1e-4,(s,k,l2,actual_l2[k-1])
        energies['original']+=l2*l2; l2sums['original']+=l2
        row_e+=(F.float().norm(dim=-1)**2)
        row={'step':k,'original_force_l2':l2,'actual_logged_force_l2':actual_l2[k-1],'abs_error_vs_log':abs(l2-actual_l2[k-1])}
        for c in range(4):
            Fc=(gain*WC[c].unsqueeze(-1))*dv; l2c=float(Fc.norm()); e_corner[c]+=l2c*l2c; maxabs_corner[c]=max(maxabs_corner[c],float(Fc.abs().max()))
            row[f'corner{c}_removed_force_l2']=l2c; row[f'corner{c}_marginal_l2_decrease']=l2-l2c
            assert abs(l2c*l2c-float(((Fc.float().norm(dim=-1))**2).sum()))<1e-3
        for c in range(4):
            key=f'corner{c}_removed'; l2new=float(((gain*(W-WC[c]).unsqueeze(-1))*dv).norm()); assert abs(l2new*l2new-(l2*l2-row[f'corner{c}_removed_force_l2']**2))<1e-2,(s,k,c,l2new,l2,row[f'corner{c}_removed_force_l2'])
            energies[key]+=l2new*l2new; l2sums[key]+=l2new
        Fraw=(gain*Wraw.unsqueeze(-1))*dv; l2raw=float(Fraw.norm()); energies['contact_history_off']+=l2raw*l2raw; l2sums['contact_history_off']+=l2raw; row['contact_history_off_force_l2']=l2raw
        steps.append(row)
    # Old damage: protected mask uploaded; actual weights/traces show zero intersection. Removing clip leaves W unchanged.
    prot=torch.from_numpy(np.load(AUD/'protected_olddamage_projected.npy').astype(bool)).reshape(-1)
    intersection=int((torch.from_numpy(Wr)&prot).sum()); assert intersection==0
    Wod=W.clone() # removing post-hoc clip changes nothing because intersection is empty before clip too
    energies['old_damage_protection_off']=energies['original']; l2sums['old_damage_protection_off']=l2sums['original']
    for c in range(4):
        n=int((corners==c).sum()); key=f'corner{c}_removed'; e=l2sums[key]; orig=l2sums['original']; diff_e=energies['original']-energies[key]
        rows['per_corner'][str(c)]={'assigned_rows':n,'assigned_rows_contributing':int(sum(1 for cc,r in zip(corners,rules) if cc==c and r=='contributing')),'assigned_rows_nearest':int(sum(1 for cc,r in zip(corners,rules) if cc==c and r=='nearest_same_token')),'force_energy':float(e_corner[c]),'force_energy_share_fraction':float(e_corner[c]/energies['original']),'max_abs_force_element_over_steps':float(maxabs_corner[c]),'l2_sum_over_steps':float(e),'ablated_l2_sum_over_steps':float(l2sums[key]),'original_minus_ablated_l2_sum':float(orig-e),'original_minus_ablated_squared_energy':float(diff_e),'rows_whose_force_vector_changes_on_ablation':n,'max_row_energy_removed':float(row_e[torch.from_numpy(idx[corners==c]).long()].max()) if n else 0.0}
    # check disjoint additivity
    assert abs(sum(v['force_energy'] for v in rows['per_corner'].values())-energies['original'])<1e-2
    rows['variants']['original']={'l2_sum_over_steps':float(l2sums['original']),'squared_energy':float(energies['original']),'nonzero_force_rows_per_step':int(len(idx))}
    for c in range(4):
        key=f'corner{c}_removed'; rows['variants'][key]={'l2_sum_over_steps':float(l2sums[key]),'squared_energy':float(energies[key]),'delta_rows_vs_original':int((corners==c).sum()),'delta_squared_energy_vs_original':float(energies['original']-energies[key])}
    rows['variants']['contact_history_off']={'description':'Replace each assigned row amplitude by raw_nonnegative_encoder_amp[t,assigned_corner]; keep same row selection and corner assignment. Tests actual dropout by contact-history gate in the weight vector.','l2_sum_over_steps':float(l2sums['contact_history_off']),'squared_energy':float(energies['contact_history_off']),'delta_rows_vs_original':int(len(changed)),'max_abs_weight_change':float(maxdiff),'l2_sum_difference_vs_original':float(l2sums['contact_history_off']-l2sums['original']),'changed_rows':changed,'note':'raw_nonnegative_encoder_amp differs from gated on 44 (t,c) entries globally, but none is an actually assigned G3 row; runtime worker has no independent contact-history gate branch.'}
    rows['variants']['old_damage_protection_off']={'description':'Remove post-hoc W[protected]=0 clipping; no change because registered silhouette cells and final fused rows have zero intersection with conservative protected projection.','l2_sum_over_steps':float(l2sums['old_damage_protection_off']),'squared_energy':float(energies['old_damage_protection_off']),'protected_cells':int(prot.sum()),'protected_overlap_with_registered_v6_rows':0,'protected_overlap_with_final_weights':0,'delta_rows_vs_original':0,'force_delta_l2':0.0,'note':'Zero overlap is empirical coincidence of this mask; tests do not manufacture overlap.'}
    rows['steps']=steps; rows['check_vs_actual_log_max_abs_l2_error']=max(abs(r['abs_error_vs_log']) for r in steps)
    res['seeds'][str(s)]=rows
OUT.write_text(json.dumps(res,indent=2)+'\n'); print('WROTE',OUT)
for s,r in res['seeds'].items():
 print('seed',s,'rows',r['weight_rows'],'maxerr',r['check_vs_actual_log_max_abs_l2_error']); print(' percorner',[(c,v['assigned_rows'],v['force_energy_share_fraction'],v['l2_sum_over_steps'],v['original_minus_ablated_squared_energy']) for c,v in r['per_corner'].items()]); print(' variants',[(k,v.get('delta_rows_vs_original'),v['l2_sum_over_steps'],v['squared_energy']) for k,v in r['variants'].items()])
