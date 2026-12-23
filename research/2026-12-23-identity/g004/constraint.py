"""G47 g001 - Instance-Exclusive Contrastive Guidance (IECG) inside H3 denoising.

Drop-in replacement for worker/constraint.py. Keeps the G46 capture(stage) /
constrain(target, velocity, sigma, step, count) entry points and guide,
pressure, camera, encoded, frames log events, and adds an identity event per
step. No pixel-space or RGB post-processing: all pressure is a gradient on the
model's own estimated clean video latent inside the denoising loop.

IECG v1, per step:
  * per latent frame, unit-normalised features of the reference rows become
    three prototypes from the explicit visible owner atlas: police car,
    vault, and (only for calibration) background;
  * on the model's predicted clean latent x0_hat = target + sigma*velocity
    (NOT the residual ref - x0_hat: the residual is not a prediction) the two
    owned populations are pulled to their own prototype and pushed
    from the other prototype by a binary contrastive cross-entropy; cells are
    exclusively owned by the z-buffer render, never both;
  * background cells have no class label. They receive a one-sided hinge only
    when their similarity to a hero prototype exceeds that frame's own 90th
    percentile reference-background similarity + margin. This is the
    background-exclusion term that targets ghost copies of the hero objects;
  * beyond prototypes, two object-level spatial terms use the explicit
    per-frame geometry: (a) the class-evidence map relu^{soft}(sim - bg margin)
    must align (cosine) with that frame's observed soft owner silhouette, so a
    car-like feature outside the car silhouette or a vault-like patch away
    from the vault is penalised per frame; (b) the evidence map's per-frame
    centroid and spread and its frame-to-frame centroid displacement must
    match the observed visible-coverage centroid trajectory (first and second
    spatial moments in normalised grid coordinates). This is what keeps the
    two objects spatially localised and moving along their own track instead
    of letting the whole video collapse onto two global prototypes;
  * the gradient of the loss with respect to x0_hat is followed downhill:
    x0_hat <- x0_hat - eta' * g, which by x0_hat = target + sigma*velocity
    means velocity <- velocity - eta' * g / sigma. The step is trust-region
    capped (never amplified when the gradient is tiny) and verified on the
    predicted clean latent; a step that does not lower the clean loss is
    backtracked and, failing that, not applied. Nothing is pasted or replayed.

Depth note: instance.npz stores only z-buffered visible depth quantised by the
renderer (65/255 m per code) and a separate validity mask; hidden geometry is
unknown. Guidance uses the visible owner masks that produced that z-buffer;
it does not treat owner=0/background or invisible pixels as measured depth.
"""
from __future__ import annotations

import hashlib
import json
import math
import os
from pathlib import Path

import numpy as np
import torch
import torch.nn.functional as F

HOME = Path(__file__).resolve().parent.parent
DEVICE = int(os.environ["GUIDE_DEVICE"])
control = None

ALGORITHM = "lag-v4-lsra"
LATENT_CHANNELS = 96
TAU = 8.0                 # contrastive logit scale
BG_WEIGHT = 0.75          # weight of the background-exclusion hinge
BG_QUANTILE = 0.90        # per-frame reference-background quantile
BG_DELTA = 0.03           # similarity margin above that quantile
ETA_MAX = 0.06            # g003: restored to g001 strength to isolate the new mechanism
ETA_SCHEDULE = (0.25, 0.40, 0.55, 0.70, 0.85, 0.95, 1.00,
                1.00, 0.90, 0.80, 0.65, 0.50, 0.35, 0.20)
STEPS = 14
EPS = 1e-8
# Object-level spatial/trajectory terms beyond class prototypes.
SIL_WEIGHT = 0.50          # 1 - cosine(evidence map, observed soft silhouette)
MOMENT_WEIGHT = 2.00       # centroid + spread error (normalised grid units)
TRAJ_WEIGHT = 1.00         # frame-to-frame centroid displacement error
ANCHOR_WEIGHT = 5.00       # g003 LRAG: dense per-cell local reference anchors
LATENT_ANCHOR_BETA = 0.35  # g004 LSRA: explicit latent pull toward reference on owner cells
A_REF = 1.0                # placeholder constant
EVID_GAIN = 12.0           # softplus sharpness for evidence above bg margin
# Gradient RMS for a mean-over-cells clean loss is tiny (e.g. 1e-5), so the
# step direction is RMS-normalised; its size is damped by how much loss is
# still left, which keeps already-matched predictions from being pushed (no
# normalisation can amplify a vanishing residual into a full step).
LOSS_REF = 1.20            # clean loss at which the full eta step is used
BACKTRACK = 3              # at most 3 halvings if the clean loss does not drop
MOMENT_EPS = 1e-3


def emit(file, **info):
    with file.open("a") as fp:
        print(json.dumps(info), file=fp, flush=True)


def _unit(x):
    """Center the feature axis and L2-normalise; returns (..., 96)."""
    x = x - x.mean(dim=-1, keepdim=True)
    return x / x.norm(dim=-1, keepdim=True).clamp_min(EPS)


def _fill_invalid_frames(p, valid):
    """Give a frame without enough cells the nearest valid frame's prototype."""
    p = p.clone()
    valid = valid.bool()
    if not bool(valid.any()):
        raise RuntimeError("IECG: an instance has no owned latent cell in any frame")
    idx = torch.nonzero(valid, as_tuple=False).flatten()
    for tt in range(p.shape[0]):
        if not bool(valid[tt]):
            j = int(idx[(idx - tt).abs().argmin()])
            p[tt] = p[j]
    return p


def _temporal(p):
    """3-tap temporal smoothing of prototypes, edges held."""
    prev = torch.cat([p[:1], p[:-1]], 0)
    nxt = torch.cat([p[1:], p[-1:]], 0)
    return _unit(0.25 * prev + 0.50 * p + 0.25 * nxt)


def _sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _install_control(rows, t, h, w, log, spec, atlas_path: Path, instance_sha: str):
    """Load the explicit instance atlas and build coarse visible owner fields."""
    global control
    with np.load(atlas_path, allow_pickle=False) as data:
        inst = {k: data[k].copy() for k in data.files}
    need = ("owner", "car_cov", "vault_cov", "depth_valid", "in_frame",
            "frame_area_px", "frame_front", "wheel_visible", "track_ids",
            "track_names", "track_vis", "meta_json")
    missing = [k for k in need if k not in inst]
    if missing:
        raise RuntimeError(f"IECG: instance atlas missing keys {missing}")
    owner = inst["owner"]
    car_cov = inst["car_cov"]
    vault_cov = inst["vault_cov"]
    if owner.ndim != 3 or owner.shape[1:] != (256, 448) or car_cov.shape != owner.shape or vault_cov.shape != owner.shape:
        raise RuntimeError(f"IECG: bad atlas shapes owner={owner.shape} car={car_cov.shape} vault={vault_cov.shape}")
    nf = int(spec["frames"])
    if not (1 <= nf <= owner.shape[0]):
        raise RuntimeError(f"IECG: spec frames={nf} incompatible with atlas frames={owner.shape[0]}")
    if int(t) * int(h) * int(w) * LATENT_CHANNELS != rows.numel():
        raise RuntimeError(f"IECG: rows shape {tuple(rows.shape)} != t*h*w*96 for {(t, h, w)}")
    meta = json.loads(str(inst["meta_json"].item()))

    car_f = torch.from_numpy(car_cov[:nf].astype(np.float32) / 255.0)[None, None]
    vault_f = torch.from_numpy(vault_cov[:nf].astype(np.float32) / 255.0)[None, None]
    wc = F.adaptive_avg_pool3d(car_f, (t, h, w))[0, 0]
    wv = F.adaptive_avg_pool3d(vault_f, (t, h, w))[0, 0]
    inf = torch.from_numpy(inst["in_frame"].astype(np.float32))[None, None]
    inf_c = F.adaptive_avg_pool2d(inf, (h, w))[0, 0].expand(t, h, w).clone()

    # Hard exclusive owners at latent-cell resolution: a cell is owned only
    # by the class with strictly larger soft coverage; boundary cells where
    # both classes peek in past the 0.25 threshold are left unowned (neither
    # foreground CE nor background hinge), never claimed by both.
    car_dom = (wc >= 0.25) & (wc > wv + 1e-6)
    vault_dom = (wv >= 0.25) & (wv > wc + 1e-6)
    overlap = int((car_dom & vault_dom).sum())
    if overlap != 0:
        raise RuntimeError("IECG: non-exclusive latent ownership")
    bg_hard = (wc + wv < 0.05) & (inf_c > 0.5)
    bg_w = inf_c * (1.0 - wc - wv).clamp(0.0, 1.0) * bg_hard.float()
    active = car_dom | vault_dom | bg_hard
    if int(car_dom.sum()) == 0 or int(vault_dom.sum()) == 0:
        raise RuntimeError("IECG: an instance owns no latent cell at this resolution")
    if int(bg_hard.sum()) == 0:
        raise RuntimeError("IECG: no background cells at this resolution")

    real = min(96, int(inst["frame_front"].shape[0]))
    ff = inst["frame_front"][:real]
    front_counts = [int((ff == k).sum()) for k in (1, 2, 0)]
    xs = (torch.arange(w, dtype=torch.float32) + 0.5) / w
    ys = (torch.arange(h, dtype=torch.float32) + 0.5) / h

    def _obs_moments(wk):
        mass = wk.sum((1, 2)).clamp_min(EPS)
        mux = (wk * xs[None, None, :]).sum((1, 2)) / mass
        muy = (wk * ys[None, :, None]).sum((1, 2)) / mass
        vx = (wk * (xs[None, None, :] - mux[:, None, None]).square()).sum((1, 2)) / mass
        vy = (wk * (ys[None, :, None] - muy[:, None, None]).square()).sum((1, 2)) / mass
        return {"mux": mux, "muy": muy, "sdx": (vx + MOMENT_EPS).sqrt(), "sdy": (vy + MOMENT_EPS).sqrt()}

    state = {
        "rows": rows, "t": int(t), "h": int(h), "w": int(w), "log": Path(log),
        "spec": dict(spec), "meta": meta, "atlas_sha256": instance_sha,
        "wc": wc, "wv": wv, "in_frame_c": inf_c,
        "car_dom": car_dom.float(), "vault_dom": vault_dom.float(),
        "bg_hard": bg_hard.float(), "bg_w": bg_w, "active": active.float(),
        "owner_overlap_cells": overlap,
        "car_cells": int(car_dom.sum()), "vault_cells": int(vault_dom.sum()), "bg_cells": int(bg_hard.sum()),
        "track_ids": inst["track_ids"].astype(int).tolist(),
        "track_names": [str(x) for x in inst["track_names"].tolist()],
        "track_vis_frac": [float(x) for x in inst["track_vis"][:real].astype(np.float32).mean(axis=0)],
        "front_counts_car_vault_unknown": front_counts,
        "front_rule": meta.get("front_rule"),
        "wheel_visible_frame_counts": inst["wheel_visible"][:real].sum(axis=0).astype(int).tolist(),
        "obs": {"car": _obs_moments(wc), "vault": _obs_moments(wv)},
        "cache": None,
    }
    # capture() runs under torch.inference_mode(); tensors born there may not
    # be saved for backward later. Clone them outside inference mode so the
    # autograd in constrain() sees ordinary tensors even in production.
    with torch.inference_mode(False), torch.no_grad():
        for key in ("wc", "wv", "in_frame_c", "car_dom", "vault_dom", "bg_hard", "bg_w", "active"):
            state[key] = state[key].clone()
        for name in ("car", "vault"):
            state["obs"][name] = {n: v.clone() for n, v in state["obs"][name].items()}
    control = state
    return state


@torch.inference_mode()
def capture(stage):
    from sglang.multimodal_gen.runtime.pipelines_core.stages.model_specific_stages.minimax_h3.reference_encoding import minimax_h3_encode_reference_video_rows
    global control
    control = None
    cfg = HOME / f"clips/{DEVICE}.json"
    if not cfg.is_file():
        return
    spec = json.loads(cfg.read_text())
    if not spec.get("guide", False):
        return
    if not (HOME / "logs" / (spec["name"] + ".clock")).exists():
        return
    path = HOME / "clips" / spec["clip"]
    log = HOME / "logs" / (spec["name"] + ".jsonl")
    log.parent.mkdir(parents=True, exist_ok=True)
    print("Guidance array load", spec["name"], flush=True)
    rawpath = path.with_suffix(".rgb")
    n = spec["frames"] * 768 * 1344 * 3
    assert rawpath.stat().st_size == n
    buf = bytearray(n)
    with rawpath.open("rb", buffering=0) as fp:
        for pos in range(0, n, 1 << 20):
            block = memoryview(buf)[pos:pos + (1 << 20)]
            assert fp.readinto(block) == len(block)
    frames = np.frombuffer(buf, dtype=np.uint8).reshape(-1, 768, 1344, 3)
    print("Guidance array ready", frames.shape, flush=True)
    assert len(frames) == spec["frames"]
    emit(log, event="frames", frames=len(frames), first=spec.get("first"), sha256=_sha_file(path))
    print("Start physical encode", flush=True)
    rows, t, h, w = minimax_h3_encode_reference_video_rows(stage.video_vae, frames, stage.vae_arch_config)
    print("End physical encode", flush=True)
    del frames
    h //= 2
    w //= 2
    if rows.numel() != t * h * w * LATENT_CHANNELS:
        raise RuntimeError(f"IECG: unexpected rows shape {tuple(rows.shape)} for t,h,w={(t, h, w)}")

    # The G44 pulse maps are retained only for the original encoded log line
    # and as diagnostics. IECG does not read them as guidance fields.
    bank = HOME / "clips" / spec["map"]
    bank_sha = _sha_file(bank)
    with np.load(bank, allow_pickle=False) as guides:
        for k in ("identity", "contact", "damage", "impulse"):
            if k not in guides.files:
                raise RuntimeError(f"IECG: pulse bank missing {k}")
            raw = guides[k]
            assert raw.shape == (107, 256, 448)
            emit(log, event="field", name=k, active=False, used=False, source="g44_pulse",
                 mean=float(raw.mean()), peak=float(raw.max()))
    atlas = HOME / "clips" / "instance.npz"
    atlas_sha = _sha_file(atlas)
    emit(log, event="encoded", map_sha256=bank_sha, shape=[t, h, w], rows=list(rows.shape),
         algorithm=ALGORITHM, instance_sha256=atlas_sha, instance="instance.npz")

    _install_control(rows, t, h, w, log, spec, atlas, atlas_sha)
    print("IECG control ready", ALGORITHM, "cells(car,vault,bg)",
          control["car_cells"], control["vault_cells"], control["bg_cells"], flush=True)


def _build_cache(state, ref):
    """Reference prototypes and per-frame background margins (detached)."""
    t, h, w = state["t"], state["h"], state["w"]
    dev = ref.device
    wc = state["wc"].to(dev)
    car_dom = state["car_dom"].to(dev)
    vault_dom = state["vault_dom"].to(dev)
    bg_hard = state["bg_hard"].to(dev)
    with torch.no_grad():
        f_ref = _unit(ref.view(t, h, w, LATENT_CHANNELS))
        cw = wc * car_dom
        vw = state["wv"].to(dev) * vault_dom
        sc = cw.sum((1, 2))
        sv = vw.sum((1, 2))
        pc = (f_ref * cw[..., None]).sum((1, 2)) / sc.clamp_min(EPS)[:, None]
        pv = (f_ref * vw[..., None]).sum((1, 2)) / sv.clamp_min(EPS)[:, None]
        pv = _fill_invalid_frames(_unit(pv), sv > 1e-6)
        pc = _fill_invalid_frames(_unit(pc), sc > 1e-6)
        pc = _temporal(pc).detach()
        pv = _temporal(pv).detach()
        sim_c = torch.einsum("thwc,tc->thw", f_ref, pc)
        sim_v = torch.einsum("thwc,tc->thw", f_ref, pv)
        sim_max_ref = torch.maximum(sim_c, sim_v)
        margin = torch.full((t,), 0.5 + BG_DELTA, device=dev, dtype=torch.float32)
        for tt in range(t):
            vals = sim_max_ref[tt][bg_hard[tt] > 0.5]
            if vals.numel() > 0:
                margin[tt] = torch.quantile(vals.float(), BG_QUANTILE) + BG_DELTA
        proto_cos = (pc * pv).sum(-1)
        wcn = wc / wc.norm().clamp_min(EPS)
        wvn = state["wv"].to(dev) / state["wv"].to(dev).norm().clamp_min(EPS)
        obs = {k: {n: v.to(dev) for n, v in d.items()} for k, d in state["obs"].items()}
        cache = {"pc": pc, "pv": pv, "margin": margin,
                 "ref_unit": f_ref.detach(),  # LRAG: same (t,h,w,96) local anchors
                 # g004 LSRA: raw reference latent in owner-cell space, used only
                 # as an explicit residual pull (not as a training target here).
                 "ref_rows": ref.view(t, h, w, LATENT_CHANNELS).detach().clone(),
                 "wc_norm": wcn, "wv_norm": wvn, "obs": obs,
                 "proto_cos_mean": float(proto_cos.mean()), "proto_cos_min": float(proto_cos.min()),
                 "ref_bg_sim_mean": float((sim_max_ref * bg_hard).sum() / bg_hard.sum().clamp_min(1.0)),
                 "ref_bg_margin_mean": float(margin.mean())}
    return cache


def _loss_terms(z, ctx):
    """All differentiable terms evaluated on a predicted clean latent z.

    z has shape (t*h*w, 96) in H3 row order and is the model's predicted clean
    latent x0_hat = target + sigma*velocity. Returns (total, parts, sim_c,
    sim_v, excess) where parts maps name -> scalar tensor.
    """
    t, h, w = ctx["t"], ctx["h"], ctx["w"]
    pc, pv, margin = ctx["pc"], ctx["pv"], ctx["margin"]
    cm, vm, bgw = ctx["cm"], ctx["vm"], ctx["bgw"]
    fz = _unit(z.view(t, h, w, LATENT_CHANNELS))
    sim_c = torch.einsum("thwc,tc->thw", fz, pc)
    sim_v = torch.einsum("thwc,tc->thw", fz, pv)
    logits = TAU * torch.stack([sim_c, sim_v], dim=-1)
    lse = torch.logsumexp(logits, dim=-1)
    ce_c_cells = lse - logits[..., 0]
    ce_v_cells = lse - logits[..., 1]
    ce_car = (ce_c_cells * cm).sum() / cm.sum().clamp_min(1.0)
    ce_vault = (ce_v_cells * vm).sum() / vm.sum().clamp_min(1.0)
    sim_max = torch.maximum(sim_c, sim_v)
    excess = torch.relu(sim_max - margin[:, None, None])
    bg_pen = (excess * bgw).sum() / bgw.sum().clamp_min(1.0)

    # Evidence is a smooth, positive map of "this cell genuinely looks like
    # the class", above that frame's own calibrated background bound. Using
    # the margin as the zero makes background texture carry no class evidence
    # while keeping a finite gradient (softplus, not a dead relu).
    margin3 = margin[:, None, None]
    ev_c = F.softplus((sim_c - margin3) * EVID_GAIN) / EVID_GAIN
    ev_v = F.softplus((sim_v - margin3) * EVID_GAIN) / EVID_GAIN
    al_c = (ev_c * ctx["wc_norm"]).sum() / ev_c.norm().clamp_min(EPS)
    al_v = (ev_v * ctx["wv_norm"]).sum() / ev_v.norm().clamp_min(EPS)
    sil_loss = (1.0 - 0.5 * (al_c + al_v)).clamp_min(0.0)

    xs = (torch.arange(w, device=z.device, dtype=torch.float32) + 0.5) / w
    ys = (torch.arange(h, device=z.device, dtype=torch.float32) + 0.5) / h

    def _pred_mom(ev):
        mass = ev.sum((1, 2)).clamp_min(EPS)
        mux = (ev * xs[None, None, :]).sum((1, 2)) / mass
        muy = (ev * ys[None, :, None]).sum((1, 2)) / mass
        vx = (ev * (xs[None, None, :] - mux[:, None, None]).square()).sum((1, 2)) / mass
        vy = (ev * (ys[None, :, None] - muy[:, None, None]).square()).sum((1, 2)) / mass
        return {"mux": mux, "muy": muy, "sdx": (vx + MOMENT_EPS).sqrt(), "sdy": (vy + MOMENT_EPS).sqrt()}

    cent = {}
    spread = {}
    traj = {}
    for key, ev in (("car", ev_c), ("vault", ev_v)):
        pm = _pred_mom(ev)
        ob = ctx["obs"][key]
        cent[key] = (pm["mux"] - ob["mux"]).square().mean() + (pm["muy"] - ob["muy"]).square().mean()
        spread[key] = (pm["sdx"] - ob["sdx"]).square().mean() + (pm["sdy"] - ob["sdy"]).square().mean()
        # frame-to-frame centroid displacement must follow the observed track
        dpx = pm["mux"][1:] - pm["mux"][:-1]
        dpy = pm["muy"][1:] - pm["muy"][:-1]
        dox = ob["mux"][1:] - ob["mux"][:-1]
        doy = ob["muy"][1:] - ob["muy"][:-1]
        traj[key] = (dpx - dox).square().mean() + (dpy - doy).square().mean()
    cent_loss = 0.5 * (cent["car"] + cent["vault"])
    spread_loss = 0.5 * (spread["car"] + spread["vault"])
    mom_loss = 0.5 * (cent_loss + spread_loss)
    traj_loss = 0.5 * (traj["car"] + traj["vault"])
    # LRAG (Local Reference-Anchor Guidance): each owner-dominant latent cell
    # must agree with the reference video's own unit feature AT THE SAME
    # (time, row, column), not merely with a class prototype. This keeps
    # position-specific structure (where the wheel is, which surface faces the
    # camera) inside the objective and makes unsupported face/underside
    # inventions costly. 96-d features of the reference rows were computed by
    # capture(); no reference pixels enter the sampler output.
    sim_ref = (fz * ctx["ref_u"]).sum(-1)
    anc_car = ((1.0 - sim_ref) * cm).sum() / cm.sum().clamp_min(1.0)
    anc_vault = ((1.0 - sim_ref) * vm).sum() / vm.sum().clamp_min(1.0)
    anchor_loss = 0.5 * (anc_car + anc_vault)
    total = (0.5 * (ce_car + ce_vault) + BG_WEIGHT * bg_pen
             + SIL_WEIGHT * sil_loss + MOMENT_WEIGHT * mom_loss + TRAJ_WEIGHT * traj_loss
             + ANCHOR_WEIGHT * anchor_loss)
    parts = {
        "total": total, "ce_car": ce_car, "ce_vault": ce_vault, "bg_pen": bg_pen,
        "excess": excess, "sil_loss": sil_loss, "sil_car": al_c, "sil_vault": al_v,
        "cent_loss": cent_loss, "spread_loss": spread_loss, "mom_loss": mom_loss,
        "traj_loss": traj_loss, "anchor_loss": anchor_loss, "anchor_car": anc_car, "anchor_vault": anc_vault,
        "cent_car": cent["car"], "cent_vault": cent["vault"],
        "spread_car": spread["car"], "spread_vault": spread["vault"],
        "traj_car": traj["car"], "traj_vault": traj["vault"],
    }
    return total, parts, sim_c, sim_v


def constrain(target, velocity, sigma, step, count):
    """Apply one verified IECG step to the H3 velocity; never edits target.

    x0_hat = target + sigma*velocity is the predicted clean latent. The loss is
    evaluated on x0_hat, its gradient updates x0_hat downhill, and the
    corresponding velocity change is -eta*g/sigma.
    """
    global control
    state = control
    if state is None:
        return None
    rows = state["rows"]
    t, h, w = state["t"], state["h"], state["w"]
    assert target.shape == rows.shape == velocity.shape, "IECG: shape mismatch"
    assert count == STEPS and len(ETA_SCHEDULE) == STEPS
    s = float(sigma)
    u = 1.0 - step / count
    assert abs(s - 3.8 * u / (1.0 + 2.8 * u)) < 0.002, "IECG: unexpected H3 sigma schedule"
    dev = target.device
    log = state["log"]
    spec = state["spec"]
    eta = ETA_MAX * ETA_SCHEDULE[step]

    # inference_mode(False) here matters: even under a caller's global
    # inference_mode, constants used by autograd must be normal tensors.
    with torch.inference_mode(False), torch.enable_grad(), torch.no_grad():
        ref = rows.to(device=dev, dtype=torch.float32)
        clean = target.float() + s * velocity.float()
        raw_residual = ref - clean  # diagnostic only; never a prototype input
        if state["cache"] is None or state["cache"]["pc"].device != dev:
            state["cache"] = _build_cache(state, ref)
        cache = state["cache"]
        pc, pv, margin = cache["pc"], cache["pv"], cache["margin"]
        cm = state["car_dom"].to(dev)
        vm = state["vault_dom"].to(dev)
        bg_hard = state["bg_hard"].to(dev)
        bgw = state["bg_w"].to(dev)
        active = state["active"].to(dev)
        ctx = {"t": t, "h": h, "w": w, "pc": pc, "pv": pv, "margin": margin,
               "wc_norm": cache["wc_norm"], "wv_norm": cache["wv_norm"], "obs": cache["obs"],
               "cm": cm, "vm": vm, "bgw": bgw, "ref_u": cache["ref_unit"]}

    # Autograd on a fresh leaf. This stays correct even when the caller wraps
    # the denoising loop in torch.inference_mode() or torch.no_grad().
    with torch.inference_mode(False), torch.enable_grad():
        z = clean.detach().clone().requires_grad_(True)
        loss, parts, sim_c, sim_v = _loss_terms(z, ctx)
        grad, = torch.autograd.grad(loss, z)
        if not bool(torch.isfinite(grad).all()):
            raise RuntimeError("IECG: non-finite gradient")

        with torch.no_grad():
            g = grad.detach().float() * active.reshape(-1, 1)
            sim_max = torch.maximum(sim_c, sim_v)
            gsq = g.square()
            active_n = active.sum().clamp_min(1.0)
            # per-scalar RMS over active (cell, channel) entries
            g_rms = math.sqrt(float((gsq.sum() / (active_n * LATENT_CHANNELS)).item()))
            if not math.isfinite(g_rms) or g_rms <= 1e-12:
                raise RuntimeError(f"IECG: degenerate gradient rms={g_rms}")
            before = float(parts["total"].item())
            # At full residual loss the clean displacement has RMS eta over
            # active cells. As the loss drops (prediction already matches) the
            # step shrinks proportionally and vanishes at a zero-loss fixed
            # point instead of amplifying the residual gradient.
            need = min(1.0, max(0.0, before / LOSS_REF))
            base_scale = eta * need / max(g_rms, 1e-20)
            chosen = None
            parts_after = parts
            after = before
            applied = False
            used_attempt = 0
            for attempt in range(BACKTRACK + 1):
                sc = base_scale * (0.5 ** attempt)
                cand = clean - (sc * g).reshape(-1, LATENT_CHANNELS)
                try:
                    with torch.inference_mode(False), torch.enable_grad(), torch.no_grad():
                        tot_a, prt_a, _, _ = _loss_terms(cand.detach(), ctx)
                    val_a = float(tot_a.item())
                except Exception:
                    continue
                if math.isfinite(val_a) and val_a <= before + 1e-7:
                    chosen = sc
                    parts_after = prt_a
                    after = val_a
                    applied = True
                    used_attempt = attempt
                    break
            if chosen is None:
                chosen = 0.0
                after = before
                parts_after = parts
            delta = chosen * g
            shift = delta.reshape(t * h * w, LATENT_CHANNELS)
            # x0_hat = target + s*velocity, so velocity -= delta/s moves the
            # predicted clean latent by x0_hat -= delta (loss descent).
            if chosen > 0.0:
                upd = (-shift / max(s, 1e-6)).to(velocity.dtype)
                # velocity arrives from H3's denoising loop as an inference-mode
                # tensor; in-place writes on it are only legal inside inference
                # mode, even though the gradient work above must stay outside it.
                with torch.inference_mode():
                    velocity.add_(upd)

            # g004 LSRA (Latent-Space Reference Anchoring): on owner-dominant
            # cells, move the predicted clean latent a fixed fraction toward the
            # reference latent at the SAME frame. This is an explicit latent
            # projection, not a gradient on visual features; it is what ties
            # occlusion boundaries and geometry to the rendered structure when
            # the soft identity loss alone leaves duplicated vault handwheels.
            clean_cur = clean - delta  # after the LRAG gradient step (x0-space)
            owner_w = torch.clamp(cm + vm, 0.0, 1.0).reshape(t, h, w, 1)
            ref_rows = cache["ref_rows"].to(device=dev, dtype=torch.float32)
            pull = LATENT_ANCHOR_BETA * owner_w * (ref_rows - clean_cur.view(t, h, w, LATENT_CHANNELS))
            anchor_pull = 0.0
            if owner_w.sum().item() > 0.0:
                with torch.inference_mode():
                    velocity.add_((pull.reshape(-1, LATENT_CHANNELS) / max(s, 1e-6)).to(velocity.dtype))
                # refresh diagnostics from the post-step prediction (no autograd)
                with torch.inference_mode(False), torch.enable_grad(), torch.no_grad():
                    after_clean = clean_cur + pull.reshape(-1, LATENT_CHANNELS)
                    tot_p, prt_p, _, _ = _loss_terms(after_clean.detach(), ctx)
                parts_after = prt_p
                after = float(tot_p.item())
                anchor_pull = float(pull.abs().mean().item())

            def _wmean(x, wgt):
                return float(((x.detach() * wgt).sum() / wgt.sum().clamp_min(1.0)).item())

            identity = {
                "event": "identity", "algorithm": ALGORITHM, "step": int(step),
                "track_ids": state["track_ids"], "track_names": state["track_names"],
                "track_vis_frac": state["track_vis_frac"],
                "car_cells": state["car_cells"], "vault_cells": state["vault_cells"], "bg_cells": state["bg_cells"],
                "owner_overlap_cells": state["owner_overlap_cells"],
                "front_rule": state["front_rule"],
                "front_counts_car_vault_unknown": state["front_counts_car_vault_unknown"],
                "wheel_visible_frame_counts": state["wheel_visible_frame_counts"],
                "sim_car_on_car": _wmean(sim_c, cm),
                "sim_vault_on_vault": _wmean(sim_v, vm),
                "sim_vault_on_car": _wmean(sim_v, cm),
                "sim_car_on_vault": _wmean(sim_c, vm),
                "ce_car": float(parts["ce_car"].item()), "ce_vault": float(parts["ce_vault"].item()),
                "bg_penalty": float(parts["bg_pen"].item()),
                "bg_excess_frac": float(((parts["excess"].detach() > 0) & (bg_hard > 0.5)).sum() / bg_hard.sum().clamp_min(1.0)),
                "bg_sim_mean": _wmean(sim_max, bgw),
                "bg_margin_mean": float(margin.mean().item()),
                "proto_cos_mean": cache["proto_cos_mean"], "proto_cos_min": cache["proto_cos_min"],
                "ref_bg_sim_mean": cache["ref_bg_sim_mean"],
                "grad_share_car": float((gsq * cm.reshape(-1, 1)).sum() / gsq.sum().clamp_min(1e-20)),
                "grad_share_vault": float((gsq * vm.reshape(-1, 1)).sum() / gsq.sum().clamp_min(1e-20)),
                "grad_share_bg": float((gsq * bg_hard.reshape(-1, 1)).sum() / gsq.sum().clamp_min(1e-20)),
                "grad_rms_active": g_rms,
                "learning_rate_clean": chosen,
                "step_need": need,
                "step_halvings": used_attempt if applied else BACKTRACK,
                "applied": bool(applied),
                "clean_loss_before": before, "clean_loss_after": after,
                "residual_ref_rms": float(raw_residual.square().mean().sqrt().item()),
                "sil_loss": float(parts["sil_loss"].item()),
                "sil_car": float(parts["sil_car"].item()), "sil_vault": float(parts["sil_vault"].item()),
                "cent_loss": float(parts["cent_loss"].item()), "spread_loss": float(parts["spread_loss"].item()),
                "traj_loss": float(parts["traj_loss"].item()),
                "spatial_weight_sil": SIL_WEIGHT, "spatial_weight_moment": MOMENT_WEIGHT, "spatial_weight_traj": TRAJ_WEIGHT,
                "spatial_weight_anchor": ANCHOR_WEIGHT,
                "latent_anchor_beta": LATENT_ANCHOR_BETA, "latent_anchor_pull_mean_abs": anchor_pull,
                "anchor_loss": float(parts["anchor_loss"].item()),
                "anchor_car": float(parts["anchor_car"].item()), "anchor_vault": float(parts["anchor_vault"].item()),
            }
            corr = delta  # x_hat-space correction; s * added_velocity == delta
            corr_rms = float(corr.square().mean().sqrt().item())
            locked = float(((cm + vm).sum() / active_n).item())
            emit(log, event="guide", step=int(step), sigma=s, scale=eta, schedule=ETA_SCHEDULE[step],
                 lock_mean=locked, correction_rms=corr_rms, algorithm=ALGORITHM,
                 clean_loss_before=before, clean_loss_after=after, applied=bool(applied),
                 learning_rate_clean=chosen, step_halvings=identity["step_halvings"])
            emit(log, event="pressure", step=int(step), mean=float((parts["excess"].detach() * bg_hard).sum().div(bg_hard.sum().clamp_min(1.0)).item()),
                 peak=float(parts["excess"].detach().max().item()), algorithm=ALGORITHM)
            # Compatibility event: IECG has no coarse-band release and no alloy
            # mask. The two old keys stay numeric so legacy parsers do not
            # crash; they are explicitly zero and unused by this algorithm.
            emit(log, event="camera", step=int(step), coarse_release=0.0, pixels=int(active.sum()), metal=0.0,
                 algorithm=ALGORITHM, used=False)
            emit(log, **identity)

    if step == count - 1:
        control = None
        state["cache"] = None
    return None
