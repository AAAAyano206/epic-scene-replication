"""G48 physics-conditioned latent steering (PRS): inference-side hook.

Research-only, process-local monkey patch.  The only inputs to the learned
readout are H3's own predicted-clean latent rows [32,24,42,96].  Its training
labels are source-frame explicit identity/part/depth/event maps rendered by the
original 3D scene; no reference RGB frame or generated pixel enters the loss.
"""
from __future__ import annotations
import hashlib
import json
import math
import os
import time
from pathlib import Path
import numpy as np
import torch

HOME = Path(__file__).resolve().parent.parent
DEVICE = os.environ.get("GUIDE_DEVICE", "0")
LATENT_CHANNELS = 96
STEPS = 14
ETA_MAX = float(os.environ.get("G48_ETA", "0.20"))
BACKTRACK = 2
# PRS-TR-v2 (new mechanism family member, mode=prs-tr*): trust-region cap on the
# clean-latent displacement + target-correctness eligibility-weighted gradient +
# minimum-improvement acceptance (rollback/no-op when energy does not drop enough).
TR_MAX_RMS = float(os.environ.get("G48_TR_RMS", "0.05"))
TR_MIN_DROP = float(os.environ.get("G48_TR_MIN_DROP", "0.005"))
TR_BACKTRACK = 3
STATE = None
MET = None
LOGGED = set()


def _emit(ev):
    global MET
    if MET is not None:
        with MET.open("a") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")


def _sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _encode(stage, frames, t, h, w):
    from sglang.multimodal_gen.runtime.pipelines_core.stages.model_specific_stages.minimax_h3.reference_encoding import minimax_h3_encode_reference_video_rows
    rows, tt, hh, ww = minimax_h3_encode_reference_video_rows(stage.video_vae, frames, stage.vae_arch_config)
    hh //= 2
    ww //= 2
    shape = (int(tt), int(hh), int(ww))
    if rows.numel() != int(np.prod(shape)) * LATENT_CHANNELS:
        raise RuntimeError(f"G48: unexpected encoded shape {tuple(rows.shape)} for {shape}")
    return rows.detach().cpu().float().numpy(), shape


def capture(stage):
    global MET, STATE
    STATE = None
    MET = None
    cfg = HOME / f"clips/{DEVICE}.json"
    if not cfg.is_file():
        return
    spec = json.loads(cfg.read_text())
    name = spec["name"]
    MET = HOME / "logs" / (name + ".jsonl")
    MET.parent.mkdir(parents=True, exist_ok=True)
    capture_on = os.environ.get("G48_CAPTURE") == "1"
    pulse_on = os.environ.get("G48_PULSE") == "1"
    if not (capture_on or pulse_on):
        print("G48 capture skipped for", name, flush=True)
        return
    capdir = HOME / "captures"
    capdir.mkdir(exist_ok=True)
    rawpath = HOME / "clips" / spec["clip"]
    rawpath = rawpath.with_suffix(".rgb")
    n = int(spec["frames"]) * 768 * 1344 * 3
    if rawpath.stat().st_size != n:
        raise RuntimeError(f"G48: raw reference {rawpath} size {rawpath.stat().st_size} != {n}")
    buf = bytearray(n)
    with rawpath.open("rb", buffering=0) as fp:
        for pos in range(0, n, 1 << 20):
            block = memoryview(buf)[pos:pos + (1 << 20)]
            if fp.readinto(block) != len(block):
                raise RuntimeError("G48: short raw read")
    frames = np.frombuffer(buf, dtype=np.uint8).reshape(-1, 768, 1344, 3)
    t0 = time.time()
    rows, shape = _encode(stage, frames, 32, 24, 42)
    del frames, buf
    out = capdir / f"encoded-{DEVICE}.npz"
    np.savez_compressed(out, rows=rows.astype(np.float16), shape=np.array(shape, np.int32))
    _emit({"event": "encoded", "shape": list(shape), "rows": [int(rows.shape[0]), int(rows.shape[1])], "sha256": _sha_file(out), "seconds": round(time.time() - t0, 2)})
    print("G48 encoded rows saved", out, shape, flush=True)
    if pulse_on:
        # Independent single-source-frame interventions: neutral-gray 107-frame
        # clip vs a clip where ONLY frame f is white, one probe at a time.  This
        # measures causal source-frame -> latent-cell dependence without assuming
        # a uniform frames-per-cell rate.  No attribution is written into docs
        # unless it is actually observed in captures/pulse-*.npz.
        pframes = [int(x) for x in os.environ.get("G48_PROBE_FRAMES", "0,24,34,40,49,96,103,106").split(",") if x.strip() != ""]
        base = np.full((107, 768, 1344, 3), 128, dtype=np.uint8)
        brow, _ = _encode(stage, base, 32, 24, 42)
        brow = brow.reshape((32, 24, 42, LATENT_CHANNELS))
        base_e = np.abs(brow).mean(axis=(1, 2, 3))
        probe_rows, probe_e, diffs, dmax = [], [], [], []
        for f in pframes:
            pulsed = base.copy()
            pulsed[f] = 255
            prow, _ = _encode(stage, pulsed, 32, 24, 42)
            prow = prow.reshape((32, 24, 42, LATENT_CHANNELS))
            diff = np.abs(prow - brow)  # [T,H,W,C]
            probe_rows.append((prow - brow).astype(np.float16))
            probe_e.append(np.abs(prow).mean(axis=(1, 2, 3)))
            diffs.append(diff.mean(axis=(1, 2, 3)))
            dmax.append(diff.max(axis=(1, 2, 3)))
            del pulsed, prow, diff
        del base
        probe_rows = np.stack(probe_rows, axis=0)  # [P,T,H,W,C]
        diffs = np.stack(diffs, axis=0)  # [P,T]
        dmax = np.stack(dmax, axis=0)  # [P,T]
        probe_e = np.stack(probe_e, axis=0)  # [P,T]
        # Direct measured attribution: for each probe frame, cells with nonzero response.
        attribution = {}
        for pi, f in enumerate(pframes):
            peaks = np.argsort(-diffs[pi])[:4].tolist()
            active = [int(t) for t in np.where(dmax[pi] > 1e-6)[0].tolist()]
            attribution[str(f)] = {"peak_cells": [int(x) for x in peaks], "active_cells": active, "max_delta": float(dmax[pi].max())}
        pout = capdir / f"pulse-{DEVICE}.npz"
        np.savez_compressed(pout, probe_frames=np.array(pframes, np.int32), base_energy=base_e.astype(np.float32), probe_energy=probe_e.astype(np.float32), diff_mean=diffs.astype(np.float32), diff_max=dmax.astype(np.float32), diff_rows=probe_rows, shape=np.array([32, 24, 42], np.int32))
        _emit({"event": "pulse_independent", "probe_frames": pframes, "base_energy": [round(float(x), 6) for x in base_e], "diff_mean": [[round(float(x), 6) for x in row] for row in diffs], "diff_max": [[round(float(x), 8) for x in row] for row in dmax], "attribution": attribution, "sha256": _sha_file(pout)})
        print("G48 independent pulse probes saved", pout, pframes, flush=True)


def _load():
    global STATE
    spec = json.loads((HOME / f"clips/{DEVICE}.json").read_text())
    mode = spec.get("mode", "bare")
    name = spec["name"]
    log = HOME / "logs" / (name + ".jsonl")
    state = {"spec": spec, "log": log, "mode": mode, "model": None, "targets": None, "steps": 0}
    if mode == "bare":
        STATE = state
        return state
    if mode.startswith("cpfa"):
        import adapter as A
        with torch.inference_mode(False):
            ckpt = torch.load(HOME / "clips" / "adapter.pt", map_location="cpu", weights_only=False)
            cfg = ckpt["config"]
            model = A.PhysicsConditionAdapter(channels=int(cfg["channels"]), hidden=int(cfg["hidden"]))
            model.load_state_dict(ckpt["state_dict"])
            model.eval()
            for p in model.parameters():
                p.requires_grad_(False)
        cond = ckpt["targets"]["conditions"].float().clone()
        if mode == "cpfa-shuffle":
            cond = torch.roll(cond, shifts=7, dims=0)
        elif mode == "cpfa-zero":
            cond = torch.zeros_like(cond)
        state["adapter"] = model
        state["cond"] = cond
        state["config"] = {"grid_t": int(cfg["grid_t"]), "grid_h": int(cfg["grid_h"]), "grid_w": int(cfg["grid_w"])}
        state["adapter_sha"] = _sha_file(HOME / "clips" / "adapter.pt")
        STATE = state
        return state
    # PRS is gradient-based: parameters must be normal (not inference) tensors,
    # because _load() itself runs inside the sampler's inference_mode context.
    import encoder as E
    with torch.inference_mode(False):
        ckpt = torch.load(HOME / "clips" / "encoder.pt", map_location="cpu", weights_only=False)
        model = E.PhysicsEncoder(channels=int(ckpt["config"]["channels"]), hidden=int(ckpt["config"]["hidden"]))
        model.load_state_dict(ckpt["state_dict"])
        model.eval()
        for p in model.parameters():
            p.requires_grad_(False)
    state["helper"] = E
    state["model"] = model
    state["config"] = ckpt["config"]
    # Must be normal tensors for autograd: constrain() runs inside the sampler's
    # torch.inference_mode(), and a bare .clone() there would create inference
    # targets and make cross_entropy fail with "Inference tensors cannot be saved
    # for backward" (reproduced in /tmp/prs_test CPU smoke test).
    with torch.inference_mode(False):
        targets = {k: ckpt["targets"][k].clone() for k in ("owner", "part", "depth", "events") if k in ckpt["targets"]}
        if "owner_weight" in ckpt["targets"]:
            targets["owner_weight"] = ckpt["targets"]["owner_weight"].clone()
    if mode in ("shuffle", "prs-tr-shuffle"):
        # Counterfactual: temporally roll the source physics schedule by 7 latent cells.
        for k in ("owner", "part", "depth", "events"):
            targets[k] = torch.roll(targets[k], shifts=7, dims=0)
    state["targets"] = targets
    STATE = state
    return state


def constrain(video_target, velocity, sigma, step, num_steps):
    global STATE
    try:
        if STATE is None:
            _load()
        state = STATE
        if state is None:
            return
        mode = state["mode"]
        spec = state["spec"]
        dev = video_target.device
        s = float(sigma)
        if state["steps"] == 0:
            _emit({"event": "guide", "algorithm": ("CPFA-forward-v1" if mode.startswith("cpfa") else ("PRS-TR-v2" if mode.startswith("prs-tr") else "PRS-v1")), "mode": mode, "eta": ETA_MAX, "tr_max_rms": (TR_MAX_RMS if mode.startswith("prs-tr") else None), "tr_min_drop": (TR_MIN_DROP if mode.startswith("prs-tr") else None), "beta": float(os.environ.get("G48_BETA", "0.35")) if mode.startswith("cpfa") else None, "adapter_sha256": state.get("adapter_sha"), "constraint_sha256": _sha_file(Path(__file__).resolve()), "encoder_sha256": _sha_file(HOME / "clips" / "encoder.pt") if mode not in ("bare",) and not mode.startswith("cpfa") else None, "videos": None})
            # One event per step is required by the G47-derived receiver only.
        # distinguish per-step with step index in the event
        E = state.get("helper") if mode != "bare" else None
        if mode.startswith("cpfa"):
            # Forward-only control: explicit condition maps -> learned features -> latent velocity residual.
            # No target rows, no reference video, no gradient at inference.
            t = state["config"]["grid_t"]; h = state["config"]["grid_h"]; w = state["config"]["grid_w"]
            assert tuple(video_target.shape) == (t * h * w, LATENT_CHANNELS)
            model = state["adapter"].to(dev)
            cond = state["cond"].to(dev)
            beta_max = float(os.environ.get("G48_BETA", "0.35"))
            axis = float((step + 1) / max(1, int(num_steps)))
            beta = beta_max * (0.35 + 0.65 * math.sin(math.pi * axis))
            with torch.inference_mode():
                v = velocity.float()
                xt = video_target.float()
                rv = model(xt.reshape(1, t, h, w, LATENT_CHANNELS), cond.unsqueeze(0), torch.tensor(s, device=dev, dtype=xt.dtype)).reshape(video_target.shape)
                if not bool(torch.isfinite(rv).all()):
                    raise RuntimeError("G48: non-finite adapter velocity")
                upd = beta * (rv - v)
                velocity.add_(upd.to(velocity.dtype))
                _emit({"event": "step", "algorithm": "CPFA-forward-v1", "mode": mode, "step": int(step), "sigma": round(s, 6), "beta": round(beta, 6), "applied_rms": round(float(upd.square().mean().sqrt().item()), 6), "velocity_before_rms": round(float(v.square().mean().sqrt().item()), 6), "velocity_after_rms": round(float((v + upd).square().mean().sqrt().item()), 6)})
        elif mode == "prs-tr-zero":
            _emit({"event": "step", "algorithm": "PRS-TR-v2", "mode": mode, "step": int(step), "sigma": round(s, 6), "applied_rms": 0.0, "accepted": False, "zero_control": True})
        elif mode != "bare":
            # Device moves must ALSO happen outside inference_mode: on CUDA,
            # .to(dev) inside the sampler's inference_mode() returns inference
            # tensors (CPU smoke test missed this because .to("cpu") is a no-op).
            with torch.inference_mode(False):
                model = state["model"].to(dev)
                targets = {k: v.to(dev) for k, v in state["targets"].items()}
            t = state["config"].get("grid_t", 32); h = 24; w = 42
            assert tuple(video_target.shape) == (t * h * w, LATENT_CHANNELS)
            with torch.inference_mode(False), torch.enable_grad():
                clean = (video_target.float() + s * velocity.float()).detach().clone().requires_grad_(True)
                out = model(clean.reshape(t, h, w, LATENT_CHANNELS).unsqueeze(0))
                out = {k: v[0] for k, v in out.items()}
                loss, parts = E.physics_energy(out, targets)
                if not bool(torch.isfinite(loss)):
                    raise RuntimeError("G48: non-finite physics energy")
                grad, = torch.autograd.grad(loss, clean)
                if not bool(torch.isfinite(grad).all()):
                    raise RuntimeError("G48: non-finite physics gradient")
                g = grad.detach().float()
                is_tr = mode.startswith("prs-tr")
                eligible_fraction = None
                if is_tr:
                    # Target-correctness eligibility: only rows where the frozen readout is
                    # NOT already confidently correct carry gradient (error-selective update).
                    with torch.no_grad():
                        own_logp = torch.log_softmax(out["owner"].float(), dim=-1)
                        part_logp = torch.log_softmax(out["part"].float(), dim=-1)
                        own_t = targets["owner"].clamp(0, own_logp.shape[-1] - 1)
                        part_t = targets["part"].clamp(0, part_logp.shape[-1] - 1)
                        own_p = own_logp.gather(-1, own_t.unsqueeze(-1)).squeeze(-1).exp()
                        part_p = part_logp.gather(-1, part_t.unsqueeze(-1)).squeeze(-1).exp()
                        elig = (1.0 - own_p.clamp(0.0, 1.0)) * (1.0 - 0.5 * part_p.clamp(0.0, 1.0))
                        # NOTE: checkpoint "owner_weight" is the 3-class CE weight vector, NOT
                        # a pixel mask; do not multiply the [T,H,W] eligibility map by it.
                        # channels share a latent row; normalise mean weight to ~1 over valid rows
                        denom = elig.mean().clamp(min=1e-6)
                        elig = (elig / denom).clamp(0.0, 4.0)
                        eligible_fraction = float(((elig > 0.02) & (elig < 3.9)).float().mean().item())
                    g = g.reshape(t, h, w, LATENT_CHANNELS) * elig.unsqueeze(-1)
                    g = g.reshape(video_target.shape)
                g_rms = math.sqrt(float(g.square().mean().item()))
                if not math.isfinite(g_rms) or g_rms <= 1e-12:
                    raise RuntimeError(f"G48: degenerate gradient rms={g_rms}")
                axis = float((step + 1) / max(1, int(num_steps)))
                eta = ETA_MAX * (0.35 + 0.65 * math.sin(math.pi * axis))
                before = float(loss.detach().item())
                chosen = 0.0
                after = before
                parts_after = parts
                best = None  # (va, sc, pa)
                n_bt = TR_BACKTRACK if is_tr else BACKTRACK
                for attempt in range(n_bt + 1):
                    nom = min(eta, TR_MAX_RMS) if is_tr else eta
                    sc = nom * (0.5 ** attempt) / max(g_rms, 1e-20)
                    cand = clean.detach() - sc * g
                    with torch.inference_mode(False), torch.enable_grad():
                        outa = model(cand.reshape(t, h, w, LATENT_CHANNELS).unsqueeze(0))
                        outa = {k: v[0] for k, v in outa.items()}
                        la, pa = E.physics_energy(outa, targets)
                        va = float(la.detach().item())
                    if not math.isfinite(va):
                        continue
                    if best is None or va < best[0]:
                        best = (va, sc, pa)
                    ok = (va <= before - max(TR_MIN_DROP, 0.01 * before)) if is_tr else (va <= before + 1e-7)
                    if ok:
                        chosen, after, parts_after = sc, va, pa
                        break
                # PRS-TR rollback: if no attempt yields the required improvement, do NOT move.
                delta = chosen * g
                if chosen > 0.0:
                    # x0_hat = target + s*velocity; descend x0_hat by delta.
                    upd = (-delta.reshape(video_target.shape) / max(s, 1e-6)).to(velocity.dtype)
                    with torch.inference_mode():
                        velocity.add_(upd)
                _emit({"event": "step", "algorithm": ("PRS-TR-v2" if is_tr else "PRS-v1"), "mode": mode, "step": int(step), "sigma": round(s, 6), "eta": round(eta, 6), "applied_rms": round(chosen * g_rms, 6), "energy_before": round(before, 6), "energy_after": round(after, 6), "parts_before": {k: round(v, 6) for k, v in parts.items()}, "parts_after": {k: round(v, 6) for k, v in parts_after.items()}, "grad_rms": round(g_rms, 6), "accepted": bool(chosen > 0.0), "eligible_fraction": None if eligible_fraction is None else round(eligible_fraction, 6), "tr_max_rms": (TR_MAX_RMS if is_tr else None), "tr_min_drop": (TR_MIN_DROP if is_tr else None), "best_attempt_energy": (None if best is None else round(best[0], 6))})
        else:
            _emit({"event": "step", "algorithm": "PRS-v1", "mode": "bare", "step": int(step), "sigma": round(s, 6), "applied_rms": 0.0})
        state["steps"] += 1
    except Exception as ex:
        print("G48 constrain error:", type(ex).__name__, str(ex), flush=True)
        try:
            _emit({"event": "error", "error": f"{type(ex).__name__}: {ex}", "step": int(step)})
        except Exception:
            pass
        raise
