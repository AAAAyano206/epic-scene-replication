#!/usr/bin/env python3
"""Train forward physics-condition adapter against source H3 latents (flow-matching)."""
from __future__ import annotations
import argparse, json, sys, time
from pathlib import Path
import numpy as np
import torch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "h3"))
from adapter import PhysicsConditionAdapter, make_cond_tensor, GRID_T, GRID_H, GRID_W, LATENT_CHANNELS  # noqa

def sigma_schedule(steps=14, flow_shift=3.8):
    # Verbatim from runtime/.../minimax_h3/time_request.py::minimax_h3_time_shift_sigmas
    # base = linspace(1,0,steps+1); shifted = shift*base/(1+(shift-1)*base)
    base = [1.0 - i / steps for i in range(steps + 1)]
    return [flow_shift * b / (1 + (flow_shift - 1) * b) for b in base]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", required=True)
    ap.add_argument("--atlas", default=str(HERE / "atlas_24x42.npz"))
    ap.add_argument("--out", default=str(HERE / "adapter.pt"))
    ap.add_argument("--epochs", type=int, default=500)
    ap.add_argument("--seed", type=int, default=4842)
    ap.add_argument("--channels", type=int, default=64)
    ap.add_argument("--hidden", type=int, default=96)
    ap.add_argument("--holdout", default="8,9,10,11,22,23,24,25")
    ap.add_argument("--tmap", default="")
    ap.add_argument("--device", default="cpu")
    ap.add_argument("--shuffle-cond", action="store_true", help="ablation: permute condition tensors along T, keeping latents and t_idx fixed")
    a = ap.parse_args()
    torch.manual_seed(a.seed); np.random.seed(a.seed)
    dev = torch.device(a.device)
    z = torch.from_numpy(np.load(a.rows, allow_pickle=False)["rows"].astype(np.float32).reshape(GRID_T, GRID_H, GRID_W, LATENT_CHANNELS))
    if a.tmap:
        t_map = json.loads(Path(a.tmap).read_text())["latent_to_frame"]
    else:
        t_map = [min(106, 17 * (i // 5) + 4 * (i % 5)) for i in range(GRID_T)]
    cond_all = make_cond_tensor(a.atlas, t_map)
    cond_perm = None
    if a.shuffle_cond:
        g = torch.Generator().manual_seed(a.seed + 1)
        cond_perm = torch.randperm(GRID_T, generator=g).tolist()
        cond_all = cond_all[cond_perm].contiguous()
    hold = set(int(x) for x in a.holdout.split(",") if x.strip())
    train_idx = [i for i in range(GRID_T) if i not in hold]
    hold_idx = sorted(hold)
    sigmas = sigma_schedule()
    m = PhysicsConditionAdapter(channels=a.channels, hidden=a.hidden).to(dev)
    opt = torch.optim.AdamW(m.parameters(), lr=1.5e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=a.epochs)
    t0 = time.time()
    if dev.type == "cuda":
        torch.cuda.reset_peak_memory_stats(dev)
    def run_step(idx, training):
        x0 = z[idx].to(dev)
        c = cond_all[idx].to(dev)
        # H3 denoise_loop: state_next=(1-sigma_next)*x0+sigma_next*eps,
        # x0 = state + sigma*velocity  =>  state=(1-sigma)*x0+sigma*eps.
        sig = float(sigmas[int(torch.randint(0, 14, (1,)).item())]) if training else float(sigmas[7])
        sig = max(sig, 0.02)
        eps = torch.randn_like(x0) if training else torch.randn_like(x0)  # fixed across eval call by manual_seed below
        xt = (1.0 - sig) * x0 + sig * eps
        ti = torch.tensor(idx, device=dev, dtype=torch.long).unsqueeze(0)
        pred = m(xt.unsqueeze(0), c.unsqueeze(0), torch.tensor(sig, device=dev), t_idx=ti)[0]
        # H3 raw positive velocity = (x0-xt)/sig = x0-eps
        v_tgt = (x0 - xt) / sig
        # weight loss per sigma? normalized velocity MSE, then reported x0-like error = sig*resid
        loss = ((pred - v_tgt) ** 2).mean()
        return loss, pred, v_tgt, x0, xt, sig
    for ep in range(a.epochs):
        m.train(); opt.zero_grad(set_to_none=True)
        perm = train_idx[ep % 5:] + train_idx[:ep % 5]
        tot = 0.0
        for bi in (perm[: len(perm)//2], perm[len(perm)//2:]):
            loss, *_ = run_step(bi, True)
            (loss / 2).backward(); tot += float(loss.detach()) / 2
        torch.nn.utils.clip_grad_norm_(m.parameters(), 1.0)
        opt.step(); sched.step()
        if ep % 50 == 0 or ep == a.epochs - 1:
            print(f"ep {ep} loss {tot:.5f} elapsed {time.time()-t0:.1f}s", flush=True)
    m.eval(); res = {}
    with torch.no_grad():
        torch.manual_seed(a.seed)
        for split, idx in (("train", train_idx), ("holdout", hold_idx)):
            x0 = z[idx].to(dev); c = cond_all[idx].to(dev)
            vals = []
            for si, sig in enumerate([sigmas[1], sigmas[4], sigmas[7], sigmas[9], sigmas[11], sigmas[13]]):
                torch.manual_seed(a.seed + si + sum(idx))
                eps = torch.randn_like(x0)
                xt = (1.0 - sig) * x0 + sig * eps
                ti = torch.tensor(idx, device=dev, dtype=torch.long).unsqueeze(0)
                pred = m(xt.unsqueeze(0), c.unsqueeze(0), torch.tensor(sig, device=dev), t_idx=ti)[0]
                x0_pred = xt + sig * pred
                vals.append({"sigma": round(sig, 3), "x0_rmse": round(float((x0_pred - x0).square().mean().sqrt().item()), 5), "v_cos": round(float(torch.nn.functional.cosine_similarity(pred.flatten(), ((x0-xt)/sig).flatten(), dim=0).item()), 4), "pred_rms": round(float(pred.square().mean().sqrt().item()), 5)})
            res[split] = vals
    cfg = dict(channels=a.channels, hidden=a.hidden, grid_t=GRID_T, grid_h=GRID_H, grid_w=GRID_W, seed=a.seed, epochs=a.epochs, t_map=t_map, holdout=sorted(hold), train_idx=train_idx, holdout_idx=hold_idx, validation=res, args=vars(a), model="PhysicsConditionAdapter(g48-forward-v1)", cond_shuffle_perm=cond_perm, runtime={"device": str(dev), "device_name": (torch.cuda.get_device_name(dev) if dev.type == "cuda" else str(dev)), "torch": torch.__version__, "cuda": torch.version.cuda, "elapsed_s": round(time.time() - t0, 3), "peak_mem_mb": (round(torch.cuda.max_memory_allocated(dev) / 1048576.0, 2) if dev.type == "cuda" else None)})
    torch.save({"state_dict": m.state_dict(), "config": cfg, "targets": {"conditions": cond_all, "t_map": torch.tensor(t_map)}, "targets_x": z}, a.out)
    Path(a.out).with_suffix(".json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2))
    print("saved", a.out, Path(a.out).stat().st_size, json.dumps(res, ensure_ascii=False))

if __name__ == "__main__":
    main()
