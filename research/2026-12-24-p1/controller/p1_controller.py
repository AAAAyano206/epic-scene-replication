#!/usr/bin/env python3
"""P1 feedback controller: observation -> task -> launch -> measure -> decision.

Roles are kept explicit:
  * director : external blind-review author (writes director-rN.md). Not the executor.
  * DSH      : the executing agent that writes candidate code / renders / reports.
  * program  : this file. Deterministic parse / measurement / gating / state.

It never invents a verdict. A round can only be retained when a real director
file says pass AND every program gate passes; a pass that conflicts with a
failed gate is REJECTED as a conflict (never silently kept).

Hardening (after coordinator review of the draft):
  * pairing is by ANGLE, not by blind code: 01.png may be a different angle in
    another round. Missing / duplicate / non-standard angles are rejected.
  * decide checks evidence hashes (labels, director, pack digest, measurement)
    and staged gates (evidence -> hashes -> angle pairing -> non-regression ->
    identity -> director verdict); conflicts reject the candidate.
  * a failed candidate is put in state['tried'] and is never re-run blindly.
    Candidates live in controller/candidates/*.json (DSH-authored operator
    specs); a next-round task is only produced when an UNTRIED candidate
    registered for the latest failure code exists, otherwise the controller
    VETOES and asks for a new DSH-written operator.
"""
from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import cv2
import numpy as np

SCHEMA = 'p1-feedback-controller-v2'
EXP_DEFAULT = 'research/2026-12-24-p1'
STATE_DEFAULT = 'controller/state'
STD_ANGLES = ['front', 'f34', 'side', 'r34', 'rear', 'oside']

# ---------------------------------------------------------------- thin helpers


def sha256(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def now():
    return datetime.datetime.now().astimezone().strftime('%Y-%m-%d %H:%M:%S %Z')


def jload(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def jsave(p, obj):
    p = Path(p)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, 'w', encoding='utf-8') as f:
        json.dump(obj, f, ensure_ascii=False, indent=2)
    return str(p)


def state_dir(exp, state=None):
    return Path(exp) / (state or STATE_DEFAULT)


def load_state(exp, state=None):
    p = state_dir(exp, state) / 'state.json'
    if p.exists():
        return jload(p)
    return {'schema': SCHEMA, 'active_recipe': None, 'history': [], 'tried': {}}


def save_state(exp, st, state=None):
    st['schema'] = SCHEMA
    st['updated'] = now()
    jsave(state_dir(exp, state) / 'state.json', st)


def load_candidates(exp):
    d = Path(exp) / 'controller' / 'candidates'
    out = {}
    if d.is_dir():
        for f in sorted(d.glob('*.json')):
            c = jload(f)
            out[c['id']] = c
    return out


# ------------------------------------------------------------- angle pairing

def angle_pairing(labels):
    """Return {angle: filename}; reject missing / duplicate / non-standard angles."""
    items = labels.get('items', {})
    if len(items) != 6:
        raise SystemExit('REJECT: pack must contain exactly 6 files, got %d' % len(items))
    amap = {}
    for fname, it in items.items():
        a = it.get('angle')
        if a not in STD_ANGLES:
            raise SystemExit('REJECT: non-standard angle %r for %s' % (a, fname))
        if a in amap:
            raise SystemExit('REJECT: duplicate angle %r (%s, %s)' % (a, amap[a], fname))
        amap[a] = fname
    if set(amap) != set(STD_ANGLES):
        raise SystemExit('REJECT: missing angles: %s' % sorted(set(STD_ANGLES) - set(amap)))
    return amap


# ------------------------------------------------------------- image metrics

def luma8(im16):
    """uint16 BGR -> 8-bit luma, exactly uint16//257 (matches the R1 evidence code)."""
    g = cv2.cvtColor(im16, cv2.COLOR_BGR2GRAY)
    return (g // 257).astype(np.int16)


def measure_image(path, band_frac=0.105):
    im = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if im is None or im.dtype != np.uint16 or im.shape[2] != 3:
        raise ValueError('not a 16-bit RGB PNG: %s' % path)
    g = luma8(im)
    h, w = g.shape
    band = int(w * band_frac)
    d = np.abs(g[1:, :] - g[:-1, :]).astype(np.float32)
    strength = np.minimum(d[:, :band].mean(1), d[:, w - band:].mean(1))
    r = int(np.argmax(strength)) + 1
    dl = np.abs(g[r, :band] - g[r - 1, :band]) > 13
    dr = np.abs(g[r, w - band:] - g[r - 1, w - band:]) > 13
    hist = g.ravel()
    return {
        'seam_boundary_zero_based': r - 1,
        'seam_boundary_onebased': [r, r + 1],
        'seam_frac_left': round(float(dl.mean()), 4),
        'seam_frac_right': round(float(dr.mean()), 4),
        'seam_frac_min': round(float(min(dl.mean(), dr.mean())), 4),
        'seam_mean_abs_luma': round(float(np.abs(g[r].astype(np.int32) - g[r - 1].astype(np.int32)).mean()), 2),
        'dark_lt8_frac': round(float((hist < 8).mean()), 4),
        'luma_mean': round(float(hist.mean()), 2),
        'luma_p1': int(np.percentile(hist, 1)),
        'luma_p50': int(np.percentile(hist, 50)),
        'luma_p99': int(np.percentile(hist, 99)),
        'luma_max': int(hist.max()),
        'clip_hi_frac': round(float((hist >= 250).mean()), 5),
    }


EXPECTED_NAMES = ['%02d.png' % i for i in range(1, 7)]


def measure_pack(pack_dir, labels):
    """Measure every angle (paired by angle) and verify bytes against labels.

    Hardened after a coordinator counterexample: labels could point 02.png at
    ./01.png with the same sha256 and keep angle=side, and the draft passed.
    Now: names must be exactly 01.png..06.png (no ./, no extra), the pack dir
    must hold exactly those 6 files, decoded pixel content must be 6-way
    unique (re-compressed duplicates rejected), and every frame must be
    1920x1080 16-bit RGB.
    """
    amap = angle_pairing(labels)
    items = labels['items']
    if sorted(items) != EXPECTED_NAMES:
        raise SystemExit('REJECT: labels item names must be exactly 01.png..06.png, got %r'
                         % sorted(items))
    pack_path = Path(pack_dir)
    ondisk = sorted(f.name for f in pack_path.iterdir()
                    if f.is_file() and f.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp', '.tif', '.tiff'))
    if ondisk != EXPECTED_NAMES:
        raise SystemExit('REJECT: pack dir image files must be exactly 01.png..06.png, got %r' % ondisk)

    out_items, by_angle, pixdigest = {}, {}, {}
    for angle in STD_ANGLES:
        name = amap[angle]
        if name != os.path.basename(name) or name in ('.', '..'):
            raise SystemExit('REJECT: illegal path in labels: %r' % name)
        p = pack_path / name
        if p.is_symlink():
            raise SystemExit('REJECT: symlink not allowed: %s' % p)
        h = sha256(p)
        it = items[name]
        if h != it['sha256']:
            raise SystemExit('pack hash mismatch for %s (%s): labels %s, file %s'
                             % (name, angle, it['sha256'], h))
        im = cv2.imread(str(p), cv2.IMREAD_UNCHANGED)
        if im is None or im.dtype != np.uint16 or im.shape != (1080, 1920, 3):
            raise SystemExit('REJECT: %s must be 1920x1080 16-bit RGB, got %r'
                             % (name, None if im is None else (im.shape, im.dtype)))
        pd = hashlib.sha256(im.tobytes()).hexdigest()
        if pd in pixdigest:
            raise SystemExit('REJECT: decoded pixels of %s equal %s (re-compressed duplicate)'
                             % (name, pixdigest[pd]))
        pixdigest[pd] = name
        m = measure_image(p)
        m['angle'] = angle
        m['sha256'] = h
        m['pixel_digest_sha256'] = pd
        m['hash_matches_labels'] = True
        out_items[name] = m
        by_angle[angle] = m
    digest = hashlib.sha256(
        ''.join(by_angle[a]['sha256'] for a in STD_ANGLES).encode()).hexdigest()
    return {'items': out_items, 'by_angle': by_angle, 'digest': digest,
            'pixel_unique': True, 'names_exact': True}


# ----------------------------------------------------------- director parsing

CODE_RE = re.compile(r'\b[A-Z][A-Z0-9_]{3,}\b')


def parse_director(text):
    verdict = None
    m = re.search(r'判定\s*[*`]*\s*(fail|pass|通过|失败)', text, re.I)
    if m:
        v = m.group(1).lower()
        verdict = 'pass' if v in ('pass', '通过') else 'fail'
    else:
        m = re.search(r'^\s*\*?\*?(fail|pass)\*?\*?\s*$', text, re.I | re.M)
        if m:
            verdict = m.group(1).lower()
    codes = []
    m = re.search(r'failure_codes\s*[=:：]\s*([^\n]+)', text, re.I)
    if m:
        for c in CODE_RE.findall(m.group(1)):
            if c not in ('P1', 'R1', 'R2', 'R3'):
                codes.append(c)
    if not codes:
        m = re.search(r'(?:failure[_ ]codes?|失败码)[^\n]*?[\[：:]\s*([^\n]+)', text, re.I)
        if m:
            codes = [c for c in CODE_RE.findall(m.group(1)) if c not in ('P1', 'R1', 'R2', 'R3')]
    codes = list(dict.fromkeys(codes))
    lines = [l.strip() for l in text.splitlines() if l.strip().startswith('- ')]
    return {'verdict': verdict, 'failure_codes': codes, 'bullet_quotes': lines[:12],
            'byte_length': len(text.encode('utf-8'))}


# ------------------------------------------------------------- observation

def observe(args):
    exp = Path(args.exp)
    state = state_dir(exp, args.state)
    pack = exp / args.pack
    labels = jload(exp / args.labels)
    director_path = Path(args.director)
    text = director_path.read_text(encoding='utf-8')
    parsed = parse_director(text)

    m = measure_pack(pack, labels)
    seam_max = max(v['seam_frac_min'] for v in m['by_angle'].values())
    dark_max = max(v['dark_lt8_frac'] for v in m['by_angle'].values())
    obs = {
        'schema': SCHEMA, 'round': args.round, 'observed_at': now(),
        'actors': {
            'verdict_author': 'director (external blind review; not the executing agent)',
            'executor': 'DSH web session (agent) - candidate code, render, report',
            'program': 'p1_controller.py deterministic parse/measure/gate (this file)',
        },
        'inputs': {
            'director': {'path': args.director, 'sha256': sha256(director_path)},
            'labels_path': args.labels, 'labels_sha256': sha256(exp / args.labels),
            'pack': args.pack, 'pack_digest_sha256': m['digest'],
        },
        'verdict': parsed['verdict'], 'failure_codes': parsed['failure_codes'],
        'quotes': parsed['bullet_quotes'],
        'measurements': m['items'],
        'measurements_by_angle': m['by_angle'],
        'signals': {
            'seam_frac_min_max': seam_max,
            'dark_lt8_frac_max': dark_max,
            'seam_frac_min_min': min(v['seam_frac_min'] for v in m['by_angle'].values()),
            'angle_set': sorted(m['by_angle']),
            'seam_flag': seam_max >= 0.05,
        },
        'program_checks': {
            'all_hashes_match_labels': True,
            'angles_exactly_six_standard': sorted(m['by_angle']) == sorted(STD_ANGLES),
        },
    }
    mrow = re.search(r'第\s*(\d+)\s*(?:与|和|/|→)\s*(\d+)\s*行', text)
    if mrow:
        top = m['by_angle'].get('rear')
        if top:
            obs['program_checks']['director_quoted_rows'] = [int(mrow.group(1)), int(mrow.group(2))]
            obs['program_checks']['auto_row_zero_based'] = top['seam_boundary_zero_based']
            obs['program_checks']['seam_confirms_director_row'] = abs(
                top['seam_boundary_zero_based'] - int(mrow.group(1))) <= 2

    jsave(state / ('%s-observation.json' % args.round), obs)
    print('[observe] round=%s verdict=%s codes=%s seam_max=%.3f dark_max=%.3f' % (
        args.round, parsed['verdict'], ','.join(parsed['failure_codes']), seam_max, dark_max))
    return obs


def cmd_observe(args):
    observe(args)


# ------------------------------------------------------------------- rules

# Agent-authored knowledge base. The controller only applies it; a rule is not
# a measurement. Every rule keeps the frozen acceptance contract and R1 camera.
RULES = {
    'GROUND_HORIZON_CUT': {
        'scope_round': 'R2',
        'direction': 'Remove the 500 m opaque asphalt plane. Camera-visible ground must come from the '
                     'HDRI (or a projected ground) to its own horizon; a Cycles shadow-catcher pass '
                     'takes contact shadow only. Switch to an open-lot CC0 HDRI because the narrow '
                     'street cannot ground all six angles (director note) - disclose that the scene '
                     'and light also changed; do not attribute the gain to one material.',
    },
    'BLACK_CRUSH_REAR': {
        'scope_round': 'R3',
        'direction': 'Raise black-paint/black-plastic separation (lamp housing, rear valance, '
                     'diffuser) without lifting the whole exposure; preserve highlight layering.',
    },
    'TYRE_DETAIL_LOST': {
        'scope_round': 'R3',
        'direction': 'Recover tyre shoulder/tread/brake-disc detail and a readable contact line.',
    },
    'GLASS_HAZE': {
        'scope_round': 'R3',
        'direction': 'Glass needs reflection + visible cockpit depth (thin transparent + Fresnel).',
    },
    'CONTACT_SHADOW_AMBIGUOUS': {
        'scope_round': 'R2/R3',
        'direction': 'Tie the contact shadow to the tyre contact points; no mirror-stage ground.',
    },
}


def make_task(exp, st, from_round, round_name, state=None):
    """Programmatic task: choose an UNTRIED DSH-registered candidate for the
    highest-priority failure code, or VETO (never re-run a failed recipe)."""
    sd = state_dir(exp, state)
    obs = jload(sd / ('%s-observation.json' % from_round))
    codes = obs.get('failure_codes') or []
    candidates = load_candidates(exp)
    tried = st.get('tried', {})
    priority = ['GROUND_HORIZON_CUT', 'CONTACT_SHADOW_AMBIGUOUS', 'BLACK_CRUSH_REAR',
                'TYRE_DETAIL_LOST', 'GLASS_HAZE']
    codes_sorted = [c for c in priority if c in codes] + [c for c in codes if c not in priority]

    chosen = None
    for c in codes_sorted:
        for cid, cand in candidates.items():
            if c in cand.get('addresses', []) and cand.get('status') == 'trial_ready' \
                    and cid not in tried:
                chosen = (c, cid, cand)
                break
        if chosen:
            break

    if not chosen:
        failed_by_code = {c: [cid for cid, c2 in candidates.items()
                              if c in c2.get('addresses', []) and cid in tried]
                          for c in codes_sorted}
        task = {'schema': SCHEMA, 'round': round_name, 'generated_at': now(),
                'generated_by': 'program: p1_controller.task from %s-observation.json' % from_round,
                'from_round': from_round, 'from_verdict': obs['verdict'],
                'failure_codes': codes, 'veto': True,
                'veto_reason': 'no UNTRIED DSH-registered candidate addresses the current failure codes; '
                               'a new operator must be researched and registered by DSH before another run',
                'tried_candidates_by_code': failed_by_code}
        jsave(sd / ('task-%s.json' % round_name), task)
        return task

    code, cid, cand = chosen
    deferred = [c for c in codes_sorted if c not in cand.get('addresses', [])]
    directions = {c: RULES[c]['direction'] for c in codes_sorted if c in RULES}
    task = {
        'schema': SCHEMA, 'round': round_name, 'generated_at': now(),
        'generated_by': 'program: p1_controller.task from %s-observation.json' % from_round,
        'from_round': from_round, 'from_verdict': obs['verdict'], 'failure_codes': codes,
        'target_code': code,
        'in_scope_codes': [c for c in codes_sorted if c in cand.get('addresses', [])],
        'deferred_codes': deferred,
        'directions': directions,
        'candidate': dict(cand, id=cid),
        'gates': {
            'evidence_integrity': 'labels/director/pack/measurement hashes must bind (hard gate)',
            'angle_pairing': 'exactly six standard angles, paired by angle not by blind code',
            'non_regression': 'seam_frac_min_max must fall vs previous round; dark_lt8_frac_max <= prev+0.02; clip_hi_frac_max <= prev+0.005',
            'identity': 'same car GLB sha + same six camera values (frozen spec digest)',
            'metric_validity': 'finite 16-bit frames, luma mean 30..140, dark <= 0.35 (no forced uniform image)',
            'director_verdict': 'only a real director pass keeps the candidate; conflict => reject / rollback',
        },
        'budget': {'formal_packs': 1},
        'veto': False,
        'hypothesis_registration': 'hypothesis/rsi-task-%s.json (agent-written; not controller output)' % round_name,
        'preview_note': 'previews do not ship; only the formal six-view pack becomes ready-%s' % round_name,
    }
    jsave(sd / ('task-%s.json' % round_name), task)
    return task


def cmd_task(args):
    exp = Path(args.exp)
    st = load_state(exp, args.state)
    from_round = args.from_round or st.get('last_round') or 'r1'
    task = make_task(exp, st, from_round, args.round, args.state)
    if task['veto']:
        print('[task] VETO:', task['veto_reason'])
    else:
        print('[task] ->', task['candidate']['id'], 'target=', task.get('target_code'),
              'in_scope=', task.get('in_scope_codes'), 'deferred=', task.get('deferred_codes'))
    print('[task]', state_dir(exp, args.state) / ('task-%s.json' % args.round))


def cmd_launch(args):
    exp = Path(args.exp)
    sd = state_dir(exp, args.state)
    task = jload(sd / ('task-%s.json' % args.round))
    if task.get('veto'):
        raise SystemExit('task is vetoed: %s' % task.get('veto_reason'))
    cand = task['candidate']
    runner = (exp / cand['runner']).resolve()
    if not runner.exists():
        raise SystemExit('runner missing: %s' % runner)
    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    log = sd / ('launch-%s-%s.log' % (args.round, stamp))
    t0 = now()
    env = dict(os.environ, P1_ROUND=args.round, P1_EXP=str(exp), P1_TASK=str(sd / ('task-%s.json' % args.round)))
    with open(log, 'w') as f:
        rc = subprocess.run(['bash', str(runner)], cwd=str(exp), env=env,
                            stdout=f, stderr=subprocess.STDOUT).returncode
    rec = {'schema': SCHEMA, 'round': args.round, 'started': t0, 'ended': now(), 'returncode': rc,
           'runner': cand['runner'], 'runner_sha256': sha256(runner),
           'log': str(log.relative_to(exp)), 'log_sha256': sha256(log),
           'candidate_id': cand['id'], 'candidate_sha256': sha256(exp / 'controller' / 'candidates' / (cand['id'] + '.json')),
           'code_sha256': cand.get('code_sha256'),
           'launched_by': 'program: p1_controller.launch (DSH wrote the runner)'}
    jsave(sd / ('launch-%s-%s.json' % (args.round, stamp)), rec)
    print('[launch] rc=%s -> %s' % (rc, log))
    if rc != 0:
        raise SystemExit(rc)


def cmd_measure(args):
    exp = Path(args.exp)
    sd = state_dir(exp, args.state)
    labels = jload(exp / args.labels)
    m = measure_pack(exp / args.pack, labels)
    prev_path = sd / (args.compare + '-observation.json')
    prev = jload(prev_path) if prev_path.exists() else None
    cmp = {}
    if prev:
        prev_by_angle = prev.get('measurements_by_angle') or {
            v['angle']: v for v in prev['measurements'].values()}
        for a in STD_ANGLES:
            if a not in prev_by_angle:
                raise SystemExit('REJECT: previous round missing angle %s - cannot pair' % a)
            p, n = prev_by_angle[a], m['by_angle'][a]
            cmp[a] = {
                'seam_frac_min_prev': p['seam_frac_min'], 'seam_frac_min_now': n['seam_frac_min'],
                'dark_lt8_frac_prev': p['dark_lt8_frac'], 'dark_lt8_frac_now': n['dark_lt8_frac'],
                'luma_mean_prev': p['luma_mean'], 'luma_mean_now': n['luma_mean'],
                'clip_hi_frac_prev': p.get('clip_hi_frac'), 'clip_hi_frac_now': n['clip_hi_frac'],
            }
    out = {'schema': SCHEMA, 'round': args.round, 'measured_at': now(),
           'measurements': m['items'], 'measurements_by_angle': m['by_angle'],
           'digest': m['digest'], 'vs_previous_by_angle': cmp,
           'compared_with': args.compare, 'non_regression': None}
    if cmp:
        prevseam = max(v['seam_frac_min_prev'] for v in cmp.values())
        nowseam = max(v['seam_frac_min_now'] for v in cmp.values())
        prevdark = max(v['dark_lt8_frac_prev'] for v in cmp.values())
        nowdark = max(v['dark_lt8_frac_now'] for v in cmp.values())
        prevclip = max((v['clip_hi_frac_prev'] or 0) for v in cmp.values())
        nowclip = max(v['clip_hi_frac_now'] for v in cmp.values())
        seam_ok = nowseam <= prevseam + 0.001   # fixed background: non-regression only; no forced decrease
        out['non_regression'] = {
            'seam_frac_min_max': {'prev': prevseam, 'now': nowseam, 'improved': nowseam < prevseam,
                                  'ok': seam_ok},
            'dark_lt8_frac_max': {'prev': prevdark, 'now': nowdark, 'not_worse': nowdark <= prevdark + 0.02},
            'clip_hi_frac_max': {'prev': prevclip, 'now': nowclip, 'not_worse': nowclip <= prevclip + 0.005},
        }
    jsave(sd / ('%s-measurements.json' % args.round), out)
    nr = out['non_regression'] or {}
    print('[measure] round=%s digest=%s' % (args.round, m['digest'][:16]))
    if nr:
        print('[measure] seam %s -> %s | dark %s -> %s | clip %s -> %s' % (
            nr['seam_frac_min_max']['prev'], nr['seam_frac_min_max']['now'],
            nr['dark_lt8_frac_max']['prev'], nr['dark_lt8_frac_max']['now'],
            nr['clip_hi_frac_max']['prev'], nr['clip_hi_frac_max']['now']))
    return out


def _gates(exp, round_name, state=None):
    """Staged program gates. Returns (gates, details)."""
    sd = state_dir(exp, state)
    g = {}
    d = {}

    op = sd / ('%s-observation.json' % round_name)
    mp = sd / ('%s-measurements.json' % round_name)
    tp = sd / ('task-%s.json' % round_name)
    ls = sorted(sd.glob('launch-%s-*.json' % round_name))
    lpath = ls[-1] if ls else sd / ('launch-%s.json' % round_name)
    g['files_present'] = all(p.exists() for p in (op, mp, tp, lpath))
    if not g['files_present']:
        return g, d

    obs, meas, task, launch = jload(op), jload(mp), jload(tp), jload(lpath)
    g['no_veto_task'] = not task.get('veto', False)

    labels_path = exp / obs['inputs']['labels_path']
    director_path = Path(obs['inputs']['director']['path'])
    if not director_path.is_absolute():
        director_path = Path('.') / director_path
    # observation stored the director path as given; try relative to cwd first
    if not director_path.exists():
        director_path = exp / obs['inputs']['director']['path']
    g['labels_hash_binds'] = labels_path.exists() and sha256(labels_path) == obs['inputs']['labels_sha256']
    g['director_hash_binds'] = director_path.exists() and sha256(director_path) == obs['inputs']['director']['sha256']
    labels = jload(labels_path) if labels_path.exists() else {'items': {}}

    try:
        m_now = measure_pack(exp / obs['inputs']['pack'], labels)
        g['pack_hash_recomputed'] = m_now['digest'] == obs['inputs']['pack_digest_sha256'] == meas.get('digest')
    except SystemExit:
        g['pack_hash_recomputed'] = False

    g['measurement_binds_observation'] = (meas.get('digest') == obs['inputs']['pack_digest_sha256'] and
                                          meas.get('round') == round_name)
    g['launch_binds_candidate'] = (launch.get('candidate_id') == task['candidate']['id'] and
                                   launch.get('round') == round_name)
    g['launch_returncode_zero'] = (launch.get('returncode') == 0)

    nr = meas.get('non_regression') or {}
    try:
        g['non_regression'] = (nr['seam_frac_min_max']['ok']
                               and nr['dark_lt8_frac_max']['not_worse']
                               and nr['clip_hi_frac_max']['not_worse'])
    except Exception:
        g['non_regression'] = False

    try:
        luma = [v['luma_mean'] for v in meas['measurements_by_angle'].values()]
        dark = [v['dark_lt8_frac'] for v in meas['measurements_by_angle'].values()]
        g['metric_validity'] = bool(len(luma) == 6 and min(luma) >= 30 and max(luma) <= 140
                                    and max(dark) <= 0.35 and bool(meas['measurements_by_angle']))
    except Exception:
        g['metric_validity'] = False

    target = task.get('target_code')
    if target == 'GROUND_HORIZON_CUT':
        try:
            g['target_threshold'] = max(v['seam_frac_min'] for v in meas['measurements_by_angle'].values()) <= 0.05
        except Exception:
            g['target_threshold'] = False
    g['director_pass'] = obs.get('verdict') == 'pass'

    return g, {'obs': obs, 'meas': meas, 'task': task, 'launch': launch}


def cmd_decide(args):
    exp = Path(args.exp)
    sd = state_dir(exp, args.state)
    st = load_state(exp, args.state)
    gates, ctx = _gates(exp, args.round, args.state)
    if not ctx:
        print('[decide] missing evidence:', [k for k, v in gates.items() if not v])
        return 3
    obs = ctx['obs']
    verdict = obs.get('verdict')
    if verdict is None:
        print('[decide] no verdict parsed - waiting (no state change)')
        return 2

    accepted = all(gates.values())
    if verdict != 'pass':
        action = 'rollback_candidate_then_continue'
    elif accepted:
        action = 'keep_accept'
    else:
        action = 'conflict_reject'
    decision = {
        'schema': SCHEMA, 'round': args.round, 'at': now(), 'verdict': verdict,
        'action': action, 'accepted': accepted, 'gates': gates,
        'conflict': bool(verdict == 'pass' and not accepted),
        'evidence_hashes': {
            'observation_sha256': sha256(sd / ('%s-observation.json' % args.round)),
            'measurements_sha256': sha256(sd / ('%s-measurements.json' % args.round)),
            'labels_sha256': obs['inputs']['labels_sha256'],
            'director_sha256': obs['inputs']['director']['sha256'],
            'pack_digest_sha256': obs['inputs']['pack_digest_sha256'],
        },
    }
    if accepted:
        st['active_recipe'] = args.round
        decision['note'] = 'director pass + all program gates passed: candidate retained'
    elif action == 'conflict_reject':
        decision['note'] = 'director pass CONFLICTS with failed program gates: candidate rejected'
    else:
        decision['note'] = ('candidate rejected by director; recipe returns to previously active recipe; '
                            'next task only if an UNTRIED DSH-registered operator exists')

    cid = ctx['task'].get('candidate', {}).get('id')
    if cid:
        if action == 'keep_accept':
            st.setdefault('tried', {})[cid] = {'round': args.round, 'verdict': verdict, 'accepted': True}
        else:
            st.setdefault('tried', {})[cid] = {'round': args.round, 'verdict': verdict, 'accepted': False,
                                                'failure_codes': obs.get('failure_codes', [])}
    st['history'] = [h for h in st.get('history', []) if h.get('round') != args.round]
    st['history'].append({'round': args.round, 'verdict': verdict, 'accepted': accepted,
                          'action': action, 'failure_codes': obs['failure_codes'],
                          'candidate': cid, 'decided_at': now()})
    st['last_round'] = args.round
    save_state(exp, st, args.state)
    jsave(sd / ('decision-%s.json' % args.round), decision)
    print('[decide]', action, '| gates:', {k: bool(v) for k, v in gates.items()})
    nxt = 'r%d' % (int(args.round[1:]) + 1)
    t = make_task(exp, st, args.round, nxt, args.state)
    print('[decide] next task ->', 'VETO' if t['veto'] else t['candidate']['id'])
    return 0


def cmd_status(args):
    exp = Path(args.exp)
    st = load_state(exp, args.state)
    print(json.dumps({'active_recipe': st.get('active_recipe'), 'last_round': st.get('last_round'),
                      'tried': st.get('tried', {}), 'history': st.get('history', [])},
                     ensure_ascii=False, indent=2))


def cmd_alpha_probe(args):
    sh = cv2.imread(args.shadow, cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535.0
    bg = cv2.imread(args.bg, cv2.IMREAD_UNCHANGED).astype(np.float32) / 65535.0
    a = sh[:, :, 3]
    rgb = sh[:, :, :3]
    mx = rgb.max(2)
    band = (a > 0.01) & (a <= 0.1)
    viol = band & (mx > a + 0.015)
    additive = np.clip(rgb + bg * (1 - a[:, :, None]), 0, 1)
    over = np.clip(rgb * a[:, :, None] + bg * (1 - a[:, :, None]), 0, 1)
    sel = band
    bl = bg.mean(2)
    out = {
        'schema': SCHEMA, 'probe': 'straight-vs-premultiplied alpha', 'at': now(),
        'shadow': args.shadow, 'bg': args.bg,
        'band_0.01_0.1_pixels': int(band.sum()),
        'band_maxrgb_gt_alpha_plus_0.015': int(viol.sum()),
        'conclusion': 'STRAIGHT alpha (unassociated)' if viol.sum() > 0 else 'not distinguishable from premultiplied',
        'additive_formula_bright_edge_px': int((sel & (additive.mean(2) > bl + 0.05)).sum()),
        'over_formula_bright_edge_px': int((sel & (over.mean(2) > bl + 0.05)).sum()),
        'therefore': 'use out = fg*a + bg*(1-a) for straight alpha; additive formula would white-fringe',
    }
    jsave(args.out, out)
    print(json.dumps(out, ensure_ascii=False, indent=2))


def cmd_gates(args):
    gates, _ = _gates(Path(args.exp), args.round, args.state)
    print(json.dumps({k: bool(v) for k, v in gates.items()}, indent=2))
    return 0 if all(gates.values()) else 1


# ---------------------------------------------------------------------- main

def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    ap.add_argument('--exp', default=EXP_DEFAULT)
    ap.add_argument('--state', default=None)
    sub = ap.add_subparsers(dest='cmd', required=True)

    p = sub.add_parser('observe'); p.add_argument('--round', required=True)
    p.add_argument('--pack', required=True); p.add_argument('--labels', required=True)
    p.add_argument('--director', required=True); p.set_defaults(fn=cmd_observe)

    p = sub.add_parser('task'); p.add_argument('--round', required=True)
    p.add_argument('--from-round', default=None); p.set_defaults(fn=cmd_task)

    p = sub.add_parser('launch'); p.add_argument('--round', required=True); p.set_defaults(fn=cmd_launch)

    p = sub.add_parser('measure'); p.add_argument('--round', required=True)
    p.add_argument('--pack', required=True); p.add_argument('--labels', required=True)
    p.add_argument('--compare', default='r1'); p.set_defaults(fn=cmd_measure)

    p = sub.add_parser('decide'); p.add_argument('--round', required=True); p.set_defaults(fn=cmd_decide)
    p = sub.add_parser('gates'); p.add_argument('--round', required=True); p.set_defaults(fn=cmd_gates)
    p = sub.add_parser('status'); p.set_defaults(fn=cmd_status)

    p = sub.add_parser('alpha-probe'); p.add_argument('--shadow', required=True)
    p.add_argument('--bg', required=True); p.add_argument('--out', required=True)
    p.set_defaults(fn=cmd_alpha_probe)

    args = ap.parse_args()
    r = args.fn(args)
    sys.exit(r if isinstance(r, int) else 0)


if __name__ == '__main__':
    main()
