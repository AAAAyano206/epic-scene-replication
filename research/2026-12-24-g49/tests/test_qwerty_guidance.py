#!/usr/bin/env python3
"""Active-forward unit test for G49 qwerty_guidance (run on a CUDA host).

Uses a fake MiniMax-H3 DiT module whose attention core returns the (possibly
warped) queries reshaped to inner_dim=7168 and whose out_proj is a real
Linear(7168, 5376).  The fake original forward projects; a wrapper that omits
out_proj therefore returns 7168-wide output and fails the shape check, exactly
like the real H3 block.  Also verifies per-step warped-layer counts and that a
fully-fallback active request raises instead of silently producing a take.

Usage: python test_active_forward.py [path/to/qwerty_guidance.py]
"""
import importlib.util
import json
import sys
import tempfile
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn

GUIDE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1] / "h3" / "qwerty_guidance.py"
spec = importlib.util.spec_from_file_location("qwerty_guidance", GUIDE)
q = importlib.util.module_from_spec(spec)
spec.loader.exec_module(q)

torch.manual_seed(7)
T, P = 2, 1
TOTAL = T * P
H, D = 56, 128
INNER = H * D
HIDDEN = 5376
assert INNER == 7168 and INNER != HIDDEN
dev = torch.device("cuda")
tmp = Path(tempfile.mkdtemp(prefix="g49unit-"))
(tmp / "clips").mkdir()
(tmp / "logs").mkdir()
q.HOME = tmp
q.DEVICE = "unit"
np.savez(tmp / "warp-test.npz", dst_local=np.array([1], np.int32), src_local=np.array([0], np.int32),
         kind=np.array([0], np.uint8), latent_shape=np.array([T, P, 1], np.int32),
         map_dist_tok=np.array([0.25], np.float32))
(tmp / "clips" / "unit.json").write_text(json.dumps({
    "arm": "correct", "name": "unit", "plan": "warp-test.npz", "warp_steps": 5, "required_warped_layers": 2,
}))

class OutProj(nn.Module):
    """Same return convention as sglang RowParallelLinear: (output, bias)."""
    def __init__(self):
        super().__init__()
        self.lin = nn.Linear(INNER, HIDDEN, bias=False, dtype=torch.bfloat16).to(dev)

    def forward(self, x):
        return self.lin(x), None


shared_out = OutProj()
captured = []  # raw core outputs (before out_proj)


class QKV(nn.Module):
    def __init__(self):
        super().__init__()
        self.lin = nn.Linear(HIDDEN, 3 * INNER, bias=False, dtype=torch.bfloat16).to(dev)

    def forward(self, x):
        return self.lin(x), None


class FakeAttn(nn.Module):
    def __init__(self, prefix):
        super().__init__()
        self.prefix = prefix
        self.qkv_proj = QKV()
        self.num_heads = H
        self.head_dim = D
        self.local_inner_dim = INNER
        self.out_proj = shared_out
        self.q_norm = None
        self.k_norm = None
        self.hybrid = None
        self.to_gate_compress = None

    def forward(self, x, *, rope_cache, cu_seqlens, cu_seqlens_host=None, max_seqlen,
                subblock_sparse_query_block_mask=None, ulysses_active=False, ring_active=False,
                x_prequant=None, project_out=True):
        """Reference original forward (for fallback path): core is identity on q."""
        qkv, _ = self.qkv_proj(x)
        qq, _, _ = qkv.split(INNER, dim=-1)
        raw = qq.view(TOTAL, INNER)
        if not project_out:
            return raw
        out, _ = self.out_proj(raw)
        return out


def fake_apply_qk_norm(qq, kk, qn, kn, hd):
    # Real RMSNorm returns fresh tensors; clone here so the fake does too.
    return qq.clone(), kk.clone()


def fake_core(attn, qq, kk, vv, **kwargs):
    raw = qq.reshape(TOTAL, INNER).detach()
    captured.append(raw)
    return raw


class FakeModel(nn.Module):
    def __init__(self):
        super().__init__()
        self.attns = nn.ModuleList([FakeAttn("blocks.0.attn"), FakeAttn("blocks.1.attn")])

    def forward(self, **kw):
        x = kw["x"]
        fallback = bool(kw.get("test_force_fallback", False))
        R = kw["rope_cache_unit"]
        positions = kw["img_pos_for_infer_output_info"]["position_ids"]
        out = None
        for a in self.attns:
            out = a(x, rope_cache=(R, positions), cu_seqlens=None, max_seqlen=TOTAL,
                    x_prequant=(torch.empty(0, device=dev) if fallback else None))
        return out


class FakeModule:
    MiniMaxH3Attention = FakeAttn
    MiniMaxH3DiTModel = FakeModel
    _apply_qk_norm = staticmethod(fake_apply_qk_norm)
    _minimax_h3_attention_core_impl = staticmethod(fake_core)


q.patch_dit(FakeModule)
model = FakeModel().to(dev)
x = torch.randn(TOTAL, HIDDEN, dtype=torch.bfloat16, device=dev)
rope = torch.zeros(TOTAL, 96, dtype=torch.bfloat16, device=dev)
rope[:, :48] = 1.0  # cos=1, sin=0 (identity RoPE) for this shape test
pos = torch.arange(TOTAL, dtype=torch.long, device=dev)
ctx = {"img_pos_for_infer_output_info": {"position_ids": pos},
       "packed_seq_params": {"video_spans": [{"latent_shape": [T, P, 1]}]}}

q.reset_for_request()
assert q.STATE["active"] is True, "reset_for_request did not activate"
assert q.STATE["effective_cells"] == 1 and q.STATE["skipped_unseen_cells"] == 0
for step in range(14):
    captured.clear()
    out = model(x=x, rope_cache_unit=rope, **ctx)
    assert out.shape == (TOTAL, HIDDEN), f"step {step}: bad output shape {tuple(out.shape)}"
    if step < 5:
        assert len(captured) == 2, f"step {step}: expected 2 warped layers, got {len(captured)}"
        expected, _ = shared_out(captured[-1])
        assert torch.equal(out, expected), f"step {step}: output differs from out_proj(core)"
        assert captured[-1].shape[-1] == INNER
    else:
        assert len(captured) == 0, f"step {step}: expected fallback, got {len(captured)} warped layers"

lines = [json.loads(s) for s in (tmp / "logs" / "unit.qwerty.jsonl").read_text().splitlines()]
summaries = [e for e in lines if e["event"] == "qwerty_step_summary"]
assert len(summaries) == 14, len(summaries)
for step in range(5):
    assert summaries[step]["warped_layers"] == 2, summaries[step]
    assert summaries[step]["active_request"] is True
    assert summaries[step]["fallback_layers"] == 0
for step in range(5, 14):
    assert summaries[step]["warped_layers"] == 0, summaries[step]
    assert summaries[step]["active_request"] is False
assert all(e.get("guidance_version") for e in summaries)
steps = [e for e in lines if e["event"] == "qwerty_step"]
assert len(steps) == 5, len(steps)
assert all(e["warped"] for e in steps)
assert all(abs(e["semantic_channel_fraction"] - 0.25) < 1e-6 for e in steps), steps[:1]
assert all(e["effective_warp_cells"] == 1 and e["warped_target_cells"] == 1 for e in steps), steps[:1]

# Fallback must be loud: an active request where every block falls back raises.
q.reset_for_request()
failed = False
try:
    model(x=x, rope_cache_unit=rope, test_force_fallback=True, **ctx)
except RuntimeError as exc:
    failed = "G49 technical failure" in str(exc) and "0/2" in str(exc)
assert failed, "fully-fallback active forward did not raise technical failure"
lines = [json.loads(s) for s in (tmp / "logs" / "unit.qwerty.jsonl").read_text().splitlines()]
last = lines[-1]
assert last["event"] == "qwerty_step_summary" and last["warped_layers"] == 0
assert last["fallback_reasons"].get("x_prequant") == 2, last
print(json.dumps({"ok": True, "guide_sha256": q._sha_file(GUIDE), "shape_check": [INNER, HIDDEN],
                  "warped_steps": 5, "warped_layers_per_step": 2, "fallback_test": "raised",
                  "semantic_channel_fraction": 0.25, "effective_warp_cells": 1}, ensure_ascii=False))
