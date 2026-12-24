#!/usr/bin/env python3
"""G51 contact mechanics for the *reference render only*.

Same rigid-body states and 120 Hz ticks as G50 (states.csv is read-only, never
re-solved or modified on disk).  We replace the roof-support kinematic crush
lookup by an explicit local elastoplastic contact law and add a right-hand
door-frame yield field and roof-rail ground sparks emitted at measured contact
points.  These are rendered reference pixels; no pixels are pasted into H3
outputs.  The model is a stylised constitutive law, not calibrated FEM.
"""
from __future__ import annotations
import hashlib, json
from pathlib import Path
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
STATES = ROOT / 'research/2026-12-23-spindle/free/evidence/states.csv'
CONTACTS = ROOT / 'research/2026-12-23-spindle/free/evidence/contacts.csv'
# Roof-support corners in vehicle local coordinates, matched to lining._roof_crush:
# index: (x, y, nominal roof z before yielding). d0/d2 are rear/front on -x,
# d1/d3 on +x; p is the persistent set, d total support travel.
CORNERS = np.array([[-.62, -.90, .695], [ .62, -.90, .695], [-.62, .90, .695], [.62, .90, .695]])
ARM = {
    'rebound': dict(elastic_gain=2.6, recovery=True, label='elastoplastic-rebound-crown'),
    'norebound': dict(elastic_gain=0.0, recovery=False, label='counterfactual-no-rebound-crown'),
    'baseline': dict(elastic_gain=1.0, recovery=True, label='G50-support-baseline'),
}
MU = 0.38                 # dry-steel/rubber against wet aggregate; model parameter
SEED = 51051

def load_states():
    s = np.genfromtxt(STATES, delimiter=',', names=True).view(np.recarray)
    assert len(s) == 480 and np.array_equal(s.tick, np.arange(480))
    return s

def solve(states=None, arm='rebound', k=None, recovery=None):
    """Return per-tick crush q[480,4] and contact telemetry dict."""
    s = load_states() if states is None else states
    cfg = dict(ARM[arm]) if arm in ARM else dict(elastic_gain=float(k), recovery=bool(recovery), label='custom')
    if k is not None: cfg['elastic_gain'] = float(k)
    if recovery is not None: cfg['recovery'] = bool(recovery)
    D = np.maximum(np.stack([s[f'd{i}'] for i in range(4)], 1), 0.)
    P = np.clip(np.stack([s[f'p{i}'] for i in range(4)], 1), 0., .5)
    # Irreversibility: permanent set can only grow; total travel envelope can only grow.
    R = np.maximum.accumulate(P, axis=0)
    M = np.maximum.accumulate(np.maximum(D, R), axis=0)
    E = np.maximum(M - R, 0.)
    frac = np.divide(D - R, E, out=np.zeros_like(D), where=E > 1e-6)
    frac = np.clip(frac, 0., 1.)
    # Inward travel follows the measured total support travel exactly (so the
    # panel never sinks through the road).  What is new in G51 is the
    # elastoplastic *outward spring-back crown* after a loaded contact unloads:
    # stored peak elastic energy E times unloaded fraction (1-frac).  The
    # counterfactual keeps the same peak/residual dent but disables this sheet-
    # metal rebound crown (fully plastic residual state).
    q = D.copy()
    # Ground-safe bulge coefficient: nominal corner height above road after D,
    # using the rigid pose; reserve 12 mm clearance at the support.
    import sys
    sys.path.insert(0, str(ROOT / 'research/2026-12-23-rebar/programs'))
    from props import pose
    k_eff = np.zeros(480)
    for t in range(480):
        r, xyz = pose(s[t])
        need = []
        for i in range(4):
            loc = CORNERS[i].copy(); loc[2] = .695 - D[t, i]
            z = float((loc @ r.T + xyz)[2])
            want = E[t, i] * (1. - frac[t, i]) * float((np.maximum(np.stack([s[f'n{j}'] for j in range(4)], 1), 0.)[t, i]) <= 500.)
            denom = max(0., -float(r[2, 2])) * want
            if want > 1e-12 and denom > 1e-12:
                need.append(max(0., z - .012) / denom)
        k_eff[t] = min([cfg['elastic_gain'], *need]) if need else 0.
        k_eff[t] = max(0., k_eff[t])
    # load state per corner from the contact force array (N is read above).
    N = np.maximum(np.stack([s[f'n{i}'] for i in range(4)], 1), 0.)
    unloaded = (N <= 500.).astype('f4')
    g = k_eff[:, None] * E * (1. - frac) * unloaded
    g[M < .015] = 0.
    # REQUIRED: true force-weighted world contact patches from MuJoCo.  These
    # are the sole positions/times used for sparks; the nominal local corners
    # above are used ONLY for the panel deformation field, never as contacts.
    c = np.genfromtxt(CONTACTS, delimiter=',', names=True)
    assert len(c) == 1920 and np.array_equal(c['tick'], np.repeat(np.arange(480), 4))
    assert np.array_equal(c['id'], np.tile(np.arange(4), 480))
    pos = np.zeros((480, 4, 3));
    for i in range(4):
        m = c['id'] == i; pos[:, i, :] = np.stack([c['x'][m], c['y'][m], c['z'][m]], 1)
    # Cross-check per-tick force against the rigid solve states.
    fmax = np.array([[c['force'][(c['id'] == i) & (c['tick'] == t)][0] for i in range(4)] for t in range(480)])
    force_error = float(np.max(np.abs(fmax - N)))
    assert force_error < 1.0, force_error
    # Material velocity of the contacting roof-rail point (world frame), from
    # the same rigid state v + omega x (p - centre); tangential (road) part.
    tangent_v = np.zeros((480, 4, 3)); slip = np.zeros((480, 4))
    for t in range(480):
        rv = s[t]; cen = np.array([rv.x, rv.y, rv.z]); vv = np.array([rv.vx, rv.vy, rv.vz]); om = np.array([rv.wx, rv.wy, rv.wz])
        for i in range(4):
            if fmax[t, i] > 0:
                v = vv + np.cross(om, pos[t, i] - cen)
                v[2] = 0.; tangent_v[t, i] = v; slip[t, i] = float(np.linalg.norm(v[:2]))
    power = MU * N * slip
    active = fmax > 0.
    return dict(q=q.astype('f4'), g=g.astype('f4'), k_eff=k_eff, D=D, P=P, R=R, M=M, frac=frac, N=N, force_contacts=fmax, pos=pos, vtan=tangent_v,
                slip=slip, power=power, active=active, cfg=cfg, mu=MU, corners=CORNERS,
                contact_source=str(CONTACTS.relative_to(ROOT)), contact_rows=len(c), force_max_abs_diff_N=force_error,
                contact_z_range=[float(c['z'][c['force']>0].min()), float(c['z'][c['force']>0].max())])

def contact_checks(sol):
    c = np.genfromtxt(CONTACTS, delimiter=',', names=True); s = load_states()
    return dict(contacts_rows=int(len(c)), ticks=480, patches=4, rows_with_force=int((c['force']>0).sum()),
                force_max_abs_diff_vs_states_N=sol['force_max_abs_diff_N'], z_range_true_contact_m=sol['contact_z_range'],
                active_ticks={f'id{i}': [int(x) for x in np.flatnonzero(sol['active'][:,i])] for i in range(4)},
                note='Contacts.csv is the original MuJoCo con.pos force-weighted average per tick; nominal corners are deformation-field only for sparks-free geometry.')

def sparks(sol, seed=SEED, only_active=True):
    """World-space roof-rail/ground friction sparks.

    Birth probability is driven by tangential friction power at the four actual
    support-ground contact points; no wheel-centre/axle additive sparks. Columns
    match props.trails: tick, pillar, force, x,y,z,vx,vy,vz,life,power.
    """
    rng = np.random.default_rng(seed); rows = []
    P = sol['power']; V = sol['vtan']; pos = sol['pos']
    rate_scale = 2.0e-3   # births / tick / W; tuned for visible brief streaks at model input scale
    for t in range(480):
        for i in range(4):
            if sol['force_contacts'][t, i] <= 0. or sol['slip'][t, i] < .35: continue
            rate = rate_scale * float(P[t, i])
            count = int(rng.poisson(min(rate, 24.)))
            for _ in range(count):
                life = rng.uniform(.045, .19)
                # World birth point is the measured force-weighted contact; only
                # a millimetre-scale spark cloud offset and upward bounce are added.
                p = pos[t, i].copy() + rng.normal(0, [.012, .012, 0.])
                p[2] = max(.004, float(pos[t, i, 2])) + abs(rng.normal(0, .006))
                vx, vy = V[t, i, 0], V[t, i, 1]
                # Backward tangential spray + upward bounce + stochastic spread.
                vel = np.array([-0.18*vx + rng.normal(0, .85), -0.18*vy + rng.normal(0, .85),
                                rng.uniform(.25, 1.75)])
                rows.append((t, i, sol['force_contacts'][t, i], p[0], p[1], p[2], vel[0], vel[1], vel[2], life, rng.uniform(.25, 1.)))
    return np.array(rows, dtype='f8').reshape(-1, 11)

def trails(t, rows):
    """Same ballistic point-streak law as Rebar, for world-space emitted rows."""
    if not len(rows): return np.empty((0, 3)), np.empty((0, 3)), np.empty(0)
    age = (t - rows[:, 0]) / 120.
    ix = (age >= 0) & (age < rows[:, 9]); b = rows[ix]
    if not len(b): return np.empty((0, 3)), np.empty((0, 3)), np.empty(0)
    age = age[ix, None]
    def at(dt):
        dt = np.asarray(dt).reshape(-1, 1)
        p = b[:, 3:6] + b[:, 6:9] * dt
        p[:, 2] = np.maximum(.003, p[:, 2] - 4.905 * (dt.ravel() ** 2))
        return p
    return at(age), at(np.maximum(age - .012, 0)), b[:, 10] * (1 - age.ravel() / b[:, 9]) ** 2

def summary(sol):
    s = load_states(); q = sol['q']; N = sol['N']; act = sol['active']
    out = dict(arm=sol['cfg'], mu=MU, seed=SEED,
               contact_ticks={f'c{i}': [int(x) for x in np.flatnonzero(act[:, i])] for i in range(4)},
               force_peak_N=[float(N[:, i].max()) for i in range(4)],
               elastic_recovery_peak_m=[float((sol['M'][:, i] - q[:, i]).max()) for i in range(4)] if sol['cfg']['recovery'] else [0.]*4,
               residual_m=[float(q[-1, i]) for i in range(4)],
               rebound_crown_m=[float(sol['g'][:, i].max()) for i in range(4)],
               rebound_crown_end_m=[float(x) for x in sol['g'][-1]],
               elasticity_gain_cfg=sol['cfg']['elastic_gain'], effective_gain_range=[float(sol['k_eff'].min()),float(sol['k_eff'].max())],
               power_peak_W=[float(sol['power'][:, i].max()) for i in range(4)],
               contact_source=sol['contact_source'], contact_rows=sol['contact_rows'], force_max_abs_diff_N=sol['force_max_abs_diff_N'], contact_z_range_m=sol['contact_z_range'],
               contact_checks=contact_checks(sol),
               power_sum_Wtick=float(sol['power'].sum()),
               contact_world_xy_range=[[float(sol['pos'][:, i, 0].min()),float(sol['pos'][:, i, 0].max())] for i in range(4)])
    return out
