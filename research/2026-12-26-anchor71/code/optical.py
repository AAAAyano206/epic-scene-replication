"""Direction-consistent camera clustering for photographic surface colour.

R59 ``project.sample`` gives, for each pixel, 14 camera candidates.  Feature
channel 17 is the local view-direction disagreement with the current camera
(0 is aligned), channel 16 is visibility, channel 15 is depth error, and
channel 19 is the distance from the frame border.  ``cost`` already combines
direction, camera rank and depth error.

Instead of averaging every view, this resolves one tight colour cluster: a
seed camera is chosen by reliability-weighted colour consensus, the three
best agreeing cameras around it become the cluster, and their colours are
averaged in linear RGB.  Squared cluster weights keep the best view dominant
so small details are not blurred; a soft luminance-outlier penalty prevents
bright, view-dependent glints from gathering a majority.  ``trust`` reports
cluster strength, effective member count and colour agreement.  The result is
never blended with ``prior``: the prior is used only when no candidate is
valid.  Part protection stays upstream, so ``part`` is intentionally unused.
"""
import torch as t

_CLUSTER = 3
_SIGMA = 0.075
_LUMA = (0.2126, 0.7152, 0.0722)


def _linear(x):
    x = x.clamp(0.0, 1.0)
    return t.where(x < 0.04045, x / 12.92, ((x + 0.055) / 1.055).pow(2.4))


def _srgb(x):
    x = x.clamp_min(0.0)
    return t.where(x < 0.0031308, x * 12.92, x.pow(1.0 / 2.4) * 1.055 - 0.055).clamp(0.0, 1.0)


def resolve(feat, col, cost, valid, prior, part):
    """Return ``(rgb [N,3] sRGB, trust [N,1])`` for one pixel batch."""
    n, m = col.shape[:2]
    if m == 0:
        return prior, t.zeros((n, 1), dtype=col.dtype, device=col.device)

    valid = valid.bool() & t.isfinite(col).all(-1) & t.isfinite(cost)
    valid = valid & t.isfinite(feat[..., 15:20]).all(-1)
    col = t.nan_to_num(col.clamp(0.0, 1.0), nan=0.0)
    cost = t.nan_to_num(cost, nan=1e4, posinf=1e4, neginf=0.0).clamp_min(0.0)
    f = t.nan_to_num(feat[..., 15:20], nan=0.0, posinf=1e4, neginf=0.0)
    occ, direction, edge = f[..., 1].clamp(0.0, 1.0), f[..., 2].clamp_min(0.0), f[..., 4].clamp_min(0.0)

    # Lower-median luminance is a local diffuse reference.  A camera much
    # brighter than that is likely a view-dependent reflection; this only
    # down-weights its vote, never overwrites a genuinely consistent cluster.
    luma = col @ col.new_tensor(_LUMA)
    srt = luma.masked_fill(~valid, float("inf")).sort(dim=-1).values
    cnt = valid.sum(-1).clamp_min(1)
    med = srt.gather(1, ((cnt - 1) // 2).view(-1, 1)).view(-1).nan_to_num(posinf=0.0)
    ratio = (luma + 0.02) / (med[:, None] + 0.02)
    sparkle = (ratio - 1.6).clamp(0.0, 2.5)

    # Log reliability: geometric cost, explicit local direction agreement,
    # frame margin and visibility are all soft; no hard camera cutoff.
    lw = -0.55 * cost - 0.45 * direction - 0.25 * edge
    lw = lw + (0.5 + 0.5 * occ).log() - sparkle
    lw = lw.masked_fill(~valid, float("-inf"))
    mx = lw.amax(dim=1, keepdim=True)
    finite = t.isfinite(mx)
    mx0 = t.where(finite, mx, t.zeros_like(mx))
    w = t.exp(lw - mx0)
    q_abs = t.where(finite, t.exp(mx0), t.zeros_like(mx0))

    # Pairwise sRGB affinity (perceptual threshold) and a direction-weighted
    # camera consensus vote.  Only candidates close to the seed join a cluster.
    sq = (col * col).sum(-1)
    d2 = (sq[:, :, None] + sq[:, None, :] - 2.0 * (col @ col.transpose(1, 2))).clamp_min(0.0)
    aff = t.exp(-d2 / (2.0 * _SIGMA * _SIGMA))
    seed = (aff * w[:, :, None]).sum(-1).argmax(dim=1)
    row = aff.gather(1, seed.view(-1, 1, 1).expand(-1, 1, m)).squeeze(1)
    vals, idx = (w * row).topk(min(_CLUSTER, m), dim=1)
    denom = vals.sum(1, keepdim=True)

    # Sharpened weights inside the small cluster: the best view leads, while
    # two agreeing neighbours still reduce sensor noise.  Average in linear.
    alpha = vals / denom.clamp_min(1e-20)
    alpha = alpha * alpha
    alpha = alpha / alpha.sum(1, keepdim=True).clamp_min(1e-20)
    chosen = _linear(col).gather(1, idx.unsqueeze(-1).expand(-1, -1, 3))
    rgb = _srgb((chosen * alpha.unsqueeze(-1)).sum(1))

    # Trust: absolute reliability mass of the cluster, its effective number of
    # members and the affinity of its members to the seed.
    agree = (vals * row.gather(1, idx)).sum(1) / denom.squeeze(1).clamp_min(1e-20)
    n_eff = denom.squeeze(1).pow(2) / (vals * vals).sum(1).clamp_min(1e-20)
    mass = (vals * q_abs).sum(1)
    trust = (1.0 - t.exp(-0.9 * n_eff)) * (1.0 - t.exp(-1.4 * mass)) * agree.clamp(0.0, 1.0)
    trust = t.where(finite.squeeze(1), trust.clamp(0.0, 1.0), t.zeros_like(trust))
    out = t.where(valid.any(1, keepdim=True), rgb, prior)
    return out, trust.unsqueeze(1)
