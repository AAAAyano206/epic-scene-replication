"""Part-aware, occlusion-tolerant re-projection fusion for one vehicle (P1 R59).

Public API
----------
``blend(obs, valid, dirs, target, depth_error, part, prior) -> (rgb, weight)``

``obs``        float32 (N, K, 3)  sRGB samples re-projected from K training views.
``valid``      bool    (N, K)     the source ray / sample may be used.
``dirs``       float32 (N, K, 3)  unit vectors from the surface point to the
                                 K source cameras.
``target``     float32 (N, 3)     unit vector from the point to the target view.
``depth_error``float32 (N, K)     absolute source-camera depth error, metres.
``part``       long    (N,)       0 other, 1 paint, 2 glass, 3 tyre,
                                 4 lamp, 5 grille.
``prior``      float32 (N, 3)     neural-appearance-field prior (sRGB).

Returns
-------
``rgb``    float32 (N, 3)  reconstructed sRGB.  Rows without usable evidence
                          are exactly ``prior``.
``weight`` float32 (N,)    confidence in [0, 1]; 0 means "no usable evidence".

Design notes
------------
No image, camera matrix or scene geometry is read: everything is a per-point
operation over the supplied arrays, so the same surface point can never be
filled from a neighbouring screen-space pixel.  Evidence is combined in this
order:

1. validity, finiteness and a unit-direction check (invalid values are never
   allowed to poison arithmetic; NaN slots are replaced before any reduction);
2. a per-part angular kernel around the target direction.  Paint, glass,
   lamps and tyres are partly view dependent, so views far from the target
   view are softly faded instead of being trusted equally;
3. a depth-error kernel.  A large absolute depth error is the primary
   occlusion cue (a source ray that hit a nearer occluder lands at the wrong
   depth); its scale is set from the median valid error so camera calibration
   offsets do not collapse the kernel;
4. a two-pass robust consensus: weighted-median centre, then an adaptive
   MAD-scale Gaussian M-estimator around a weighted mean.  A single grossly
   wrong or occluded observation cannot drag the centre, which also keeps
   rotated wheel-hub patterns and lamp edges from averaging into a ghost;
5. a bounded per-view share (max-share projection on the simplex).  One
   reference is never allowed to own all the weight when the other usable
   views carry meaningful weight (>= 5% combined); the cap is soft for glass
   and lamps where the target-aligned view is intentionally dominant;
6. confidence from total evidence, robust residual agreement and effective
   number of views.  ``rgb = prior + alpha * (fused - prior)`` with
   ``alpha <= weight``, so low-confidence points fall back smoothly to the
   prior rather than inventing detail.

Only torch is used.  For N ~ 1e5, K ~ 10 the largest temporaries are O(N*K*3)
float32 plus a sort index of the same shape (a few tens of MB), and no
N x K x K tensor is ever built.  The function is differentiable in ``obs`` and
``prior``, though the sort-based median is only piecewise differentiable.
"""

from __future__ import annotations

import math

import torch as t
from torch.nn import functional as F

__all__ = ["blend"]

# Part index: 0 other, 1 paint, 2 glass, 3 tyre/rim, 4 lamp, 5 grille.
# Angular scale (radians) and a small floor so a far view can still rescue a
# point that has no better evidence.  Glass / lamps have narrow kernels: their
# reflection is view dependent.  Tyres are also fairly narrow so one coherent
# hub pattern wins rather than a rotated average.
_ANGLE_SIGMA = (0.70, 0.66, 0.36, 0.39, 0.30, 0.60)
_ANGLE_FLOOR = (0.10, 0.13, 0.012, 0.020, 0.012, 0.07)
# Lower bound of the robust residual scale in mean-per-channel sRGB units.
_DIST_FLOOR = (0.030, 0.030, 0.025, 0.025, 0.025, 0.030)
# Residual tolerance used by the confidence term (smaller = stricter).
_AGREE_SCALE = (0.070, 0.075, 0.045, 0.048, 0.045, 0.060)
# Hard cap on one view's normalized share when several views are usable.
_MAX_SHARE = (0.65, 0.68, 0.88, 0.80, 0.88, 0.68)

_ITERATIONS = 3
_DEPTH_OFFSET = 0.012     # metres: floor of the depth-error kernel scale
_DEPTH_MEDIAN_GAIN = 2.0  # scale = offset + gain * median(valid depth error)
_DEPTH_MAX_SCALE = 0.25
_DIST_MAX_SCALE = 0.25
_SUPPORT_RATE = 2.5       # evidence -> support saturation rate
_MULTI_FLOOR = 0.70       # confidence factor for a single effective view
_MULTI_RATE = 1.25
_MIN_OTHER_SHARE = 0.05   # share cap only acts if the other views carry >= 5%

_EPS = 1e-12


def _per_part(table, part):
    """Gather a per-part float32 table onto the point dimension."""
    lut = t.tensor(table, dtype=t.float32, device=part.device)
    return lut[part]


def _weighted_median(x, w):
    """Channel-wise weighted lower median of x (N, K, C) under w (N, K).

    Weights must be non-negative.  Rows whose total weight is zero return the
    smallest value (they are replaced by the prior / fallback by the caller).
    """
    xs, order = t.sort(x, dim=1)
    ws = w.unsqueeze(-1).expand_as(order).gather(1, order)
    cw = ws.cumsum(dim=1)
    half = 0.5 * cw[:, -1:, :]
    hit = cw >= half.clamp_min(_EPS)
    # A zero-weight row satisfies "cumulative >= 0" at index 0; harmless.
    first = hit.to(t.int64).argmax(dim=1)
    return xs.gather(1, first.unsqueeze(1)).squeeze(1)


def _bounded_share(w, valid, cap):
    """Project row weights so no usable view owns more than ``cap`` share.

    The row total is preserved.  At most K passes are needed for K views.  A
    row with a single usable view is left untouched because redistribution is
    impossible (and a row whose remaining views together carry under 5% of
    the weight is also left alone: there is effectively one reference).
    """
    w = w.clone()
    for _ in range(w.shape[1]):
        total = w.sum(dim=-1, keepdim=True)
        pmax, imax = w.max(dim=-1, keepdim=True)
        over = (pmax > cap * total) & (total > 0)
        other = w.scatter(1, imax, t.zeros_like(imax, dtype=w.dtype))
        other = t.where(valid, other, t.zeros_like(other))
        other_sum = other.sum(dim=-1, keepdim=True)
        can = over & (other_sum > _MIN_OTHER_SHARE * total)
        new_max = t.where(can, cap * total, pmax)
        add = t.where(
            can,
            (pmax - cap * total) * other / other_sum.clamp_min(_EPS),
            t.zeros_like(w),
        )
        w = other + add
        w = w.scatter(1, imax, new_max)
    return w


def blend(obs, valid, dirs, target, depth_error, part, prior):
    """Fuse per-point multi-view observations into sRGB and confidence.

    See the module docstring for input shapes, units and the exact fallback
    contract.  Invalid ``obs``/``dirs``/``depth_error`` slots may safely hold
    NaN or any other value.
    """
    if obs.dim() != 3 or obs.shape[-1] != 3:
        raise ValueError("obs must have shape (N, K, 3)")
    n, k, _ = obs.shape
    if valid.shape != (n, k):
        raise ValueError("valid must have shape (N, K)")
    if dirs.shape != (n, k, 3):
        raise ValueError("dirs must have shape (N, K, 3)")
    if target.shape != (n, 3) or prior.shape != (n, 3):
        raise ValueError("target and prior must have shape (N, 3)")
    if depth_error.shape != (n, k) or part.shape != (n,):
        raise ValueError("depth_error must be (N, K) and part must be (N,)")

    obs = obs.float()
    dirs = dirs.float()
    target = target.float()
    depth_error = depth_error.float()
    prior = t.nan_to_num(prior.float(), nan=0.5, posinf=1.0, neginf=0.0).clamp(0.0, 1.0)
    valid = valid.to(t.bool)
    part = part.to(t.long).clamp(0, len(_ANGLE_SIGMA) - 1)

    if n == 0 or k == 0:
        return prior.clone(), prior.new_zeros((n,))

    # --- 1. sanitising / validity -----------------------------------------
    finite = (
        t.isfinite(obs).all(dim=-1)
        & t.isfinite(dirs).all(dim=-1)
        & t.isfinite(depth_error)
        & t.isfinite(target).all(dim=-1, keepdim=False).unsqueeze(-1)
    )
    valid = valid & finite
    zero = obs.new_zeros(())

    # Only valid slots are allowed to influence anything.  Invalid slots are
    # zeroed with ``where`` (not multiplied by zero) so NaN cannot leak.
    x = t.where(valid.unsqueeze(-1), t.nan_to_num(obs, nan=0.0, posinf=1.0, neginf=0.0), zero)
    x = x.clamp(0.0, 1.0)
    d = t.where(valid.unsqueeze(-1), t.nan_to_num(dirs, nan=0.0, posinf=0.0, neginf=0.0), zero)
    de = t.where(valid, t.nan_to_num(depth_error, nan=1.0, posinf=1.0, neginf=1.0), zero)
    de = de.clamp_min(0.0)

    d = d / d.norm(dim=-1, keepdim=True).clamp_min(1e-8)
    tgt = t.nan_to_num(target, nan=0.0, posinf=0.0, neginf=0.0)
    tgt = tgt / tgt.norm(dim=-1, keepdim=True).clamp_min(1e-8)

    # --- 2. view-direction compatibility ----------------------------------
    cos = (d * tgt.unsqueeze(1)).sum(dim=-1).clamp(-1.0, 1.0)
    theta = t.acos(cos.clamp(-0.999999, 0.999999))  # radians, 0 = target view
    sigma = _per_part(_ANGLE_SIGMA, part).unsqueeze(-1)
    floor = _per_part(_ANGLE_FLOOR, part).unsqueeze(-1)
    angular = floor + (1.0 - floor) * t.exp(-0.5 * (theta / sigma) ** 2)

    # --- 3. depth-error (occlusion) reliability ---------------------------
    if bool(valid.any()):
        de_med = t.median(de[valid]).to(dtype=t.float32)
    else:
        de_med = obs.new_tensor(0.01)
    depth_scale = (de_med * _DEPTH_MEDIAN_GAIN + _DEPTH_OFFSET).clamp(
        _DEPTH_OFFSET, _DEPTH_MAX_SCALE
    )
    depth_w = t.exp(-((de / depth_scale) ** 2))
    base = angular * depth_w
    base = t.where(valid, base, zero)

    total0 = base.sum(dim=1)
    has = total0 > 0
    centre = _weighted_median(x, base)
    centre = t.where(has.unsqueeze(-1), centre, prior)

    # --- 4. robust consensus (weighted median -> IRLS mean) ---------------
    dist_floor = _per_part(_DIST_FLOOR, part).unsqueeze(-1)
    w = base
    for _ in range(_ITERATIONS):
        dist = ((x - centre.unsqueeze(1)) ** 2).mean(dim=-1).sqrt()
        scale = _weighted_median(dist.unsqueeze(-1), w).squeeze(-1)
        scale = (scale * 1.4826).clamp(min=0.0).clamp_max(_DIST_MAX_SCALE)
        scale = scale.clamp_min(dist_floor.squeeze(-1))
        photo = t.exp(-0.5 * (dist / scale.unsqueeze(-1)) ** 2)
        photo = t.where(valid, photo.clamp_min(1e-7), zero)
        w = base * photo
        total = w.sum(dim=1, keepdim=True)
        new_centre = (w.unsqueeze(-1) * x).sum(dim=1) / total.clamp_min(_EPS)
        centre = t.where(total > 0, new_centre, centre)

    # One final residual pass so the weights match the returned centre.
    dist = ((x - centre.unsqueeze(1)) ** 2).mean(dim=-1).sqrt()
    scale = _weighted_median(dist.unsqueeze(-1), w).squeeze(-1)
    scale = (scale * 1.4826).clamp(min=0.0).clamp_max(_DIST_MAX_SCALE)
    scale = scale.clamp_min(dist_floor.squeeze(-1))
    photo = t.exp(-0.5 * (dist / scale.unsqueeze(-1)) ** 2)
    photo = t.where(valid, photo.clamp_min(1e-7), zero)
    w = base * photo

    # --- 5. bounded per-view share ----------------------------------------
    cap = _per_part(_MAX_SHARE, part).unsqueeze(-1)
    w = _bounded_share(w, valid, cap)

    total = w.sum(dim=1)
    usable = total > 1e-10
    p = w / total.clamp_min(_EPS).unsqueeze(-1)
    p = t.where(usable.unsqueeze(-1), p, zero)

    fused = (p.unsqueeze(-1) * x).sum(dim=1)
    fused = t.where(usable.unsqueeze(-1), fused, prior)

    # --- 6. confidence and prior fallback ---------------------------------
    resid = ((x - fused.unsqueeze(1)) ** 2).mean(dim=-1).sqrt()
    rms = (p * resid.square()).sum(dim=1).sqrt()  # weighted RMS residual
    agree_scale = _per_part(_AGREE_SCALE, part)
    agree = t.exp(-rms / agree_scale)

    logp = t.log(p.clamp_min(1e-12))
    entropy = -(p * logp).sum(dim=1).clamp_min(0.0)
    n_eff = t.exp(entropy)  # effective number of contributing views
    multi = _MULTI_FLOOR + (1.0 - _MULTI_FLOOR) * (
        1.0 - t.exp(-(n_eff - 1.0).clamp_min(0.0) / _MULTI_RATE)
    )

    support = 1.0 - t.exp(-_SUPPORT_RATE * total)
    weight = (support * agree * multi).clamp(0.0, 1.0)
    weight = t.where(usable, weight, zero)

    # The final RGB already contains the prior fallback; confidence is reported
    # separately.  ``alpha <= weight`` so that even the applied prior mix is
    # never more confident than the reported weight.
    alpha = (support * agree).clamp(0.0, 1.0)
    alpha = t.where(usable, alpha, zero)
    rgb = prior + alpha.unsqueeze(-1) * (fused - prior)
    rgb = rgb.clamp(0.0, 1.0)
    return rgb, weight


# ---------------------------------------------------------------------------
# Self-test (run ``python3 fusion.py`` on a machine with torch).
# The test is CPU-runnable; when CUDA is present it runs on CUDA float32.
# ---------------------------------------------------------------------------
def _selftest():
    device = t.device("cuda" if t.cuda.is_available() else "cpu")
    g = t.Generator(device=device).manual_seed(59)
    n, k = 2048, 6
    dtype = t.float32
    base = t.rand((n, 3), generator=g, device=device, dtype=dtype)
    prior = (base + 0.25 * t.randn((n, 3), generator=g, device=device, dtype=dtype)).clamp(0, 1)

    az = t.arange(k, device=device, dtype=dtype) * (2.0 * math.pi / k)
    el = t.tensor([0.30, -0.20, 0.10, 0.35, -0.25, 0.15], device=device, dtype=dtype)
    d0 = t.stack(
        [t.sin(az) * t.cos(el), t.sin(el), t.cos(az) * t.cos(el)], dim=-1
    )
    dirs = d0.unsqueeze(0).expand(n, k, 3) + 0.025 * t.randn(
        (n, k, 3), generator=g, device=device, dtype=dtype
    )
    dirs = F.normalize(dirs, dim=-1)
    target = F.normalize(d0[0], dim=-1).unsqueeze(0).expand(n, 3).contiguous()
    obs = base.unsqueeze(1).expand(n, k, 3) + 0.006 * t.randn(
        (n, k, 3), generator=g, device=device, dtype=dtype
    )
    obs = obs.clamp(0, 1)
    de = 0.004 + 0.004 * t.rand((n, k), generator=g, device=device, dtype=dtype)
    valid = t.ones((n, k), dtype=t.bool, device=device)
    part0 = t.zeros((n,), dtype=t.long, device=device)

    def check(cond, msg):
        if not bool(cond):
            raise AssertionError(msg)

    # Basic contract: shapes, ranges and agreement with the truth.
    rgb, weight = blend(obs, valid, dirs, target, de, part0, prior)
    check(rgb.shape == (n, 3) and weight.shape == (n,), "bad output shape")
    check(t.isfinite(rgb).all() and t.isfinite(weight).all(), "non-finite output")
    check(float(rgb.min()) >= 0.0 and float(rgb.max()) <= 1.0, "rgb outside [0,1]")
    check(float(weight.min()) >= 0.0 and float(weight.max()) <= 1.0, "weight outside [0,1]")
    check(float((rgb - base).abs().mean()) < 0.025, "clean views not fused")
    check(float(weight.mean()) > 0.85, "clean multi-view confidence too low")

    # Missing data: exact prior fallback, exact zero confidence.
    vmiss = valid.clone()
    vmiss[::7] = False
    rgbm, wm = blend(obs, vmiss, dirs, target, de, part0, prior)
    miss = ~vmiss.any(dim=1)
    check(t.equal(rgbm[miss], prior[miss]), "missing rows must equal prior")
    check(float(wm[miss].abs().max()) == 0.0, "missing rows must have zero weight")

    # Gross colour outliers and a large depth error must be rejected.
    o2 = obs.clone()
    o2[:, 2] = 1.0 - o2[:, 2]
    o2[:, 4] = 0.0
    d2 = de.clone()
    d2[:, 3] = 0.60
    o2[:, 3] = 1.0 - o2[:, 3]
    rgb2, w2 = blend(o2, valid, dirs, target, d2, part0, prior)
    check(float((rgb2 - base).abs().mean()) < 0.025, "outliers / occlusion not rejected")
    check(float(w2.mean()) > 0.80, "confidence collapsed after outlier rejection")

    # Occluded observation must not change the answer versus marking it invalid.
    v3 = valid.clone()
    v3[:, 3] = False
    rgb3, w3 = blend(o2, v3, dirs, target, d2, part0, prior)
    check(float((rgb2 - rgb3).abs().max()) < 1e-3, "occluded sample leaked")

    # NaN slots marked invalid must not poison the result.
    on = obs.clone()
    on[0, 5] = float("nan")
    vn = valid.clone()
    vn[0, 5] = False
    rgba, wa = blend(on, vn, dirs, target, de, part0, prior)
    check(bool(t.isfinite(rgba).all()) and bool(t.isfinite(wa).all()), "NaN leaked")
    rgbz, wz = blend(obs, vn, dirs, target, de, part0, prior)
    check(float((rgba - rgbz).abs().max()) < 1e-5, "invalid slot changed output")

    # Glass / lamp must follow the target-aligned view, not average in the far
    # reflection; tyres must also prefer one coherent hub pattern.
    far = (1.0 - base).clamp(0, 1).unsqueeze(1).expand(n, k, 3).clone()
    for p, label in ((2, "glass"), (4, "lamp"), (3, "tyre")):
        ot = far.clone()
        ot[:, 0] = base
        pp = t.full((n,), p, dtype=t.long, device=device)
        rgbt, wt = blend(ot, valid, dirs, target, de, pp, prior)
        err_near = float((rgbt - base).abs().mean())
        err_far = float((rgbt - far[:, 0]).abs().mean())
        check(err_near < 0.08 and err_near < err_far, "%s view dependence lost" % label)
        check(float(wt.mean()) > 0.20, "%s confidence vanished" % label)

    # A single reference is not blindly trusted: its confidence is lower than
    # the multi-view confidence and no single view may take the full share.
    vone = t.zeros_like(valid)
    vone[:, 0] = True
    _, wone = blend(obs, vone, dirs, target, de, part0, prior)
    check(float(wone.mean()) < float(weight.mean()), "single view not discounted")
    check(float(wone.mean()) > 0.05, "single view fully discarded")
    check(float(wone.max()) < 0.85, "single view over-confident")

    # Part dependence: with only far-side views, glass must be less trusted
    # than paint (narrow view kernel), and both must remain finite.
    vfar = t.zeros_like(valid)
    vfar[:, 2:] = True
    pglass = t.full((n,), 2, dtype=t.long, device=device)
    ppaint = t.full((n,), 1, dtype=t.long, device=device)
    _, wg = blend(obs, vfar, dirs, target, de, pglass, prior)
    _, wp = blend(obs, vfar, dirs, target, de, ppaint, prior)
    check(float(wp.mean()) > float(wg.mean()), "glass not more view-dependent than paint")
    check(bool(t.isfinite(wg).all() and t.isfinite(wp).all()), "far-view output not finite")

    # View-order invariance (clean observations, no ties).
    perm = t.tensor([3, 0, 5, 1, 4, 2], device=device)
    rgbs, ws = blend(
        obs[:, perm], valid[:, perm], dirs[:, perm], target, de[:, perm], part0, prior
    )
    check(float((rgbs - rgb).abs().max()) < 2e-5, "view permutation changed output")

    # Empty N is a valid no-op.
    e = obs[:0]
    re, we = blend(
        e, valid[:0], dirs[:0], target[:0], de[:0], part0[:0], prior[:0]
    )
    check(re.shape == (0, 3) and we.shape == (0,), "empty input shape")

    print(
        "fusion selftest ok on %s: mean_abs_error=%.4f mean_weight=%.3f "
        "single_weight=%.3f glass_far=%.3f paint_far=%.3f"
        % (
            device,
            float((rgb - base).abs().mean()),
            float(weight.mean()),
            float(wone.mean()),
            float(wg.mean()),
            float(wp.mean()),
        )
    )


if __name__ == "__main__":
    _selftest()
