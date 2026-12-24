#!/usr/bin/env python3
"""Audit left-door old injury in actual G51 support-scene local coordinates, all 480 ticks.

Corrected path: body.deform_tick(..., coupled=True) -> G51 rebound wrapper
(structure + roof g / right-door + residual) -> surface.Support.resolve(...).
Earlier draft accidentally used coupled=False and omitted Support.resolve; that is not
the delivered support path and is retained only as a labeled discrepancy comparison.
"""
import sys,json,hashlib,time
from pathlib import Path
import numpy as np
ROOT=Path(__file__).resolve().parents[3]; G51=Path(__file__).resolve().parents[1]; PROGRAMS=ROOT/'research/2026-12-23-rebar/programs'
sys.path[:0]=[str(PROGRAMS),str(Path(__file__).resolve().parent)]
import contact_mechanics as cm, body, lining, props
from surface import Support
s=cm.load_states(); door=np.array(s['door'],dtype='f8'); b=body.load_body(); mask=body.old_damage_mask(b); names=b.part_names
sol=cm.solve(arm='rebound')
orig_deform=body.deform_tick
structure_names={'body','door_FL_glass_side_L','door_FR_glass_side_R','door_RL_glass_side_L','door_RR_glass_side_R','glass_rear','glass_side_L','glass_side_R','glass_windshield','headliner','pillar_lining','roof_fin','window_trim_L','window_trim_R'}
structure=np.isin(b.part,[i for i,n in enumerate(names) if n in structure_names]); rightdoor=np.isin(b.part,[names.index('door_FR_body'),names.index('door_RR_body')])
def deform_g51(bb,st,tick,*,damage=True,coupled=True):
    m=orig_deform(bb,st,tick,damage=damage,coupled=coupled)
    if not damage:return m
    D=np.maximum(np.array((st[tick].d0,st[tick].d1,st[tick].d2,st[tick].d3),dtype='f4'),0.); gvec=sol['g'][tick]; p0=bb.position
    gfield=lining._roof_crush(p0,gvec.astype('f4')).astype('f4') if gvec.max()>0 else np.zeros(len(p0),'f4'); df=lining._roof_crush(p0,D).astype('f4')
    m['position_local'][structure,2]+=gfield[structure]; m['position_local'][rightdoor,2]+=(-df[rightdoor]+gfield[rightdoor]); return m
# Expanded coupled-left influence zone (not identical to the frozen old_damage mask).
shared={'body','interior','handle_FL','handle_RL','card_FL','card_RL','door_FL_body','door_RL_body','mirror_L','belt_FL','belt_RL','door_FL_glass_side_L','door_RL_glass_side_L','window_trim_L','glass_side_L','pillar_lining','belts_headrests','repeater_L'}
zone=np.isin(b.part,[i for i,n in enumerate(names) if n in shared])&(b.position[:,0]<-.37)
t_free=int(np.flatnonzero(door==door[-1])[0]); changes=[int(i) for i in np.flatnonzero(np.diff(door)!=0)+1]
sup=Support(b); rows=[]; hashes_old=set(); hashes_zone=set(); ref_old=None; ref_zone=None; max_after_old=0.;max_after_zone=0.;n_after=0
uncmp={}
for t in range(480):
    m=deform_g51(b,s,t,damage=True,coupled=True); r,xyz=props.pose(s[t]); sup.resolve(m,r,xyz,t); loc=m['position_local']; lo=loc[mask].astype('f4'); lz=loc[zone].astype('f4')
    if t>=t_free:
        if ref_old is None: ref_old=lo.copy(); ref_zone=lz.copy()
        max_after_old=max(max_after_old,float(np.abs(lo.astype('f8')-ref_old.astype('f8')).max())); max_after_zone=max(max_after_zone,float(np.abs(lz.astype('f8')-ref_zone.astype('f8')).max())); hashes_old.add(hashlib.sha256(lo.tobytes()).hexdigest()); hashes_zone.add(hashlib.sha256(lz.tobytes()).hexdigest()); n_after+=1
    if t in (0,20,40,60,61,63,65,66,67,68,100,120,160,180,210,240,300,479):
        rows.append({'tick':t,'frame':t/5,'door_driver_m':float(door[t]),'old_mask_vertices':int(mask.sum()),'expanded_coupled_zone_vertices':int(zone.sum()),'old_mask_local_sha256':hashlib.sha256(lo.tobytes()).hexdigest(),'expanded_zone_local_sha256':hashlib.sha256(lz.tobytes()).hexdigest(),'support_audit_last':sup.audit[-1]})
        wrong=orig_deform(b,s,t,damage=True,coupled=False)['position_local']; actual_before=deform_g51(b,s,t,damage=True,coupled=True)['position_local']; d=np.abs(wrong.astype('f8')-actual_before.astype('f8'))[mask]; uncmp[str(t)]={'old_mask_max_abs_delta_coupled_vs_wrong_uncoupled_m':float(d.max()),'old_mask_mean_abs_delta_m':float(d.mean()),'old_mask_vertices_differing_gt_0_1um':int((d>1e-7).sum())}
# per-part change after freeze in expanded zone
parts_after={}
for pidx,pname in enumerate(names):
    sel=zone&(b.part==pidx)
    if sel.sum()==0: continue
    # recompute only two snapshots to bound post-freeze local movement
    vals=[]
    for t in [t_free,210,479]:
        mm=deform_g51(b,s,t,damage=True,coupled=True); rr,xx=props.pose(s[t]);
        # Support.resolve state depends prior ticks; only report raw wrapper+final resolved geometry for 479 already recorded; skip per-part resolve here if not main mask
        vals.append(mm['position_local'][sel].astype('f8').copy())
    diff=max(float(np.abs(vals[1]-vals[0]).max()),float(np.abs(vals[2]-vals[0]).max()))
    if diff>0: parts_after[pname]={'vertices_in_zone':int(sel.sum()),'max_abs_local_change_after_freeze_m':diff}
out={'schema':'g51-old-injury-audit/2-actual-coupled-path','generated_utc':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),
 'purpose':'Actual support-scene old left-door local-coordinate audit, separated from generated-film visibility and new right-door roof-rail load',
 'actual_path':'body.deform_tick(coupled=True) -> G51 rebound wrapper (structure roof g + rightdoor residual/g) -> surface.Support.resolve(m,r,xyz,t); all 480 ticks in order',
 'correction_disclosure':{'earlier_audit':'v1 in this repo used _deform_local(...,False) directly and skipped G51 wrapper and Support.resolve; it was not the delivered support path','what_changed':'now uses coupled=True and the actual wrapper+Support.resolve; expanded coupled zone and per-part post-freeze changes are reported alongside the frozen old_damage mask','observed_discrepancy_not_silently_hidden':uncmp},
 'mesh_vertices':len(b.position),'old_mask_vertices':int(mask.sum()),'old_mask_parts':{'door_FL_body':int(((b.part==names.index('door_FL_body'))&mask).sum()),'door_RL_body':int(((b.part==names.index('door_RL_body'))&mask).sum())},'expanded_coupled_zone_vertices':int(zone.sum()),
 'door_driver':{'final_m':float(door[-1]),'change_ticks':changes,'frozen_from_tick':t_free,'constant_after':bool(np.all(door[t_free:]==door[t_free]))},
 'post_resolve_old_mask_after_freeze':{'ticks_checked':n_after,'max_abs_delta_m':max_after_old,'unique_local_geometry_hashes':len(hashes_old)},
 'post_resolve_expanded_coupled_zone_after_freeze':{'ticks_checked':n_after,'max_abs_delta_m':max_after_zone,'unique_local_geometry_hashes':len(hashes_zone),'note':'Expanded zone includes newly roof-rail-loaded structure/trim and other coupled parts; changes here are not automatically old-injury creep. Old frozen set is body.old_damage_mask and is asserted fixed by Support.resolve per tick.'},
 'parts_in_expanded_zone_with_post_freeze_raw_local_change_not_old_mask':parts_after,
 'support_runtime_asserts_default_audit_entries':len(sup.audit),'sampled_ticks':rows,
 'left_injury_world_visibility':'NOT a generated-film pass claim. Main-view old dent may be covered by vault during crush and not re-recognized after roll; coordinator blind G1 review returned unknown for all six. This audit establishes only what the support geometry does in local coordinates.'}
(G51/'evidence/g1/old-injury-audit.json').write_text(json.dumps(out,indent=2,ensure_ascii=False)+'\n'); print(json.dumps({k:v for k,v in out.items() if k not in ('sampled_ticks','parts_in_expanded_zone_with_post_freeze_raw_local_change_not_old_mask')},ensure_ascii=False,indent=2)); print('PARTS_CHANGED',parts_after)
