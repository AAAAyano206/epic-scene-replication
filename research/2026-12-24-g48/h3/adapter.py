"""Forward physics-condition adapter (CPFA): explicit maps -> learned features -> x0 residual."""
from __future__ import annotations
import math
import torch
import torch.nn as nn
import torch.nn.functional as F

LATENT_CHANNELS = 96
COND_CHANNELS = 12  # owner3 + part5 + depth1 + events3
GRID_T, GRID_H, GRID_W = 32, 24, 42
CANONICAL_SIGMAS = None


class PhysicsConditionAdapter(nn.Module):
    def __init__(self, channels: int = 64, hidden: int = 96):
        super().__init__()
        self.channels = channels
        self.cond = nn.Sequential(
            nn.Conv2d(COND_CHANNELS, channels, 3, padding=1), nn.GroupNorm(8, channels), nn.SiLU(),
            nn.Conv2d(channels, channels, 3, padding=1), nn.GroupNorm(8, channels), nn.SiLU(),
        )
        self.latent = nn.Sequential(
            nn.Conv2d(LATENT_CHANNELS, channels, 3, padding=1), nn.GroupNorm(8, channels), nn.SiLU(),
        )
        self.time = nn.Embedding(GRID_T, channels)
        self.fuse = nn.Sequential(
            nn.Conv2d(channels * 2 + 2, channels, 3, padding=1), nn.GroupNorm(8, channels), nn.SiLU(),
            nn.Conv2d(channels, hidden, 1), nn.SiLU(), nn.Conv2d(hidden, LATENT_CHANNELS, 1),
        )
        # zero-init final projection: adapter starts as identity/no residual
        nn.init.zeros_(self.fuse[-1].weight); nn.init.zeros_(self.fuse[-1].bias)

    def forward(self, noisy_rows: torch.Tensor, cond_rows: torch.Tensor, sigma: torch.Tensor, t_idx: torch.LongTensor | None = None):
        """noisy_rows [B,T,H,W,96] (current sampler target rows), cond_rows [B,T,H,W,12],
        sigma scalar tensor, t_idx [B,T] or [T] actual latent cell indices (absolute
        position embedding).  Returns predicted conditional velocity residual.
        Variable temporal subsets (train/val batches) MUST pass t_idx; never reshape
        the embedding table to the batch length."""
        B, T, H, W, C = noisy_rows.shape
        assert tuple(cond_rows.shape) == (B, T, H, W, COND_CHANNELS)
        if t_idx is None:
            t_idx = torch.arange(T, device=noisy_rows.device).unsqueeze(0).expand(B, T)
        t_idx = t_idx.to(noisy_rows.device).long()
        assert tuple(t_idx.shape) == (B, T)
        x = noisy_rows.permute(0, 1, 4, 2, 3).reshape(B * T, C, H, W)
        c = cond_rows.permute(0, 1, 4, 2, 3).reshape(B * T, COND_CHANNELS, H, W)
        hc = self.cond(c)
        hx = self.latent(x)
        te = self.time.weight[t_idx].reshape(B * T, -1, 1, 1).expand(B * T, -1, H, W)
        sg = sigma.reshape(1, 1, 1, 1).expand(B * T, 1, H, W) if torch.is_tensor(sigma) else torch.full((B * T, 1, H, W), float(sigma), device=x.device, dtype=x.dtype)
        zeros = torch.zeros_like(sg)
        f = torch.cat([hc, hx + te, sg, zeros], dim=1)
        out = self.fuse(f).reshape(B, T, -1, H, W).permute(0, 1, 3, 4, 2)
        return out  # predicted clean-x0 residual in latent row space


def make_cond_tensor(atlas, t_map):
    """Build [T,H,W,12] condition tensor from source atlas (owner/part/depth/events)."""
    import numpy as np
    a = np.load(atlas, allow_pickle=False)
    idx = np.array(t_map, dtype=np.int64)
    owner = a["owner"].astype(np.int64)[idx]
    part = a["part"].astype(np.int64)[idx]
    depth = a["depth"].astype(np.float32)[idx]
    events = a["events"].astype(np.float32)[idx]
    T, H, W = owner.shape
    o = np.eye(3, dtype=np.float32)[owner]
    p = np.eye(5, dtype=np.float32)[part]
    c = np.concatenate([o, p, depth[..., None], events], axis=-1)
    return torch.from_numpy(c.astype(np.float32))
