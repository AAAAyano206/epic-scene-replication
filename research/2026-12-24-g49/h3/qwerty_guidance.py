"""G49 QWERTY-style query-warped attention guidance for MiniMax-H3 (process-local).

This module is loaded inside a dedicated SGLang MiniMax-H3 video worker via a
private sitecustomize import hook.  It does not alter model weights or write
latent reference anchors.  During the first `warp_steps` denoising steps it:
  1. computes a per-layer, per-head semantic-temporal channel mask (STCD;
     PCA saliency on pre-RoPE queries, k=3).  v2.0 fixes the v1 degeneracy
     (raw saliency comparison warped 99.5-99.9% of channels): each head ranks
     channels by relative saliency ratio sal_sem/(sal_sem+sal_tmp) and warps
     only its top 25% channels, leaving 75% native;
  2. applies the spatial part of H3's 3D RoPE, then warps those semantic query
     channels ONLY at reliable target cells: kind-0 target cells whose
     forward-reprojected frame-0 source lies within 1.0 token cell
     (`map_dist_tok <= 1.0`). Newly-exposed / poorly reprojected target
     cells are left native (no nearest-source copying). Source holes (kind 3)
     are still filled with frame-0 background tokens per the hole rule;
  3. applies the temporal part of H3's 3D RoPE, runs the original packed
     self-attention core, and then applies the original attention out_proj.

Runtime guard: while a non-zero arm is in its guided steps, every block
attention call must take the guided path.  Each model call writes a
`qwerty_step_summary` event with the number of warped layers and fallback
reasons; fewer warped layers than `required_warped_layers` aborts the request
(technical failure) instead of silently producing an unguided take.

No RGB reference frame enters the warp plan; plans contain only explicit
geometry-derived source/destination token indices.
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

HOME = Path(__file__).resolve().parent.parent  # private scratch root
DEVICE = os.environ.get("GUIDE_DEVICE", "0")
LATENT_CHANNELS = 96
WARP_STEPS_DEFAULT = 5
GUIDANCE_VERSION = "g49-qwerty-query-warp/2.0.0"
REQUIRED_LAYERS_DEFAULT = 50
SEMANTIC_CHANNEL_QUANTILE_DEFAULT = 0.25
MAX_MAP_DIST_TOKENS_DEFAULT = 1.0
STATE = {
    "active": False,
    "arm": None,
    "name": None,
    "spec": None,
    "plan": None,
    "plan_dev": None,
    "step": 0,
    "model_calls": 0,
    "logged_mask": set(),
    "met": None,
    "warped_layers": {},
    "fallback_layers": {},
    "required_layers": REQUIRED_LAYERS_DEFAULT,
    "technically_failed": False,
    "requested_active": False,
    "config_error": None,
}
CTX = {"video_start": None, "latent_t": None, "frame_rows": None, "step": 0}
_ORIG = {}


def _sha_file(p: Path) -> str:
    h = hashlib.sha256()
    with p.open("rb") as fp:
        for chunk in iter(lambda: fp.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _emit(ev: dict) -> None:
    met = STATE.get("met")
    if met is None:
        return
    try:
        with met.open("a") as f:
            f.write(json.dumps(ev, ensure_ascii=False) + "\n")
    except Exception:
        pass


def reset_for_request():
    """Called from the patched MiniMax H3 visual-encoding stage per request."""
    global STATE
    STATE = {
        "active": False,
        "arm": None,
        "name": None,
        "spec": None,
        "plan": None,
        "plan_dev": None,
        "step": 0,
        "model_calls": 0,
        "logged_mask": set(),
        "met": None,
        "warped_layers": {},
        "fallback_layers": {},
        "required_layers": REQUIRED_LAYERS_DEFAULT,
        "technically_failed": False,
        "requested_active": False,
        "config_error": None,
        "effective_cells": 0,
        "target_car_cells": 0,
        "hole_cells": 0,
        "skipped_unseen_cells": 0,
        "semantic_channel_quantile": SEMANTIC_CHANNEL_QUANTILE_DEFAULT,
        "max_map_dist_tokens": MAX_MAP_DIST_TOKENS_DEFAULT,
    }
    cfg_path = HOME / "clips" / f"{DEVICE}.json"
    if not cfg_path.is_file():
        return
    try:
        spec = json.loads(cfg_path.read_text())
    except Exception:
        return
    arm = str(spec.get("arm", spec.get("mode", "zero")))
    name = str(spec.get("name", "unknown"))
    STATE["spec"] = spec
    STATE["arm"] = arm
    STATE["name"] = name
    STATE["met"] = HOME / "logs" / f"{name}.qwerty.jsonl"
    if arm == "zero":
        _emit({"event": "reset", "arm": arm, "name": name, "active": False})
        return
    STATE["requested_active"] = True
    plan_rel = spec.get("plan")
    if not plan_rel:
        STATE["config_error"] = "missing plan path"
        _emit({"event": "error", "message": "missing plan path", "arm": arm})
        return
    plan_path = (HOME / plan_rel).resolve()
    if not str(plan_path).startswith(str(HOME.resolve())):
        STATE["config_error"] = "plan path outside scratch"
        _emit({"event": "error", "message": "plan path outside scratch"})
        return
    if not plan_path.is_file():
        STATE["config_error"] = f"plan missing: {plan_rel}"
        _emit({"event": "error", "message": f"plan missing: {plan_rel}"})
        return
    z = np.load(plan_path)
    if "map_dist_tok" not in z.files:
        STATE["config_error"] = "plan lacks map_dist_tok (needs v2 geometry plan)"
        _emit({"event": "error", "message": STATE["config_error"], "arm": arm})
        return
    kind_arr = z["kind"].astype(np.int64)
    dist_arr = z["map_dist_tok"].astype(np.float32)
    max_dist = float(spec.get("max_map_dist_tokens", MAX_MAP_DIST_TOKENS_DEFAULT))
    quantile = float(spec.get("semantic_channel_quantile", SEMANTIC_CHANNEL_QUANTILE_DEFAULT))
    if not (0.0 < max_dist < 1e9) or not (0.0 < quantile <= 1.0):
        STATE["config_error"] = "invalid v2 gating parameters"
        _emit({"event": "error", "message": STATE["config_error"], "arm": arm})
        return
    # kind 3 = source-hole background fill (always applied).  kind 0 = target
    # car cells: apply only when forward reprojection is confident.
    apply_mask = (kind_arr == 3) | ((kind_arr == 0) & (dist_arr <= max_dist))
    if int(apply_mask.sum()) == 0:
        STATE["config_error"] = "visibility gate removed every warp cell"
        _emit({"event": "error", "message": STATE["config_error"], "arm": arm})
        return
    STATE["plan"] = {
        "dst_local": z["dst_local"].astype(np.int64),
        "src_local": z["src_local"].astype(np.int64),
        "kind": kind_arr,
        "map_dist_tok": dist_arr,
        "apply_mask": apply_mask,
        "shape": tuple(int(x) for x in z["latent_shape"]),
        "sha256": _sha_file(plan_path),
    }
    STATE["active"] = True
    STATE["effective_cells"] = int(apply_mask.sum())
    STATE["target_car_cells"] = int((kind_arr == 0).sum())
    STATE["hole_cells"] = int((kind_arr == 3).sum())
    STATE["skipped_unseen_cells"] = int(((kind_arr == 0) & ~apply_mask).sum())
    STATE["semantic_channel_quantile"] = quantile
    STATE["max_map_dist_tokens"] = max_dist
    STATE["warp_steps"] = int(spec.get("warp_steps", WARP_STEPS_DEFAULT))
    STATE["required_layers"] = int(spec.get("required_warped_layers", REQUIRED_LAYERS_DEFAULT))
    _emit(
        {
            "event": "reset",
            "arm": arm,
            "name": name,
            "active": True,
            "plan": plan_rel,
            "plan_sha256": STATE["plan"]["sha256"],
            "warp_cells": int(len(STATE["plan"]["dst_local"])),
            "effective_warp_cells": STATE["effective_cells"],
            "target_car_cells": STATE["target_car_cells"],
            "hole_cells": STATE["hole_cells"],
            "skipped_unseen_cells": STATE["skipped_unseen_cells"],
            "skipped_unseen_fraction_of_target": round(STATE["skipped_unseen_cells"] / max(1, STATE["target_car_cells"]), 6),
            "semantic_channel_quantile": STATE["semantic_channel_quantile"],
            "max_map_dist_tokens": STATE["max_map_dist_tokens"],
            "warp_steps": STATE["warp_steps"],
            "required_warped_layers": STATE["required_layers"],
            "guidance_version": GUIDANCE_VERSION,
            "guidance_sha256": _sha_file(Path(__file__).resolve()),
        }
    )


def _plan_devices(device):
    """Cache plan index tensors on the model device."""
    pd = STATE.get("plan_dev")
    if pd is not None and pd.get("device") == str(device):
        return pd
    plan = STATE.get("plan")
    if plan is None:
        return None
    sel = np.flatnonzero(plan["apply_mask"])
    pd = {
        "device": str(device),
        "dst_local": torch.as_tensor(plan["dst_local"][sel], dtype=torch.long, device=device),
        "src_local": torch.as_tensor(plan["src_local"][sel], dtype=torch.long, device=device),
        "kind": torch.as_tensor(plan["kind"][sel], dtype=torch.long, device=device),
        "selected_count": int(len(sel)),
    }
    STATE["plan_dev"] = pd
    return pd


def _set_forward_context(kwargs):
    """Capture static packed layout facts from MiniMaxH3DiTModel.forward kwargs."""
    try:
        pos = kwargs["img_pos_for_infer_output_info"]["position_ids"]
        v_start = int(pos[0].item())
        n = int(pos.numel())
        spans = kwargs.get("packed_seq_params", {}).get("video_spans")
        if spans:
            shape = tuple(int(x) for x in spans[0]["latent_shape"])
            T, H, W = shape
            if T * H * W != n:
                # video_spans shape is patch token grid (T, ph, pw)
                T, H, W = int(shape[0]), int(shape[1]), int(shape[2])
        else:
            T, H, W = 32, 24, 42
        CTX["video_start"] = v_start
        CTX["latent_t"] = int(T)
        CTX["frame_rows"] = int(H * W)
        CTX["step"] = int(STATE["model_calls"])
    except Exception as exc:
        CTX["video_start"] = None
        _emit({"event": "ctx_error", "error": repr(exc)})


def _rotate_pair_subset(x, cos48, sin48, start, stop):
    """NeoX-style RoPE on frequency indices [start, stop) paired with +48."""
    a, b = int(start), int(stop)
    c = cos48[:, None, a:b].to(torch.float32)
    s = sin48[:, None, a:b].to(torch.float32)
    x1 = x[..., a:b].to(torch.float32)
    x2 = x[..., a + 48 : b + 48].to(torch.float32)
    y1 = x1 * c - x2 * s
    y2 = x2 * c + x1 * s
    x[..., a:b] = y1.to(x.dtype)
    x[..., a + 48 : b + 48] = y2.to(x.dtype)


def _pca_saliency(anchors: torch.Tensor) -> torch.Tensor:
    """Channel saliency from centered anchor tokens via covariance eigendecomp.

    anchors: [H, N, D] float32.  Covariance eigen-decomposition is
    mathematically equivalent to SVD on the centered matrix for our N and D,
    but batched eigh is much faster than batched cuSOLVER SVD on RTX 5090.
    Scores are normalized by sqrt(N) so anchor sets with different token
    counts are comparable.
    """
    n = float(anchors.shape[1])
    cov = torch.matmul(anchors.transpose(1, 2), anchors) / n
    vals, vecs = torch.linalg.eigh(cov)  # ascending
    k = min(3, vals.shape[-1])
    top_vals = vals[:, -k:].clamp(min=0.0).sqrt()  # [H,k]
    top_vecs = vecs[:, :, -k:].abs()  # [H,D,k]
    return (top_vals.unsqueeze(1) * top_vecs).max(dim=-1).values  # [H,D]


def _stcd_mask(q, v_start, T, P):
    """Per-head semantic channel mask from pre-RoPE queries (paper k=3 PCA)."""
    H, D = q.shape[1], q.shape[2]
    qv = q[v_start : v_start + T * P].view(T, P, H, D)
    # Semantic anchors: up to 126 evenly sampled first-frame spatial tokens.
    stride = max(1, P // 126)
    qsub = qv[:, ::stride][:, :126]  # [T,<=126,H,D] (bf16 copy, ~1/8 qv)
    sem = qsub[0].to(torch.float32)  # [N,H,D]
    sem = sem.permute(1, 0, 2).contiguous()  # [H,N,D]
    sem = sem - sem.mean(dim=1, keepdim=True)
    # Temporal anchors: per-frame spatial mean over the same sampled grid.
    tmp = qsub.to(torch.float32).mean(dim=1).permute(1, 0, 2).contiguous()  # [H,T,D]
    tmp = tmp - tmp.mean(dim=1, keepdim=True)
    sal_sem = _pca_saliency(sem)
    sal_tmp = _pca_saliency(tmp)
    # v2 sparse STCD: the raw saliency comparison was degenerate on H3
    # (99.5-99.9% channels chose semantic, i.e. nearly all-channel
    # replacement).  Rank channels by relative semantic share within each
    # head and keep exactly the top `quantile` fraction as warped channels.
    ratio = sal_sem / (sal_sem + sal_tmp + 1e-8)
    k = max(1, int(round(D * float(STATE.get("semantic_channel_quantile", SEMANTIC_CHANNEL_QUANTILE_DEFAULT)))))
    idx = torch.topk(ratio, k=k, dim=-1, largest=True, sorted=False).indices
    mask = torch.zeros((H, D), dtype=torch.bool, device=q.device)
    mask.scatter_(1, idx, True)
    return mask


def _custom_forward(module, attn, x, rope_cache, cu_seqlens, cu_seqlens_host,
                    max_seqlen, subblock_sparse_query_block_mask, ulysses_active,
                    ring_active, gate_compress, project_out=True):
    """Mirror MiniMaxH3Attention.forward with split-RoPE query warping."""
    total = x.shape[0]
    qkv, _ = attn.qkv_proj(x)
    q, k, v = qkv.split(attn.local_inner_dim, dim=-1)
    q = q.view(total, attn.num_heads, attn.head_dim)
    k = k.view(total, attn.num_heads, attn.head_dim)
    v = v.view(total, attn.num_heads, attn.head_dim)
    q, k = module._apply_qk_norm(q, k, attn.q_norm, attn.k_norm, attn.head_dim)
    cos_sin_cache, _positions = rope_cache
    if cos_sin_cache.shape[-1] != 96:
        raise RuntimeError(f"G49: unexpected RoPE cache width {cos_sin_cache.shape[-1]}")
    cos48 = cos_sin_cache[:, :48]
    sin48 = cos_sin_cache[:, 48:]
    v_start = CTX.get("video_start")
    T = CTX.get("latent_t")
    P = CTX.get("frame_rows")
    if v_start is None or T is None or P is None:
        raise RuntimeError("G49: missing packed context for query warp")
    # STCD is computed on pre-RoPE (post qk-norm) queries.
    sem_mask = _stcd_mask(q, v_start, T, P)  # [H,D] bool
    # Spatial RoPE: frequency indices 16..47 correspond to h and w (16 each).
    _rotate_pair_subset(q, cos48, sin48, 16, 48)
    _rotate_pair_subset(k, cos48, sin48, 16, 48)
    # Query warp after spatial RoPE, before temporal RoPE.
    plan = STATE.get("plan")
    pd = _plan_devices(q.device)
    if plan is None or pd is None:
        raise RuntimeError("G49: active warp without plan")
    expected = int(plan["shape"][0]) * int(plan["shape"][1]) * int(plan["shape"][2])
    if int(pd["dst_local"].numel()) and int(pd["dst_local"].max().item()) >= (T * P):
        raise RuntimeError("G49: warp destination outside video rows")
    if int(pd["dst_local"].max().item()) >= expected:
        raise RuntimeError("G49: warp destination outside latent shape")
    dst = pd["dst_local"] + v_start
    src = pd["src_local"] + v_start
    if dst.numel():
        q_dst = q.index_select(0, dst)
        q_src = q.index_select(0, src)
        q_new = torch.where(sem_mask.unsqueeze(0), q_src, q_dst)
        q.index_copy_(0, dst, q_new.to(q.dtype))
    # Temporal RoPE: frequency indices 0..15.
    _rotate_pair_subset(q, cos48, sin48, 0, 16)
    _rotate_pair_subset(k, cos48, sin48, 0, 16)
    out = module._minimax_h3_attention_core_impl(
        attn,
        q,
        k,
        v,
        cu_seqlens=cu_seqlens,
        cu_seqlens_host=cu_seqlens_host,
        max_seqlen=max_seqlen,
        subblock_sparse_query_block_mask=subblock_sparse_query_block_mask,
        ulysses_active=ulysses_active,
        ring_active=ring_active,
        gate_compress=gate_compress,
    )
    out = out.reshape(total, attn.num_heads * attn.head_dim)
    # Mirror MiniMaxH3Attention.forward: after the core attention the real
    # layer runs out_proj (RowParallelLinear, inner_dim=7168 -> hidden=5376).
    # Without this projection the DiT block receives a 7168-wide tensor and
    # the guided forward fails at its first gated residual / MLP.
    if project_out:
        out, _ = attn.out_proj(out)
    return out, sem_mask


def patch_dit(module):
    """Install wrappers after the H3 DiT module has been imported."""
    if _ORIG:
        return
    attn_cls = module.MiniMaxH3Attention
    model_cls = module.MiniMaxH3DiTModel
    _ORIG["attn_forward"] = attn_cls.forward
    _ORIG["model_forward"] = model_cls.forward

    def model_forward(self, **kwargs):
        _set_forward_context(kwargs)
        step = int(CTX.get("step", 0))
        error = None
        try:
            return _ORIG["model_forward"](self, **kwargs)
        except BaseException as exc:
            error = repr(exc)
            raise
        finally:
            active_request = bool(STATE.get("active") and step < int(STATE.get("warp_steps", 0)))
            warped = int(STATE.get("warped_layers", {}).get(step, 0))
            fb = STATE.get("fallback_layers", {}).get(step, {})
            STATE["model_calls"] += 1
            if STATE.get("active") or STATE.get("spec") is not None:
                ev = {
                    "event": "qwerty_step_summary",
                    "step": step,
                    "arm": STATE.get("arm"),
                    "active_request": active_request,
                    "warped_layers": warped,
                    "required_layers": int(STATE.get("required_layers", REQUIRED_LAYERS_DEFAULT)),
                    "fallback_layers": int(sum(fb.values())),
                    "fallback_reasons": dict(sorted(fb.items())),
                    "plan_sha256": (STATE.get("plan") or {}).get("sha256"),
                    "guidance_sha256": _sha_file(Path(__file__).resolve()),
                    "guidance_version": GUIDANCE_VERSION,
                }
                if error is not None:
                    ev["forward_error"] = error
                _emit(ev)
                if error is None and STATE.get("requested_active") and STATE.get("config_error"):
                    raise RuntimeError(f"G49 technical failure: guidance requested but setup failed: {STATE['config_error']}")
                if error is None and active_request and warped < int(STATE.get("required_layers", REQUIRED_LAYERS_DEFAULT)):
                    STATE["technically_failed"] = True
                    raise RuntimeError(
                        f"G49 technical failure: guidance active but only {warped}/"
                        f"{int(STATE.get('required_layers', REQUIRED_LAYERS_DEFAULT))} layers warped at step {step}; "
                        f"fallback_reasons={dict(sorted(fb.items()))}"
                    )

    def attn_forward(self, x, *, rope_cache, cu_seqlens, cu_seqlens_host=None,
                     max_seqlen, subblock_sparse_query_block_mask=None,
                     ulysses_active=False, ring_active=False, x_prequant=None,
                     project_out=True):
        step = int(CTX.get("step", 0))
        active_request = bool(STATE.get("active") and step < int(STATE.get("warp_steps", WARP_STEPS_DEFAULT)))
        is_block = self.prefix.startswith("blocks.")
        ok = (
            STATE.get("active")
            and step < int(STATE.get("warp_steps", WARP_STEPS_DEFAULT))
            and rope_cache is not None
            and x_prequant is None
            and not ulysses_active
            and not ring_active
            and project_out
            and getattr(self, "hybrid", None) is None
            and self.prefix.startswith("blocks.")
            and x.device.type == "cuda"
            and self.num_heads == 56
            and x.shape[-1] == 5376
        )
        if not ok:
            # Count and explain silent-fallback candidates on block layers only
            # while the request should be guided.  Never raise in this branch:
            # the summary in model_forward turns zero/low counts into a clear
            # technical failure after the forward attempt.
            if active_request and is_block:
                reasons = []
                if STATE.get("active") is not True:
                    reasons.append("inactive")
                if step >= int(STATE.get("warp_steps", WARP_STEPS_DEFAULT)):
                    reasons.append("after_warp_steps")
                if rope_cache is None:
                    reasons.append("no_rope_cache")
                if x_prequant is not None:
                    reasons.append("x_prequant")
                if ulysses_active:
                    reasons.append("ulysses")
                if ring_active:
                    reasons.append("ring")
                if not project_out:
                    reasons.append("project_out_false")
                if getattr(self, "hybrid", None) is not None:
                    reasons.append("hybrid")
                if not is_block:
                    reasons.append("non_block_prefix")
                if x.device.type != "cuda":
                    reasons.append("not_cuda")
                if self.num_heads != 56:
                    reasons.append("num_heads")
                if x.shape[-1] != 5376:
                    reasons.append("hidden_width")
                if not reasons:
                    reasons.append("other_guard")
                fb = STATE["fallback_layers"].setdefault(step, {})
                for r in reasons:
                    fb[r] = int(fb.get(r, 0)) + 1
            return _ORIG["attn_forward"](
                self,
                x,
                rope_cache=rope_cache,
                cu_seqlens=cu_seqlens,
                cu_seqlens_host=cu_seqlens_host,
                max_seqlen=max_seqlen,
                subblock_sparse_query_block_mask=subblock_sparse_query_block_mask,
                ulysses_active=ulysses_active,
                ring_active=ring_active,
                x_prequant=x_prequant,
                project_out=project_out,
            )
        # gate_compress only used by VSA sparse backends with a gate layer; dense
        # H3 has self.to_gate_compress == None.
        gate = None
        if getattr(self, "to_gate_compress", None) is not None:
            # Keep original path if this checkpoint/backend needs a compression gate.
            if active_request and is_block:
                fb = STATE["fallback_layers"].setdefault(step, {})
                fb["to_gate_compress"] = int(fb.get("to_gate_compress", 0)) + 1
            return _ORIG["attn_forward"](
                self,
                x,
                rope_cache=rope_cache,
                cu_seqlens=cu_seqlens,
                cu_seqlens_host=cu_seqlens_host,
                max_seqlen=max_seqlen,
                subblock_sparse_query_block_mask=subblock_sparse_query_block_mask,
                ulysses_active=ulysses_active,
                ring_active=ring_active,
                x_prequant=x_prequant,
                project_out=project_out,
            )
        t0 = time.time()
        out, sem_mask = _custom_forward(
            module,
            self,
            x,
            rope_cache,
            cu_seqlens,
            cu_seqlens_host,
            max_seqlen,
            subblock_sparse_query_block_mask,
            ulysses_active,
            ring_active,
            gate,
            project_out,
        )
        if is_block and active_request:
            STATE["warped_layers"][step] = int(STATE["warped_layers"].get(step, 0)) + 1
        # Log only the first DiT block once per denoising step.
        if self.prefix.startswith("blocks.0.") and step not in STATE["logged_mask"]:
            STATE["logged_mask"].add(step)
            frac = float(sem_mask.float().mean().item())
            pdlog = STATE.get("plan_dev") or {}
            _emit(
                {
                    "event": "qwerty_step",
                    "step": step,
                    "arm": STATE.get("arm"),
                    "warped": True,
                    "semantic_channel_fraction": round(frac, 6),
                    "semantic_channel_quantile": STATE.get("semantic_channel_quantile"),
                    "effective_warp_cells": STATE.get("effective_cells"),
                    "target_car_cells": STATE.get("target_car_cells"),
                    "hole_cells": STATE.get("hole_cells"),
                    "skipped_unseen_cells": STATE.get("skipped_unseen_cells"),
                    "warped_target_cells": int((pdlog.get("kind", torch.zeros(0, dtype=torch.long)) == 0).sum().item()) if pdlog else None,
                    "max_map_dist_tokens": STATE.get("max_map_dist_tokens"),
                    "first_block_seconds": round(time.time() - t0, 4),
                    "plan_sha256": STATE.get("plan", {}).get("sha256"),
                    "step_counter": STATE.get("model_calls", 0),
                    "guidance_sha256": _sha_file(Path(__file__).resolve()),
                    "guidance_version": GUIDANCE_VERSION,
                }
            )
        return out

    model_cls.forward = model_forward
    attn_cls.forward = attn_forward
    _emit(
        {
            "event": "patched",
            "module": module.__name__,
            "guidance_sha256": _sha_file(Path(__file__).resolve()),
        }
    )
