#!/usr/bin/env python3
"""Train the tiny explicit-physics readout encoder on source-frame labels.

Input latents are H3 VAE rows of the original 3D-rendered geometry clip (teacher
latent distribution, noise-augmented to mimic predicted-clean states at various
steps).  Labels: explicit instance/part/depth + pulse event maps.  NO target
generated frames, NO reference RGB pixels, NO original photographic footage.
Temporal alignment t_map[32] comes from the measured pulse probe / clip layout.
"""
from __future__ import annotations
import argparse, json, math, sys, time
from pathlib import Path
import numpy as np
import torch
import torch.nn.functional as F

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT / "h3"))
from encoder import PhysicsEncoder, LATENT_CHANNELS, GRID_T, GRID_H, GRID_W  # noqa


def build_targets(atlas, t_map):
    idx = torch.tensor(t_map, dtype=torch.long)
    a = np.load(atlas, allow_pickle=False)
    owner = torch.from_numpy(a["owner"].astype(np.int64))[idx]
    part = torch.from_numpy(a["part"].astype(np.int64))[idx]
    depth = torch.from_numpy(a["depth"].astype(np.float32))[idx]
    events = torch.from_numpy(a["events"].astype(np.float32))[idx]
    return {"owner": owner, "part": part, "depth": depth, "events": events}


def metrics(out, tgt):
    own = out["owner"].argmax(-1)
    acc = float((own == tgt["owner"]).float().mean())
    fg = tgt["owner"] > 0
    fg_acc = float((own[fg] == tgt["owner"][fg]).float().mean()) if bool(fg.any()) else 0.0
    iou = {}
    for k, name in ((1, "car"), (2, "vault")):
        a = (own == k); b = (tgt["owner"] == k)
        iou[name] = float((a & b).sum()) / max(1, int((a | b).sum()))
    part = out["part"].argmax(-1)
    part_acc = float((part[fg] == tgt["part"][fg]).float().mean()) if bool(fg.any()) else 0.0
    depth_mae = float((out["depth"].sigmoid()[fg] - tgt["depth"][fg]).abs().mean()) if bool(fg.any()) else 0.0
    return {"owner_acc": round(acc, 4), "fg_owner_acc": round(fg_acc, 4), "iou_car": round(iou["car"], 4), "iou_vault": round(iou["vault"], 4), "part_acc_fg": round(part_acc, 4), "depth_mae": round(depth_mae, 4)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", required=True)
    ap.add_argument("--atlas", default=str(HERE / "atlas_24x42.npz"))
    ap.add_argument("--out", default=str(HERE / "encoder.pt"))
    ap.add_argument("--epochs", type=int, default=350)
    ap.add_argument("--seed", type=int, default=4801)
    ap.add_argument("--channels", type=int, default=64)
    ap.add_argument("--hidden", type=int, default=96)
    ap.add_argument("--holdout", default="8,9,10,11,22,23,24,25")
    ap.add_argument("--tmap", default="")
    ap.add_argument("--device", default="cpu")
    a = ap.parse_args()
    torch.manual_seed(a.seed); np.random.seed(a.seed)
    dev = torch.device(a.device)
    rows = np.load(a.rows, allow_pickle=False)["rows"].astype(np.float32)
    t = 32; h = 24; w = 42
    assert rows.size == t * h * w * LATENT_CHANNELS
    z = torch.from_numpy(rows.reshape(t, h, w, LATENT_CHANNELS))
    if a.tmap:
        t_map = json.loads(Path(a.tmap).read_text())["latent_to_frame"]
    else:
        t_map = [min(106, 17 * (i // 5) + 4 * (i % 5)) for i in range(32)]
    assert len(t_map) == 32
    hold = set(int(x) for x in a.holdout.split(",") if x.strip() != "")
    train_idx = [i for i in range(t) if i not in hold]
    hold_idx = [i for i in sorted(hold)]
    tgt = build_targets(a.atlas, t_map)
    # inverse-frequency class weights, mildly softened; fixed, not tuned on generation.
    count = torch.bincount(tgt["owner"][train_idx].reshape(-1), minlength=3).float()
    cw = (count.sum() / (3.0 * count)).clamp(0.35, 3.0)
    tgt["owner_weight"] = cw
    m = PhysicsEncoder(channels=a.channels, hidden=a.hidden).to(dev)
    opt = torch.optim.AdamW(m.parameters(), lr=2.2e-3, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=a.epochs)
    t0 = time.time()
    if dev.type == "cuda":
        torch.cuda.reset_peak_memory_stats(dev)
    def batch(idx, training):
        x = z[idx].to(dev)
        if training:
            sig = float(torch.empty(1).uniform_(0.02, 0.35).item())
            x = x + sig * torch.randn_like(x)
        tg = {k: (v[idx].to(dev) if v.dim() > 0 and int(v.shape[0]) == t else v.to(dev)) for k, v in tgt.items()}
        ti = torch.tensor(idx, device=dev, dtype=torch.long).unsqueeze(0)
        out = m(x.unsqueeze(0), t_idx=ti); out = {k: v[0] for k, v in out.items()}
        loss, parts = __import__("encoder").physics_energy(out, tg)
        return loss, out, tg, parts
    for ep in range(a.epochs):
        m.train(); opt.zero_grad(set_to_none=True)
        # split train frames into 2 batches for a bit of SGD noise; deterministic order rotation
        perm = train_idx[ep % 5:] + train_idx[:ep % 5]
        loss_tot = 0.0
        for bi in (perm[: len(perm)//2], perm[len(perm)//2:]):
            loss, _, _, _ = batch(bi, True)
            (loss / 2).backward()
            loss_tot += float(loss.detach()) / 2
        torch.nn.utils.clip_grad_norm_(m.parameters(), 2.0)
        opt.step(); sched.step()
        if ep % 25 == 0 or ep == a.epochs - 1:
            print(f"ep {ep} loss {loss_tot:.4f} elapsed {time.time()-t0:.1f}s", flush=True)
    m.eval()
    res = {}
    with torch.no_grad():
        for split, idx in (("train", train_idx), ("holdout", hold_idx)):
            loss, out, tg, parts = batch(idx, False)
            res[split] = {"energy": round(float(loss), 5), **metrics(out, tg)}
            # robustness to latent noise like model's x0_hat
            for sig in (0.10, 0.25):
                xs = z[idx].to(dev) + sig * torch.randn(len(idx), h, w, LATENT_CHANNELS, device=dev)
                ti = torch.tensor(idx, device=dev, dtype=torch.long).unsqueeze(0)
                outn = m(xs.unsqueeze(0), t_idx=ti); outn = {k: v[0] for k, v in outn.items()}
                r = metrics(outn, tg)
                res[split][f"noise{sig}_fg_acc"] = r["fg_owner_acc"]
                res[split][f"noise{sig}_iou_vault"] = r["iou_vault"]
        if a.device == "cpu":
            pass
        # encode training metadata
        cfg = dict(channels=a.channels, hidden=a.hidden, grid_t=t, grid_h=h, grid_w=w, seed=a.seed, epochs=a.epochs, t_map=t_map, holdout=sorted(hold), train_idx=train_idx, holdout_idx=hold_idx, class_weights=[float(x) for x in cw], owner_accuracy=res, args=vars(a), model="PhysicsEncoder(g48-explicit-readout-v1)", runtime={"device": str(dev), "device_name": (torch.cuda.get_device_name(dev) if dev.type == "cuda" else str(dev)), "torch": torch.__version__, "cuda": torch.version.cuda, "elapsed_s": round(time.time() - t0, 3), "peak_mem_mb": (round(torch.cuda.max_memory_allocated(dev) / 1048576.0, 2) if dev.type == "cuda" else None)})
        train_pack = {"state_dict": m.state_dict(), "config": cfg, "targets": {
            "owner": tgt["owner"].cpu(), "part": tgt["part"].cpu(), "depth": tgt["depth"].cpu().float(), "events": tgt["events"].cpu().float(), "owner_weight": tgt["owner_weight"].cpu().float()}}
        torch.save(train_pack, a.out)
        js = Path(a.out).with_suffix(".json"); js.write_text(json.dumps(cfg, ensure_ascii=False, indent=2))
        print("saved", a.out, Path(a.out).stat().st_size, "metrics", json.dumps(res, ensure_ascii=False))

if __name__ == "__main__":
    main()
