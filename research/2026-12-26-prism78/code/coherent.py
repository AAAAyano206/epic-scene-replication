"""Coherent per-part source selection for projected photo candidates.

Inputs follow the candidate layout of the projection sampler:
  feat[N,14,20]  candidate descriptor: colour (0:3), colour minus valid mean
                 (3:6), colour minus base (6:9), part prior (9:15), depth
                 error (15), occupancy (16), view deviation (17), rank (18),
                 frame-edge proximity (19)
  col[N,14,3]    candidate colours in sRGB
  cost[N,14]     candidate projection cost, lower is better
  valid[N,14]    usable candidate mask
  prior[N,3]     protected target colour for low-confidence fallback
  part[N,6]      per-pixel class probabilities
  xy[N,2]        target pixel coordinate (x, y)

The foreground is solved together.  A per-part camera preference and a unary
source score are refined with mean-field updates on the four-neighbour pixel
graph.  Edge weights follow part agreement, so camera labels stay coherent
inside real parts and can switch at part boundaries.  Colours themselves are
never filtered: only the discrete source label is regularised.
"""

import torch
from torch.nn import functional as F

_NEG = -1.0e4


def _edges_from_xy(xy, part, device):
    """Build directed four-neighbour edges with part-agreement weights."""
    n = xy.shape[0]
    x = torch.round(xy[:, 0].float()).long()
    y = torch.round(xy[:, 1].float()).long()
    x = x - x.min()
    y = y - y.min()
    width = int(x.max()) + 1
    height = int(y.max()) + 1

    empty_i = torch.empty(0, dtype=torch.long, device=device)
    empty_f = torch.empty(0, dtype=torch.float32, device=device)
    if width <= 0 or height <= 0 or width * height > 8_000_000:
        return empty_i, empty_i, empty_f

    flat = torch.full((width * height,), -1, dtype=torch.long, device=device)
    flat[y * width + x] = torch.arange(n, device=device)
    grid = flat.view(height, width)

    heads, tails = [], []
    if width > 1:
        a = grid[:, :-1]
        b = grid[:, 1:]
        ok = (a >= 0) & (b >= 0)
        heads.append(a[ok])
        tails.append(b[ok])
    if height > 1:
        a = grid[:-1, :]
        b = grid[1:, :]
        ok = (a >= 0) & (b >= 0)
        heads.append(a[ok])
        tails.append(b[ok])
    if not heads:
        return empty_i, empty_i, empty_f

    a = torch.cat(heads)
    b = torch.cat(tails)
    if a.numel() == 0:
        return empty_i, empty_i, empty_f

    src = torch.cat((a, b))
    dst = torch.cat((b, a))
    sim = (part[src] * part[dst]).sum(-1).clamp(0.0, 1.0)
    weight = sim.square()
    keep = weight > 1.0e-4
    return src[keep], dst[keep], weight[keep].float()


def choose(feat, col, cost, valid, prior, part, xy):
    """Return (rgb, confidence) with shapes [N,3] and [N,1].

    A shared camera label is selected for each local run of the same part.
    Where the label evidence, neighbourhood agreement or valid support is
    weak, rgb falls back toward the protected prior and confidence stays low.
    """
    n, k = cost.shape
    if n == 0:
        return col.new_zeros((0, 3)), cost.new_zeros((0, 1))

    device = cost.device
    colf = torch.nan_to_num(col.float(), nan=0.5, posinf=1.0, neginf=0.0).clamp(0.0, 1.0)
    priorf = torch.nan_to_num(prior.float(), nan=0.5, posinf=1.0, neginf=0.0).clamp(0.0, 1.0)
    f = torch.nan_to_num(feat.float(), nan=0.0, posinf=5.0, neginf=-5.0)
    cst = torch.nan_to_num(cost.float(), nan=50.0, posinf=50.0, neginf=50.0).clamp(0.0, 80.0)

    ok = valid.bool() & torch.isfinite(col).all(-1) & torch.isfinite(cost)

    p = torch.nan_to_num(part.float(), nan=0.0, posinf=1.0, neginf=0.0).clamp_min(0.0)
    psum = p.sum(-1, keepdim=True)
    p = torch.where(psum > 1.0e-6, p / psum.clamp_min(1.0e-6),
                    torch.full_like(p, 1.0 / p.shape[-1]))

    err = f[..., 15].clamp(0.0, 2.0)
    occ = f[..., 16].clamp(0.0, 1.0)
    view = f[..., 17].clamp(0.0, 20.0)
    rank = f[..., 18].clamp(0.0, 1.0)
    edge = f[..., 19].clamp(0.0, 2.5)

    # Reliable cameras are those that give good, valid, dense support to a part.
    q = torch.exp(-0.55 * cst - 2.5 * err - 2.5 * rank) * ok.float()
    mass = p.t() @ q
    mass = mass / mass.amax(dim=1, keepdim=True).clamp_min(1.0e-6)
    mass = mass.clamp_min(0.02)
    support = p.sum(dim=0)
    shrink = (support / (support + 20.0)).view(-1, 1)
    log_pref = shrink * torch.log(mass)
    pref_term = p @ log_pref
    # A single part-level anchor resolves near ties in favour of the camera
    # with the strongest dense support; local evidence can still override it.
    anchor = F.one_hot(mass.argmax(dim=1), num_classes=k).to(torch.float32)
    anchor_term = p @ anchor

    unary = (
        -0.95 * cst
        - 1.50 * err
        - 0.50 * (1.0 - occ)
        - 0.12 * view
        - 0.35 * edge
        + 2.60 * pref_term
        + 1.40 * anchor_term
        - 0.40 * f[..., 3:6].abs().mean(-1).clamp(0.0, 0.5)
        - 0.30 * (colf - priorf[:, None, :]).abs().mean(-1).clamp(0.0, 1.0)
    )
    unary = unary.masked_fill(~ok, _NEG)

    src, dst, weight = _edges_from_xy(xy, p, device)
    count = torch.zeros(n, dtype=torch.float32, device=device)
    if src.numel() > 0:
        count.index_add_(0, dst, torch.ones_like(weight))

    def neighbour_mean(values):
        out = torch.zeros_like(values)
        if src.numel() > 0:
            out.index_add_(0, dst, values[src] * weight[:, None])
            out = out / count.clamp_min(1.0)[:, None]
        return out

    beta = 2.6
    logits = unary
    if src.numel() > 0:
        for _ in range(6):
            q = torch.softmax(0.90 * logits, dim=-1)
            logits = unary + beta * neighbour_mean(q)

    labels = logits.argmax(dim=-1)
    if src.numel() > 0:
        for _ in range(2):
            onehot = F.one_hot(labels, num_classes=k).to(logits.dtype)
            new_logits = unary + beta * neighbour_mean(onehot)
            new_labels = new_logits.argmax(dim=-1)
            changed = not torch.equal(new_labels, labels)
            labels, logits = new_labels, new_logits
            if not changed:
                break
        onehot = F.one_hot(labels, num_classes=k).to(logits.dtype)
        logits = unary + beta * neighbour_mean(onehot)

    has = ok.any(dim=-1)
    labels = torch.where(has, labels, torch.zeros_like(labels))
    chosen = colf.gather(1, labels[:, None, None].expand(n, 1, 3)).squeeze(1)

    chosen_cost = cst.gather(1, labels[:, None]).squeeze(1)
    top = logits.topk(2, dim=-1).values
    margin = (top[:, 0] - top[:, 1]).clamp_min(0.0)
    margin_term = 1.0 - torch.exp(-margin / 2.0)
    onehot = F.one_hot(labels, num_classes=k).to(logits.dtype)
    coh = neighbour_mean(onehot).gather(1, labels[:, None]).squeeze(1)
    coh = torch.where(count > 0, coh, torch.full_like(coh, 0.5)).clamp(0.0, 1.0)
    part_conf = p.max(dim=1).values

    confidence = (
        (ok.sum(dim=1).float() / 4.0).clamp(0.0, 1.0)
        * torch.exp(-0.08 * chosen_cost.clamp(0.0, 60.0))
        * (0.25 + 0.75 * margin_term)
        * (0.40 + 0.60 * coh)
        * (0.75 + 0.25 * part_conf)
    )
    confidence = (confidence * has.float()).clamp(0.0, 1.0)

    # Smooth low-confidence fallback to the protected prior.
    gate = ((confidence - 0.12) / 0.25).clamp(0.0, 1.0)
    gate = gate * gate * (3.0 - 2.0 * gate)
    rgb = priorf + gate[:, None] * (chosen - priorf)
    rgb = torch.where(has[:, None], rgb, priorf).clamp(0.0, 1.0)

    out_dtype = col.dtype if col.is_floating_point() else torch.float32
    return rgb.to(out_dtype), confidence[:, None].to(out_dtype)
