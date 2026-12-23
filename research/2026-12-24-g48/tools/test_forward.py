#!/usr/bin/env python3
"""Counterfactual and scheduler-convention checks for G48 learned condition paths."""
import json, sys
from pathlib import Path
import numpy as np
import torch
HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "h3"))
from adapter import PhysicsConditionAdapter, GRID_T, GRID_H, GRID_W, LATENT_CHANNELS
from encoder import PhysicsEncoder

def main():
    rows = torch.from_numpy(np.load(ROOT / "artifacts/encoded-7.npz")["rows"].reshape(GRID_T, GRID_H, GRID_W, LATENT_CHANNELS).astype(np.float32))
    ck = torch.load(ROOT / "h3/adapter.pt", map_location="cpu", weights_only=False)
    cond = ck["targets"]["conditions"].float()
    cfg = ck["config"]
    m = PhysicsConditionAdapter(channels=cfg["channels"], hidden=cfg["hidden"]); m.load_state_dict(ck["state_dict"]); m.eval()
    res = {}
    # 1. Absolute time index: subset forward must equal full forward at the same cells.
    idx = torch.tensor([2, 7, 9, 12, 19, 23, 28, 31])
    sig = 0.5
    with torch.no_grad():
        full = m(rows[None], cond[None], torch.tensor(sig))[0]
        sub = m(rows[idx][None], cond[idx][None], torch.tensor(sig), t_idx=idx[None])[0]
    diff = float((sub - full[idx]).abs().max())
    res["time_index_subset_max_abs_diff"] = diff
    assert diff < 1e-4, diff
    # 2. Fresh zero-init head: no residual before training.
    m0 = PhysicsConditionAdapter(channels=cfg["channels"], hidden=cfg["hidden"]).eval()
    with torch.no_grad():
        o0 = m0(rows[None], cond[None], torch.tensor(sig))
    res["zero_init_absmax"] = float(o0.abs().max())
    assert res["zero_init_absmax"] == 0.0
    # 3. Same noise/state, shuffled vs intact vs zero conditions must differ.
    torch.manual_seed(99)
    eps = torch.randn_like(rows)
    xt = (1 - sig) * rows + sig * eps
    with torch.no_grad():
        v_ok = m(xt[None], cond[None], torch.tensor(sig))[0]
        v_sh = m(xt[None], torch.roll(cond, 7, 0)[None], torch.tensor(sig))[0]
        v_zr = m(xt[None], torch.zeros_like(cond)[None], torch.tensor(sig))[0]
    d_sh = float((v_sh - v_ok).square().mean().sqrt())
    d_zr = float((v_zr - v_ok).square().mean().sqrt())
    res["cond_shuffle_v_rms_diff"] = d_sh
    res["cond_zero_v_rms_diff"] = d_zr
    res["cond_shuffle_per_frame_rms_diff"] = [round(float(x), 5) for x in (v_sh - v_ok).square().mean(dim=(1, 2, 3)).sqrt().tolist()]
    assert d_sh > 1e-3 and d_zr > 1e-3
    # 4. H3 scheduler convention: state=(1-sigma)x0+sigma*eps; x0=state+sigma*v -> v=x0-eps.
    for s in [0.9798, 0.84, 0.55, 0.146]:
        x = (1 - s) * rows + s * eps
        v_t = (rows - x) / s
        res.setdefault("scheduler_check", []).append({"sigma": s, "v_minus_x0eps_maxerr": float((v_t - (rows - eps)).abs().max())})
        assert res["scheduler_check"][-1]["v_minus_x0eps_maxerr"] < 1e-3
    # 5. PRS encoder time index subset equality.
    ec = torch.load(ROOT / "h3/encoder.pt", map_location="cpu", weights_only=False)
    ecfg = ec["config"]
    e = PhysicsEncoder(channels=ecfg["channels"], hidden=ecfg["hidden"]); e.load_state_dict(ec["state_dict"]); e.eval()
    with torch.no_grad():
        with torch.inference_mode(False), torch.no_grad():
            of = e(rows[None]); os_ = e(rows[idx][None], t_idx=idx[None])
    dd = float((os_["owner"] - of["owner"][:, idx]).abs().max())
    res["encoder_time_index_subset_max_abs_diff"] = dd
    assert dd < 1e-4, dd
    out = ROOT / "artifacts/test-forward.json"
    out.write_text(json.dumps(res, indent=2, ensure_ascii=False))
    print(json.dumps(res, ensure_ascii=False)[:800])

if __name__ == "__main__":
    main()
