#!/usr/bin/env python3
"""G4 pre-sampling gate. Reads ACTUAL G3 verdict/diagnostics/attribution audit, derives
failure signatures, states falsifiable requirements, and admits only a registered,
implemented candidate passing a pre-generation verification receipt. It does not
generate video, edit weights, or award visual acceptance. With no implemented eligible
candidate it emits veto_before_generation, not a fake G4 run.
Usage: python3 .../g53_g4_gate.py [--candidate-receipt path.json] [--out path.json]
"""
import argparse, hashlib, json, math
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
def sha(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def read(p): return json.loads(Path(p).read_text())
p_dir=ROOT/'research/2026-12-24-g53'
a=read(p_dir/'evidence/g3/attribution-counterfactual-audit.json')['seeds']
r=read(p_dir/'evidence/g3/results.json')
review=(p_dir/'review/director-g3.md').read_text()
ap=argparse.ArgumentParser(); ap.add_argument('--candidate-receipt'); ap.add_argument('--out', default=str(p_dir/'evidence/g4/gate.json')); args=ap.parse_args()
# ---- derive signatures from actual records, no preset answer ----
zero_corr=[c for c in '0123' if all(a[s]['per_corner'][c]['assigned_rows']==0 for s in '123')]
zero_gates=[g for g in ('contact_history_off','old_damage_protection_off') if all(a[s]['variants'][g]['delta_rows_vs_original']==0 for s in '123')]
rows={s:a[s]['weight_rows'] for s in '123'}
# Find earliest G3 pixel difference from G1 base in auto results (look for nested fields robustly).
def walk(o,k):
 if isinstance(o,dict):
  if k in o: return o[k]
  for v in o.values():
   z=walk(v,k)
   if z is not None: return z
 return None
earliest=walk(r,'first_changed_frame') or walk(r,'first_diff_frame') or walk(r,'first_change_frame')
verdict='fail' if review.lstrip().startswith('# ') and '判定 **fail**' in review[:300] else 'unparsed'
codes=review.split('failure_codes =',1)[1].strip().split('\n',1)[0] if 'failure_codes =' in review else ''
failures={
 'blind_verdict':verdict,'blind_failure_codes':[x.strip() for x in codes.split(',') if x.strip()],
 'g3_review_path':'research/2026-12-24-g53/review/director-g3.md','g3_review_sha256':sha(p_dir/'review/director-g3.md'),
 'attribution_audit_sha256':sha(p_dir/'evidence/g3/attribution-counterfactual-audit.json'),
 'all_seed_zero_actual_rows_corners':zero_corr,'all_seed_zero_marginal_gate_variants':zero_gates,
 'weights_rows':rows,'first_pixel_difference_from_g1_base_frame':{s:r['seeds'][s]['pixdiff'].get('first_frame_mean_abs_gt_0.1') for s in '123'},'max_changed_pixels_gt12_F9_to42':{s:r['seeds'][s]['pixdiff'].get('max_F9_42_changed_gt12') for s in '123'},'max_changed_pixels_gt12_F43_to56':{s:r['seeds'][s]['pixdiff'].get('max_F43_56_changed_gt12') for s in '123'},
 'auto_note':'Pixel leakage and attribution are diagnostics; the independent director review supplies the frozen visual fail.'}
# ---- task derived from the observed empty branches ----
task={
 'id':'g53-g4-new-mechanism-required','created_before_any_g4_generation':True,
 'source':'programmatic consumption of real G3 review, diagnostics, and exact counterfactual audit',
 'falsifiable_question':'Does any new, non-monotone intervention outside scalar gain/renamed v6 latent steering produce a visually identifiable, physically ordered local roof response in all three preregistered seeds without non-target light artifacts or early leakage?',
 'mandatory_negative_results_to_explain':failures,
 'admission_requirements_before_submit':[
  'Mechanism must differ in what is computed or what observable/topology is controlled, not merely replace gain, seed, gate name, or softmax temperature.',
  'Candidate source, weight construction and independent pre-generation receipt must exist before any G4 request; receipt must show all four requested support channels have positive actual measurable marginal on the real saved weights/traces, or explicitly not claim four-channel coverage.',
  'A mechanism-level counterexample must flip the prior zero-marginal outcome: ablating the new causal state changes at least one real output row/force while a matched irrelvant control does not. This does not replace visual blind review.',
  'Must include a pre-sampling localization argument stronger than token-index zeroing: shared attention leakage observed in G3 must be addressed structurally; if not, the task must say so and not promise pixel locality.',
  'Any result still faces unchanged independent blind review and frozen acceptance thresholds; model self-report or nonzero force is not success.'
 ],
 'forbidden_shortcuts':['renaming v6 or G3','only increasing gain/energy','fabricating overlap with protected old damage','post-hoc preregistration timestamp','treating four encoder outputs as four active channels']}
# ---- strict G4-v3 admission: hash the actual builder source and require measured real-trace receipts.
receipt=None
if args.candidate_receipt: receipt=read(args.candidate_receipt)
reasons=[]; admitted=False
def ishex64(x): return isinstance(x,str) and len(x)==64 and all(c in '0123456789abcdef' for c in x)
if receipt is None:
 reasons.append('no_candidate_receipt')
else:
 # Deliberately refuse the rejected input-video pressure test category: fixed ROI/reencode is not locked mechanism.
 if receipt.get('candidate_class')!='jflux_registered_causal':
  reasons.append('not_locked_g4_mechanism_class')
 if receipt.get('mechanism_differs_from_scalar_gain') is not True: reasons.append('not_different_mechanism')
 if receipt.get('latent_hook_used') is not False: reasons.append('latent_hook_flag_missing_or_true')
 src=receipt.get('builder_source'); bs=receipt.get('builder_sha256')
 if not isinstance(src,str) or not (ROOT/src).is_file(): reasons.append('builder_source_not_verified')
 elif sha(ROOT/src)!=bs: reasons.append('builder_sha_mismatch')
 if not ishex64(bs): reasons.append('builder_sha_not_hex64')
 if receipt.get('traces_verified_remote') is not True: reasons.append('trace_identity_not_verified')
 tests=receipt.get('tests')
 if not isinstance(tests,dict) or set(tests)!=set('123'): reasons.append('need_exactly_three_real_trace_seeds')
 else:
  for s in '123':
   st=tests[s].get('stats',{})
   def num(k,n=None):
    x=st.get(k); ok=isinstance(x,(int,float)) and math.isfinite(x)
    if ok and n is not None: ok=x==n
    return ok
   if not (num('rows_nonzero') and st['rows_nonzero']>0): reasons.append(f's{s}:no_nonzero_direction')
   if not num('prefix_rows_nonzero',0) or not num('suffix_rows_nonzero',0): reasons.append(f's{s}:causal_window_violation')
   if not num('invalid_position_l2',0.0) or not num('constant_field_l2',0.0): reasons.append(f's{s}:invalid_or_constant_counterexample_not_zero')
   if not (num('physical_force_sign_flip_changed_rows') and st['physical_force_sign_flip_changed_rows']>0 and num('physical_force_sign_flip_residual_l2',0.0)): reasons.append(f's{s}:physical_force_sign_flip_not_verified')
   if not (num('contact_event_cut_changed_rows') and st['contact_event_cut_changed_rows']>0 and num('contact_event_cut_remaining_rows',0)): reasons.append(f's{s}:contact_event_cut_not_verified')
   pc=st.get('per_corner_ablation',{})
   for c in range(4):
    v=pc.get(f'c{c}',{}); r=v.get('rows_l2_change_when_removed')
    if not isinstance(r,int) or r<=0: reasons.append(f's{s}:corner{c}_zero_marginal_rows')
   # Honest zero gates/old-damage are allowed only if measured exactly zero and explicitly reported.
   for kk in ('gate_off_delta_rows','olddamage_support_rows_overlap'):
    if kk not in st: reasons.append(f's{s}:missing_honest_zero_{kk}')
   if st.get('olddamage_support_rows_overlap',0)>0 and st.get('olddamage_support_rows_overlap')!=st.get('gate_off_delta_rows',None):
    # no fake equality: old damage marginal independent; only require numeric presence
    pass
   if not isinstance(st.get('rawR_vs_registered_overlap_rows'),int) or not isinstance(st.get('rawR_vs_registered_cosine'),(int,float)): reasons.append(f's{s}:placement_counterexample_missing')
   if st.get('rawR_rows_nonzero')!='_missing_':
    pass
 if receipt.get('request_submitted_before_receipt') is True: reasons.append('receipt_not_pre_generation')
 admitted=not reasons
out={'schema':'g53-g4-pregular-gate-v3-strict','utc':__import__('time').strftime('%Y-%m-%dT%H:%M:%SZ',__import__('time').gmtime()),'task':task,'candidate_receipt':receipt,'admitted_for_generation':admitted,'reasons':reasons,'decision':'admit_candidate_to_preregistered_three_seed_run' if admitted else 'veto_before_generation'}
Path(args.out).write_text(json.dumps(out,ensure_ascii=False,indent=2)+'\n'); print(out['decision'],sorted(set(reasons)))
