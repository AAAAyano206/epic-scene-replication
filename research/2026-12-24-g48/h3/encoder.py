"""Tiny explicit-physics readout encoder for H3 latent rows (G48)."""
from __future__ import annotations
import torch
import torch.nn as nn
import torch.nn.functional as F

LATENT_CHANNELS = 96
GRID_T, GRID_H, GRID_W = 32, 24, 42
OWNER_CLASSES = 3   # background / police car / vault
PART_CLASSES = 5    # wheel / door panel / body shell / glass / not-foreground
EVENT_CLASSES = 3   # source-frame contact / damage / impulse (soft coverage)


class PhysicsEncoder(nn.Module):
    def __init__(self, channels: int = 64, hidden: int = 96):
        super().__init__()
        self.channels = channels
        self.hidden = hidden
        self.time = nn.Embedding(GRID_T, channels)
        self.in1 = nn.Conv2d(LATENT_CHANNELS, channels, 3, padding=1)
        self.n1 = nn.GroupNorm(8, channels)
        self.in2 = nn.Conv2d(channels, channels, 3, padding=1)
        self.n2 = nn.GroupNorm(8, channels)
        self.in3 = nn.Conv2d(channels, channels, 3, padding=1)
        self.n3 = nn.GroupNorm(8, channels)
        def head(out):
            return nn.Sequential(nn.Conv2d(channels, hidden, 1), nn.SiLU(), nn.Conv2d(hidden, out, 1))
        self.owner = head(OWNER_CLASSES)
        self.part = head(PART_CLASSES)
        self.depth = head(1)
        self.events = head(EVENT_CLASSES)

    def forward(self, x: torch.Tensor, t_idx: torch.LongTensor | None = None) -> dict[str, torch.Tensor]:
        # x: [B, T, H, W, 96], the H3 packed-latent layout; t_idx [B,T] absolute cells
        if x.ndim != 5 or tuple(x.shape[2:4]) != (GRID_H, GRID_W) or x.shape[-1] != LATENT_CHANNELS:
            raise ValueError(f"PhysicsEncoder bad input shape {tuple(x.shape)}")
        B, T, H, W, C = x.shape
        if t_idx is None:
            t_idx = torch.arange(T, device=x.device).unsqueeze(0).expand(B, T)
        t_idx = t_idx.to(x.device).long()
        assert tuple(t_idx.shape) == (B, T)
        f = x.permute(0, 1, 4, 2, 3).reshape(B * T, C, H, W)
        f = F.silu(self.n1(self.in1(f)))
        te = self.time.weight[t_idx].reshape(B * T, -1, 1, 1).expand(B * T, -1, H, W)
        f = f + te
        f = F.silu(self.n2(self.in2(f)))
        f = f + F.silu(self.n3(self.in3(f)))
        def out(h):
            y = h(f).reshape(B, T, -1, H, W).permute(0, 1, 3, 4, 2)
            return y
        return {
            "owner": out(self.owner),
            "part": out(self.part),
            "depth": out(self.depth).squeeze(-1),
            "events": out(self.events),
        }


def physics_energy(out: dict[str, torch.Tensor], targets: dict[str, torch.Tensor], weights: dict[str, float] | None = None):
    """Differentiable energy between readout fields and source-frame physics.

    targets: owner [T,H,W] long; part [T,H,W] long; depth [T,H,W] in 0..1;
             events [T,H,W,3] in 0..1; owner_weight [T,H,W] optional.
    Returns (scalar loss, parts_dict). No reference latent distance and no RGB loss.
    """
    w = {"owner": 1.0, "part": 0.35, "depth": 0.25, "events": 0.5}
    if weights:
        w.update(weights)
    own = out["owner"]
    T, H, W, _ = own.shape
    own_t = targets["owner"]
    cw = targets.get("owner_weight")
    if cw is not None:
        cw = cw.to(device=own.device, dtype=own.dtype)
    loss_owner = F.cross_entropy(own.reshape(-1, OWNER_CLASSES), own_t.reshape(-1), weight=cw)
    loss_part = F.cross_entropy(out["part"].reshape(-1, PART_CLASSES), targets["part"].reshape(-1))
    valid = own_t > 0
    if bool(valid.any()):
        loss_depth = F.smooth_l1_loss(out["depth"][valid], targets["depth"][valid].to(device=own.device, dtype=own.dtype), beta=0.05)
    else:
        loss_depth = out["depth"].sum() * 0.0
    ev = out["events"]
    loss_events = F.binary_cross_entropy_with_logits(ev.reshape(-1, EVENT_CLASSES), targets["events"].reshape(-1, EVENT_CLASSES).to(device=own.device, dtype=own.dtype))
    total = w["owner"] * loss_owner + w["part"] * loss_part + w["depth"] * loss_depth + w["events"] * loss_events
    parts = {"owner": float(loss_owner.detach()), "part": float(loss_part.detach()), "depth": float(loss_depth.detach()), "events": float(loss_events.detach())}
    return total, parts
