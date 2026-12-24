#!/usr/bin/env python3
"""G53 feedback controller: measured failure -> task -> candidate -> checks -> allow/reject.

This is a deterministic *decision* controller, not a claim that an LLM evolved the
candidate inside a loop.  Candidate code and preregistrations carry their own
timestamps.  The controller only decides what may run next from observations and
the coordinator's independent blind verdict, checks the candidate against old and
new counterexamples, and refuses degenerate trials.  A later invocation on the
real G2 outputs decides whether the trial is retained; static tests alone never
set `accepted=true`.
"""
from __future__ import annotations
import argparse, datetime, hashlib, json, os, subprocess, sys
from pathlib import Path

SCHEMA = 'g53-research-controller-v1'


def now():
    return datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds')


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for block in iter(lambda: f.read(1 << 20), b''):
            h.update(block)
    return h.hexdigest()


def derive_codes(measurement):
    """Engineering diagnostics, deliberately separate from frozen visual gates."""
    codes = []
    pairs = measurement.get('pairs', [])
    if not pairs:
        raise ValueError('no measured pairs')
    if any(p.get('identical_frames') != 96 and p['blocks']['F0_24']['changed_frames'] > 0 for p in pairs):
        codes.append('PREFIX_F0_24_SPILL')
    if any(p['blocks']['F25_38_prefix']['changed_frames'] > 0 for p in pairs):
        codes.append('PREFIX_F25_38_SPILL')
    if any(p['blocks']['F39_56_early']['changed_frames'] > 0 for p in pairs):
        codes.append('EVENT_EFFECT_PRESENT')
    # F57–95 is still inside the preregistered selected token window 12–28.
    # A change there is expected, not evidence of post-event leakage; no claim
    # about after-window persistence is made from a 96-frame observation.
    if any(p['blocks']['F57_95_late']['changed_frames'] > 0 for p in pairs):
        codes.append('SELECTED_LATE_WINDOW_EFFECT_PRESENT')
    return codes


CANDIDATES = {
    'g1-v2.1.0-apply': {
        'created_before_g1_measurement': True,
        'family': 'per-step latent overwrite on unconditioned selected rows',
        'addresses': [], 'known_risks': ['PREFIX_F0_24_SPILL', 'PREFIX_F25_38_SPILL'],
        'trial_ready': False, 'why_not': 'historical baseline; measured spill/persistence disqualifies locality claim'},
    'g2-v4.1.1-percorner-coupled': {
        'created_before_g1_blind': True, 'proposal_provenance': 'pre-G1-blind draft in prereg-g2.md (17:07 CST) then revised at 17:10–17:21 CST before any G1 blind verdict file existed',
        'family': 'pre-forward force on packed target rows + native selected update + complement lock; per-corner causal mask; contact history gate; frozen old-damage exclusion',
        'addresses': ['PREFIX_F0_24_SPILL', 'PREFIX_F25_38_SPILL', 'EARLY_CONTACT_FALSE_POSITIVE', 'OLD_DAMAGE_EDIT'],
        'does_not_by_itself_address': ['NO_IDENTIFIABLE_VISUAL_EFFECT'],
        'implementation_sha256': None, 'toy_evidence': None, 'trial_ready': False},
    'g2-v5.0.0-core-coupled': {
        'created_after_g1_blind': True, 'proposal_provenance': 'revision after reading .runtime/g53/director-g1.md (sha256 fae40038…): G1 failed visible localization and showed high amplitude on broad low-response support; v5 keeps only causal encoder weights >=0.8 and tests whether a smaller, stronger roof-support core gives a visible response. This is an honest trial, not a guaranteed fix.',
        'family': 'v4.1.1 coupled native update + hard high-response core (threshold 0.8, 84 of 386 positive rows) + gain 2.5; identical full complement lock and frozen old-damage exclusion',
        'addresses': ['PREFIX_F0_24_SPILL', 'PREFIX_F25_38_SPILL', 'NON_TARGET_UNDERBODY_LIGHT_EDIT (targeted, unproven)', 'NO_LOCALIZED_RESPONSE_VISIBLE (trial hypothesis only)'],
        'does_not_by_itself_address': ['CONTACT_REGISTRATION_UNPROVEN: registration still uses A-projected geometry, not a verified per-frame pose of the generated video', 'OLD_DAMAGE_UNOBSERVABLE: camera occlusion remains'],
        'implementation_sha256': '12496f65f527324eb11e270d0b2f15a8b072a5fcbc275334befd016adac2237b',
        'trial_ready': True, 'zero_valid_rows_policy': 'runtime raises if effective rows==0'},
}


def plan(args):
    m = json.loads(Path(args.measurement).read_text())
    v = json.loads(Path(args.review).read_text())
    codes = derive_codes(m)
    verdict = v.get('verdict'); blind_codes = v.get('failure_codes', [])
    failure_codes = [c for c in codes if c.startswith('PREFIX_')]
    out = {'schema': SCHEMA, 'stage': 'plan-after-g1', 'utc': now(), 'inputs': {
        'measurement_sha256': sha(args.measurement), 'review_sha256': sha(args.review),
        'review_source': v.get('source'), 'review_verbatim_in_private': v.get('verbatim_file')},
        'measured_codes': codes, 'measured_failure_codes': failure_codes, 'blind_verdict': verdict, 'blind_failure_codes': blind_codes,
        'observations': [{'id': p['id'], 'first_changed_frame': p['first_changed_frame'],
                          'identical_frames': p['identical_frames'], 'blocks': p['blocks']} for p in m['pairs']],
        'notes': ['Pixel diagnostics locate change; they are not the official pass/fail gate.',
                  'Blind verdict is the coordinator decision transcribed with source hash; no simulated reviewer.']}
    task = {'schema': SCHEMA, 'stage': 'g2-task', 'utc': now(), 'from_round': 'g1',
            'frozen_visual_gates_unchanged': True,
            'failure_codes_for_algorithm_work': sorted(set(failure_codes + blind_codes)),
            'required_changes': [], 'forbidden': [], 'trial_ready': False, 'accepted': False}
    all_fail = set(failure_codes + blind_codes)
    # The v4.1.1 candidate is tested only as a *trial*, never accepted here.
    reasons = []
    if verdict == 'abstain' or 'unusable_review' in all_fail:
        reasons.append('blind verdict abstain/unusable; algorithm change cannot be authorized by assumed failure')
    if not all_fail:
        reasons.append('no measured/blind failure: zero-trigger rule rejects trying a new mechanism')
    if any(c in all_fail for c in ['DIRECTION_FAIL', 'CONTACT_TIMING_FAIL', 'CAMERA_DRIFT', 'IDENTITY_FAIL']):
        reasons.append('v4.1.1 only targets localization/early positive/old-damage; observed motion/camera failure requires a different mechanism, do not claim it is addressed')
    if 'PREFIX_F0_24_SPILL' in all_fail or 'PREFIX_F25_38_SPILL' in all_fail:
        task['required_changes'].append('remove post-step unconstrained substitution; couple at packed input before OWN forward; lock non-selected rows each step to baseline')
    if 'POST_EVENT_PERSISTENCE' in blind_codes:
        task['required_changes'].append('blind review reports persistence outside intended window: lock complement throughout all 14 steps and re-measure; F57–95 alone is inside the preregistered window and is not proof of this code')
    if 'EARLY_CONTACT_FALSE_POSITIVE' in all_fail or 'CONTACT_HISTORY_UNBOUND' in all_fail:
        task['required_changes'].append('gate each corner response by real force_contacts>0 at or before token start; no encoder response before first true contact')
    if 'OLD_DAMAGE_EDIT' in all_fail or 'OLD_DAMAGE_MASK_MISSING' in all_fail:
        task['required_changes'].append('bind official frozen left-door old_damage vertices; exclude their projected cells; report actual overlap and post-generation effect')
    if any(c in all_fail for c in ['NO_IDENTIFIABLE_VISUAL_EFFECT', 'NO_LOCALIZED_RESPONSE_VISIBLE']):
        task['required_changes'].append('v4.1.1 alone is insufficient: add/justify a mechanism for visible localized coupling; do not launch it as if it addressed invisibility')
        reasons.append('blind evidence says not visibly localized: pre-blind v4.1.1 is weaker in amplitude and cannot be counted as the fix')
    task['forbidden'] = ['do not change frozen acceptance thresholds', 'zero-force/zero-selected/zero-native-update run must be rejected',
                         'do not call static toy tests real H3 evidence', 'do not reuse v4.1.1 without real force/native logs']
    task['required_changes'] = sorted(set(task['required_changes']))
    allow_v5 = (verdict == 'fail' and bool(all_fail) and not any(c in all_fail for c in ['DIRECTION_FAIL', 'CONTACT_TIMING_FAIL', 'CAMERA_DRIFT', 'IDENTITY_FAIL'])
                and CANDIDATES['g2-v5.0.0-core-coupled']['trial_ready'])
    task['controller_allowance'] = ('allow_v5_core_as_trial_only' if allow_v5 else ('deny_or_revise' if reasons else 'allow_v411_as_trial_only'))
    task['v411_unchanged_denied'] = bool(reasons)
    task['selected_candidate'] = 'g2-v5.0.0-core-coupled' if allow_v5 else None
    task['v5_provenance'] = CANDIDATES['g2-v5.0.0-core-coupled'] if allow_v5 else None
    if allow_v5:
        task['required_changes'] += ['trial v5: keep only causal encoder weights >=0.8 (84 core rows), gain 2.5, preserve full complement lock and native selected update at every step', 'report residual registration/visibility unproven and accept negative result if visible localized response absent']
        task['required_changes'] = sorted(set(task['required_changes']))
    task['reasons'] = reasons
    out['task'] = task
    decisions = {'schema': SCHEMA, 'utc': now(), 'g1': {'measured_codes_before_review': codes, 'measured_failure_codes': failure_codes, 'blind': v},
                 'g2_trial': {'candidate': task['selected_candidate'], 'v411_unchanged_trial_allowed': task['controller_allowance'] == 'allow_v411_as_trial_only',
                              'trial_allowed': allow_v5 or task['controller_allowance'] == 'allow_v411_as_trial_only',
                              'accepted': False, 'reasons': reasons,
                              'pre_review_candidate': True, 'claim_of_autonomous_evolution': False}}
    for path, obj in [(args.task_out, task), (args.decision_out, decisions)]:
        Path(path).parent.mkdir(parents=True, exist_ok=True); Path(path).write_text(json.dumps(obj, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'measured': codes, 'blind': verdict, 'blind_codes': blind_codes, 'allowance': task['controller_allowance'], 'reasons': reasons}, ensure_ascii=False))


def evaluate(args):
    """Evaluate actual G2 outputs. Static tests never reach this function's accept branch."""
    m = json.loads(Path(args.measurement).read_text()); st = json.loads(Path(args.steering).read_text()); rv = json.loads(Path(args.review).read_text())
    trials = []
    for p in m.get('pairs', []):
        rid = p.get('request_id'); s = st.get(rid, {})
        checks = {
            'real_14steps': s.get('steps') == 14 or s.get('n_steps') == 14,
            'force_nonzero_steps_positive': s.get('force_nonzero_steps', 0) > 0 and s.get('force_l2_sum', 0.0) > 0,
            'native_selected_update_positive': s.get('native_selected_delta_last', 0) > 0,
            'prefix_F0_38_bit_identical': p['blocks']['F0_24']['changed_frames'] == 0 and p['blocks']['F25_38_prefix']['changed_frames'] == 0,
            'event_effect_present': p['blocks']['F39_56_early']['changed_frames'] > 0,
        }
        trials.append({'pair': p['id'], 'request_id': rid, 'checks': checks, 'all_engineering_checks': all(checks.values()),
                       'first_changed_frame': p['first_changed_frame'], 'blocks': p['blocks']})
    outcome = {'schema': SCHEMA, 'stage': 'evaluate-g2', 'utc': now(), 'inputs': {'measurement_sha256': sha(args.measurement),
               'steering_sha256': sha(args.steering), 'review_sha256': sha(args.review)},
               'trials': trials, 'all_three_engineering_checks': len(trials) == 3 and all(t['all_engineering_checks'] for t in trials),
               'blind_verdict': rv.get('verdict'), 'blind_failure_codes': rv.get('failure_codes', []),
               'accepted': False, 'decision': 'pending'}
    if outcome['all_three_engineering_checks'] and rv.get('verdict') == 'pass' and not rv.get('failure_codes', []):
        outcome.update({'accepted': True, 'decision': 'retain_g2_candidate'})
    elif not outcome['all_three_engineering_checks']:
        outcome['decision'] = 'reject_or_revise_g2: engineering checks failed; do not advance as localized causal success'
    else:
        outcome['decision'] = 'reject_or_revise_g2: blind gate did not pass or abstained'
    Path(args.out).parent.mkdir(parents=True, exist_ok=True); Path(args.out).write_text(json.dumps(outcome, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps({'decision': outcome['decision'], 'accepted': outcome['accepted'], 'engineering': outcome['all_three_engineering_checks'], 'blind': outcome['blind_verdict']}, ensure_ascii=False))


if __name__ == '__main__':
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest='cmd', required=True)
    p = sub.add_parser('plan'); p.add_argument('--measurement', required=True); p.add_argument('--review', required=True)
    p.add_argument('--task-out', required=True); p.add_argument('--decision-out', required=True); p.set_defaults(func=plan)
    e = sub.add_parser('evaluate'); e.add_argument('--measurement', required=True); e.add_argument('--steering', required=True)
    e.add_argument('--review', required=True); e.add_argument('--out', required=True); e.set_defaults(func=evaluate)
    args = ap.parse_args(); args.func(args)
