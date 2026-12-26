#!/usr/bin/env python3
"""Learn a reciprocal neural BRDF from measured direction/reflectance rows.

Usage:
    python brdf.py INPUT.npz OUTPUT_DIR --steps 1200 --seed 37

INPUT.npz must contain float arrays ``wi``, ``wo`` and ``rgb`` of shape
``(N, 3)``.  ``wi`` and ``wo`` are local directions in a frame whose surface
normal is +Z, both pointing away from the surface.  ``rgb`` is the linear
reflectance observed for that pair.  Several incident directions may be present.

Only numpy, torch and PIL are used (plus the Python standard library).

Outputs written below OUTPUT_DIR:
    metrics.json              quantitative results, split and configuration
    weights.pt                model state dict, buffers and feature metadata
    predictions_val.npz       held-out rows + neural and baseline predictions
    preview_light_a.png       sphere rendered with the learned model, setup A
    preview_light_b.png       sphere rendered with the learned model, setup B

Holdout is grouped by incident direction: directions are clustered on the
sphere (greedy angular clustering, ``--group-deg``) and whole groups are
assigned to train or validation using ``--seed``.  If fewer than two incident
groups exist, the code falls back to grouping by outgoing direction and marks
that in the metrics; no individual row is ever split within a group.

The ten angular features are all symmetric under exchanging wi and wo, so the
network's prediction is reciprocal by construction: f(wi, wo) = f(wo, wi).
"""

from __future__ import annotations

import argparse
import json
import math
import time
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch import nn
from torch.nn import functional as F

FEATURE_NAMES = (
    "cos_i_plus_cos_o",
    "cos_i_times_cos_o",
    "abs_cos_i_minus_cos_o",
    "sqrt_cos_i_cos_o",
    "min_cos_i_cos_o",
    "max_cos_i_cos_o",
    "cos_half_vector",
    "wi_dot_wo",
    "tangent_azimuth_cos",
    "cos_2_azimuth",
)
N_FEATURES = len(FEATURE_NAMES)
EPS = 1e-8

LIGHTING_SETUPS = {
    "light_a": {
        "description": "single white key light from upper left",
        "lights": [
            {"direction": [-0.45, 0.55, 0.70], "color": [1.0, 1.0, 1.0], "intensity": 1.0}
        ],
    },
    "light_b": {
        "description": "three colored lights: warm key, cool fill, violet rim",
        "lights": [
            {"direction": [0.55, 0.45, 0.55], "color": [1.0, 0.72, 0.45], "intensity": 0.9},
            {"direction": [-0.60, 0.10, 0.55], "color": [0.25, 0.50, 1.0], "intensity": 0.7},
            {"direction": [0.0, -0.55, 0.60], "color": [0.85, 0.45, 1.0], "intensity": 0.5},
        ],
    },
}


# ---------------------------------------------------------------------------
# Angular features and data handling (numpy only)
# ---------------------------------------------------------------------------


def reciprocal_features(wi, wo):
    """Ten angular features that are invariant under exchanging wi and wo.

    The local frame is assumed to have normal +Z.  Tangential azimuth
    information enters only through cos(phi) and cos(2*phi), which are even
    under swapping the two directions.  Consequently MLP(Phi(wi, wo)) is a
    reciprocal function by construction.
    """
    wi = np.asarray(wi, dtype=np.float64)
    wo = np.asarray(wo, dtype=np.float64)
    if wi.shape != wo.shape or wi.ndim != 2 or wi.shape[1] != 3:
        raise ValueError("wi and wo must have the same shape (N, 3)")
    ci = np.clip(wi[:, 2], 0.0, 1.0)
    co = np.clip(wo[:, 2], 0.0, 1.0)
    lo = np.minimum(ci, co)
    hi = np.maximum(ci, co)
    h = wi + wo
    hn = np.maximum(np.linalg.norm(h, axis=1), EPS)
    cos_half = np.clip(h[:, 2] / hn, 0.0, 1.0)
    dot = np.clip(np.sum(wi * wo, axis=1), -1.0, 1.0)

    ti = wi[:, :2]
    to = wo[:, :2]
    ni = np.linalg.norm(ti, axis=1)
    no = np.linalg.norm(to, axis=1)
    valid_azimuth = (ni > 1e-7) & (no > 1e-7)
    cos_phi = np.sum(ti * to, axis=1) / np.maximum(ni * no, EPS)
    cos_phi = np.where(valid_azimuth, np.clip(cos_phi, -1.0, 1.0), 0.0)
    cos_2phi = 2.0 * cos_phi * cos_phi - 1.0

    features = np.stack(
        [
            ci + co,
            ci * co,
            np.abs(ci - co),
            np.sqrt(np.clip(ci * co, 0.0, 1.0)),
            lo,
            hi,
            cos_half,
            dot,
            cos_phi,
            cos_2phi,
        ],
        axis=1,
    )
    return np.ascontiguousarray(features, dtype=np.float32)


def load_dataset(path):
    """Load and validate an NPZ with wi, wo, rgb arrays of shape (N, 3)."""
    with np.load(path, allow_pickle=False) as data:
        missing = [k for k in ("wi", "wo", "rgb") if k not in data.files]
        if missing:
            raise ValueError("NPZ is missing required arrays: " + ", ".join(missing))
        wi = np.asarray(data["wi"], dtype=np.float64)
        wo = np.asarray(data["wo"], dtype=np.float64)
        rgb = np.asarray(data["rgb"], dtype=np.float64)

    for name, arr in (("wi", wi), ("wo", wo), ("rgb", rgb)):
        if arr.ndim != 2 or arr.shape[1] != 3:
            raise ValueError(f"{name} must have shape (N, 3), got {arr.shape}")
    if not (len(wi) == len(wo) == len(rgb)):
        raise ValueError("wi, wo and rgb must have the same number of rows")
    n_input = len(wi)
    if n_input < 4:
        raise ValueError("need at least four usable rows to train and validate")

    finite = (
        np.isfinite(wi).all(axis=1)
        & np.isfinite(wo).all(axis=1)
        & np.isfinite(rgb).all(axis=1)
    )
    safe_wi = np.where(np.isfinite(wi), wi, 0.0)
    safe_wo = np.where(np.isfinite(wo), wo, 0.0)
    norm_i = np.linalg.norm(safe_wi, axis=1)
    norm_o = np.linalg.norm(safe_wo, axis=1)
    keep = finite & (norm_i > 1e-8) & (norm_o > 1e-8)
    dropped = int((~keep).sum())
    wi = wi[keep] / norm_i[keep, None]
    wo = wo[keep] / norm_o[keep, None]
    rgb = rgb[keep]
    n_negative = int((rgb < 0.0).sum())
    rgb = np.maximum(rgb, 0.0)
    if len(wi) < 4:
        raise ValueError("fewer than four finite rows with non-zero directions remain")
    return {
        "wi": wi,
        "wo": wo,
        "rgb": rgb,
        "n_input": int(n_input),
        "n_kept": int(len(wi)),
        "n_dropped": dropped,
        "n_negative_values_clipped": n_negative,
    }


def angular_groups(directions, group_deg):
    """Greedy angular clustering on the unit sphere.

    Rows are visited in a deterministic lexicographic order.  A row joins the
    nearest existing group if its angular distance to that group's first
    (centre) direction is at most ``group_deg``; otherwise it starts a group.
    Returns (group_ids, number_of_groups).
    """
    if not (0.0 < float(group_deg) <= 180.0):
        raise ValueError("group_deg must be in (0, 180]")
    d = np.asarray(directions, dtype=np.float64)
    d = d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), EPS)
    n = d.shape[0]
    order = np.lexsort((d[:, 2], d[:, 1], d[:, 0]))
    centers = np.empty((n, 3), dtype=np.float64)
    gids = np.empty(n, dtype=np.int64)
    count = 0
    cos_threshold = math.cos(math.radians(float(group_deg)))
    for idx in order:
        v = d[idx]
        if count:
            dots = centers[:count] @ v
            j = int(np.argmax(dots))
            if dots[j] >= cos_threshold:
                gids[idx] = j
                continue
        centers[count] = v
        gids[idx] = count
        count += 1
    return gids, int(count)


def make_grouped_split(wi, wo, val_fraction, group_deg, seed):
    """Assign whole angular groups to validation; never split a group."""
    if not (0.0 < float(val_fraction) < 1.0):
        raise ValueError("val_fraction must be in (0, 1)")
    n = wi.shape[0]
    gids, n_wi_groups = angular_groups(wi, group_deg)
    grouping_axis = "wi"
    n_groups = n_wi_groups
    if n_groups < 2:
        gids, n_groups = angular_groups(wo, group_deg)
        grouping_axis = "wo"
    if n_groups < 2:
        raise ValueError(
            "grouped holdout requires at least two angularly distinct incident "
            "directions (or, failing that, outgoing directions)"
        )

    unique = np.unique(gids)
    rng = np.random.default_rng(int(seed))
    shuffled = rng.permutation(unique)
    target = max(1, int(round(float(val_fraction) * n)))
    val_groups = []
    val_count = 0
    # Always keep the last group for training so both sides are non-empty.
    for g in shuffled[:-1]:
        val_groups.append(int(g))
        val_count += int(np.sum(gids == g))
        if val_count >= target:
            break

    val_mask = np.isin(gids, np.asarray(val_groups, dtype=np.int64))
    train_idx = np.flatnonzero(~val_mask)
    val_idx = np.flatnonzero(val_mask)
    if train_idx.size == 0 or val_idx.size == 0:
        raise ValueError("grouped split produced an empty train or validation part")

    if grouping_axis == "wi":
        method = "grouped_by_incident_direction"
        note = "whole incident-direction angular groups held out"
    else:
        method = "grouped_by_outgoing_direction_fallback"
        note = (
            "the input had fewer than two incident-direction groups; whole "
            "outgoing-direction groups were held out instead"
        )
    info = {
        "method": method,
        "grouping_axis": grouping_axis,
        "group_angle_deg": float(group_deg),
        "n_incident_wi_groups": int(n_wi_groups),
        "n_groups": int(n_groups),
        "n_val_groups": int(len(val_groups)),
        "val_group_ids": val_groups,
        "target_val_fraction": float(val_fraction),
        "val_fraction": float(val_mask.mean()),
        "n_train": int(train_idx.size),
        "n_val": int(val_idx.size),
        "note": note,
    }
    return {
        "train_idx": train_idx,
        "val_idx": val_idx,
        "gids": gids,
        "info": info,
    }


# ---------------------------------------------------------------------------
# Neural model
# ---------------------------------------------------------------------------


class NeuralBRDF(nn.Module):
    """Reciprocal MLP in reciprocal angular features, trained in log1p space.

    ``forward`` returns linear reflectance (>= 0); ``forward_log`` returns the
    network output in log1p(y / log_scale) space, which is what training uses.
    """

    def __init__(self, n_features=N_FEATURES, hidden=128, hidden_layers=2, out_channels=3):
        super().__init__()
        if n_features < 1 or hidden < 1 or hidden_layers < 1 or out_channels < 1:
            raise ValueError("model dimensions must be positive")
        layers = []
        dim = int(n_features)
        for _ in range(int(hidden_layers)):
            layers.append(nn.Linear(dim, int(hidden)))
            layers.append(nn.SiLU())
            dim = int(hidden)
        layers.append(nn.Linear(dim, int(out_channels)))
        self.net = nn.Sequential(*layers)
        self.register_buffer("feat_mean", torch.zeros(n_features))
        self.register_buffer("feat_std", torch.ones(n_features))
        self.register_buffer("log_scale", torch.ones(out_channels))

    def forward_log(self, features):
        z = (features - self.feat_mean) / self.feat_std
        return self.net(z)

    def forward(self, features):
        log_target = torch.clamp(self.forward_log(features), -12.0, 30.0)
        linear = self.log_scale * torch.expm1(log_target)
        return torch.clamp(linear, min=0.0)

    @torch.no_grad()
    def set_normalization(self, mean, std, log_scale):
        self.feat_mean.copy_(torch.as_tensor(mean, dtype=self.feat_mean.dtype))
        self.feat_std.copy_(torch.as_tensor(std, dtype=self.feat_std.dtype))
        self.log_scale.copy_(torch.as_tensor(log_scale, dtype=self.log_scale.dtype))


def log_scale_from_targets(rgb):
    """Per-channel robust scale for log1p compression: median of positive rows."""
    y = np.asarray(rgb, dtype=np.float64)
    scale = np.ones(y.shape[1], dtype=np.float64)
    for c in range(y.shape[1]):
        positive = y[:, c][y[:, c] > 0.0]
        if positive.size:
            scale[c] = max(float(np.median(positive)), 1e-8)
    return scale.astype(np.float32)


def predict_linear(model, features, device, chunk_size=65536):
    """Linear-reflectance prediction in numpy float64, chunked over rows."""
    feats = np.asarray(features, dtype=np.float32)
    out = []
    with torch.no_grad():
        for start in range(0, feats.shape[0], int(chunk_size)):
            xb = torch.from_numpy(
                np.ascontiguousarray(feats[start : start + int(chunk_size)])
            ).to(device)
            out.append(model(xb).detach().to("cpu").numpy())
    if not out:
        return np.zeros((0, 3), dtype=np.float64)
    return np.concatenate(out, axis=0).astype(np.float64)


def fit_neural_brdf(
    x_train,
    y_train,
    x_val,
    y_val,
    feat_mean,
    feat_std,
    log_scale,
    cfg,
    seed,
    device,
):
    """Train the MLP for exactly cfg['steps'] AdamW steps and return metrics."""
    torch.manual_seed(int(seed))
    rng = np.random.default_rng(int(seed) + 1)
    steps = int(cfg["steps"])
    if steps < 1:
        raise ValueError("steps must be >= 1")

    model = NeuralBRDF(
        n_features=x_train.shape[1],
        hidden=int(cfg["hidden"]),
        hidden_layers=int(cfg["hidden_layers"]),
    )
    model.set_normalization(feat_mean, feat_std, log_scale)

    scale64 = np.asarray(log_scale, dtype=np.float64)[None, :]
    target_log = np.log1p(
        np.maximum(np.asarray(y_train, dtype=np.float64), 0.0) / scale64
    ).astype(np.float32)

    # Start from the training-mean log reflectance; keeps the initial decode sane.
    with torch.no_grad():
        mean_log = torch.from_numpy(target_log.mean(axis=0).astype(np.float32))
        model.net[-1].bias.copy_(mean_log)

    model.to(device)
    x_train_t = torch.from_numpy(np.ascontiguousarray(x_train, dtype=np.float32)).to(device)
    target_t = torch.from_numpy(np.ascontiguousarray(target_log, dtype=np.float32)).to(device)
    y_val_np = np.asarray(y_val, dtype=np.float64)

    optimizer = torch.optim.AdamW(
        model.parameters(), lr=float(cfg["lr"]), weight_decay=float(cfg["weight_decay"])
    )
    scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
        optimizer, T_max=max(1, steps), eta_min=float(cfg["lr"]) * 0.05
    )
    batch_size = max(1, int(cfg["batch_size"]))
    eval_every = int(cfg.get("eval_every", 0) or 0)
    if eval_every < 1:
        eval_every = max(1, steps // 10)

    history = []

    def record(step, loss_value):
        pred = predict_linear(model, x_val, device)
        val_rmse = float(np.sqrt(np.mean((pred - y_val_np) ** 2)))
        history.append(
            {
                "step": int(step),
                "train_loss": None if loss_value is None else float(loss_value),
                "val_rmse": val_rmse,
            }
        )
        model.train()

    record(0, None)
    model.train()
    last_loss = None
    for step in range(steps):
        idx = rng.integers(0, x_train_t.shape[0], size=batch_size)
        idx_t = torch.from_numpy(idx).to(device)
        xb = x_train_t[idx_t]
        tb = target_t[idx_t]
        optimizer.zero_grad(set_to_none=True)
        pred_log = model.forward_log(xb)
        loss = F.smooth_l1_loss(pred_log, tb, beta=1.0)
        loss.backward()
        torch.nn.utils.clip_grad_norm_(model.parameters(), 5.0)
        optimizer.step()
        scheduler.step()
        last_loss = float(loss.detach().to("cpu"))
        if (step + 1) % eval_every == 0 or step + 1 == steps:
            record(step + 1, last_loss)
            model.train()
    if steps == 0:  # unreachable because of the check above, kept for clarity
        record(0, None)
    return model, history


# ---------------------------------------------------------------------------
# Quantitative evaluation and non-learned baselines
# ---------------------------------------------------------------------------


def regression_metrics(y_true, y_pred, log_scale=None):
    """RMSE/MAE/R2 and per-channel statistics in linear reflectance space."""
    y_true = np.asarray(y_true, dtype=np.float64)
    y_pred = np.asarray(y_pred, dtype=np.float64)
    if y_true.shape != y_pred.shape:
        raise ValueError("y_true and y_pred must have the same shape")
    err = y_pred - y_true
    sse = float(np.sum(err * err))
    mean_true = y_true.mean(axis=0)
    sst = float(np.sum((y_true - mean_true[None, :]) ** 2))
    per_channel_rmse = np.sqrt(np.mean(err * err, axis=0))
    per_channel_mae = np.mean(np.abs(err), axis=0)
    out = {
        "n": int(y_true.shape[0]),
        "rmse": float(math.sqrt(float(np.mean(err * err)))),
        "mae": float(np.mean(np.abs(err))),
        "r2": float(1.0 - sse / sst) if sst > 0.0 else None,
        "relative_mae": float(
            np.sum(np.abs(err)) / max(float(np.sum(np.abs(y_true))), 1e-12)
        ),
        "mean_bias": [float(v) for v in err.mean(axis=0)],
        "mean_true": [float(v) for v in mean_true],
        "mean_pred": [float(v) for v in y_pred.mean(axis=0)],
        "per_channel_rmse": [float(v) for v in per_channel_rmse],
        "per_channel_mae": [float(v) for v in per_channel_mae],
    }
    if log_scale is not None:
        scale = np.asarray(log_scale, dtype=np.float64)[None, :]
        lt = np.log1p(np.maximum(y_true, 0.0) / scale)
        lp = np.log1p(np.maximum(y_pred, 0.0) / scale)
        out["log1p_rmse"] = float(np.sqrt(np.mean((lp - lt) ** 2)))
    return out


def fit_lambert_median(rgb_train):
    """Lambert/constant baseline: per-channel median linear reflectance."""
    return np.median(np.asarray(rgb_train, dtype=np.float64), axis=0)


def fit_lambert_cosine_median(wi_train, rgb_train):
    """Lambert-with-cosine variant: median of rgb / cos(theta_i) over lit rows."""
    ci = np.clip(np.asarray(wi_train, dtype=np.float64)[:, 2], 0.0, 1.0)
    mask = ci > 0.05
    if not bool(mask.any()):
        return fit_lambert_median(rgb_train)
    quotient = np.asarray(rgb_train, dtype=np.float64)[mask] / ci[mask, None]
    return np.median(quotient, axis=0)


def predict_lambert_cosine(wi, albedo):
    ci = np.clip(np.asarray(wi, dtype=np.float64)[:, 2], 0.0, 1.0)
    return ci[:, None] * np.asarray(albedo, dtype=np.float64)[None, :]


def angular_knn_predict(x_train, y_train, x_val, k=5, max_reference=20000, seed=37):
    """Non-learned angular baseline: median rgb of k nearest angular-feature rows.

    Features are expected to be standardized with training statistics.  A
    fixed-seed subsample of the training rows caps the reference memory.
    """
    x_train = np.ascontiguousarray(x_train, dtype=np.float32)
    x_val = np.ascontiguousarray(x_val, dtype=np.float32)
    y_train = np.asarray(y_train, dtype=np.float64)
    n_train = x_train.shape[0]
    rng = np.random.default_rng(int(seed) + 2)
    if n_train > int(max_reference):
        ref = rng.choice(n_train, size=int(max_reference), replace=False)
        ref.sort()
    else:
        ref = np.arange(n_train)
    x_ref = np.ascontiguousarray(x_train[ref], dtype=np.float32)
    y_ref = y_train[ref]
    kk = max(1, min(int(k), x_ref.shape[0]))
    x_ref_sq = np.sum(x_ref * x_ref, axis=1)
    out = np.empty((x_val.shape[0], y_train.shape[1]), dtype=np.float64)
    chunk = 512
    for start in range(0, x_val.shape[0], chunk):
        xb = x_val[start : start + chunk]
        d2 = (
            np.sum(xb * xb, axis=1, keepdims=True)
            + x_ref_sq[None, :]
            - 2.0 * (xb @ x_ref.T)
        )
        if kk < x_ref.shape[0]:
            idx = np.argpartition(d2, kk - 1, axis=1)[:, :kk]
        else:
            idx = np.tile(np.arange(x_ref.shape[0]), (xb.shape[0], 1))
        out[start : start + xb.shape[0]] = np.median(y_ref[idx], axis=1)
    return out, {"k": int(kk), "n_reference": int(x_ref.shape[0])}


def angular_ridge_predict(x_train, y_train, x_val, log_scale, ridge=1e-3):
    """Closed-form linear angular baseline in log1p space (no gradient steps)."""
    x_train = np.asarray(x_train, dtype=np.float64)
    x_val = np.asarray(x_val, dtype=np.float64)
    y_train = np.asarray(y_train, dtype=np.float64)
    scale = np.asarray(log_scale, dtype=np.float64)[None, :]
    target = np.log1p(np.maximum(y_train, 0.0) / scale)
    aug_train = np.concatenate([np.ones((x_train.shape[0], 1)), x_train], axis=1)
    aug_val = np.concatenate([np.ones((x_val.shape[0], 1)), x_val], axis=1)
    gram = aug_train.T @ aug_train + float(ridge) * np.eye(aug_train.shape[1])
    rhs = aug_train.T @ target
    try:
        coef = np.linalg.solve(gram, rhs)
    except np.linalg.LinAlgError:
        coef = np.linalg.lstsq(gram, rhs, rcond=None)[0]
    log_pred = np.clip(aug_val @ coef, -12.0, 30.0)
    return np.maximum(scale * np.expm1(log_pred), 0.0)


# ---------------------------------------------------------------------------
# Sphere preview rendering
# ---------------------------------------------------------------------------


def _render_radiance(model, device, size, aa, setup, chunk=131072):
    """Render high-resolution linear RGB radiance for one lighting setup.

    A unit sphere seen orthographically from +Z is shaded with the model:
    L_o(n) = sum_lights f_r(wi_local, wo_local) * color * intensity * max(n.l, 0).
    """
    hi = int(size) * int(aa)
    axis = (np.arange(hi, dtype=np.float64) + 0.5) / hi * 2.0 - 1.0
    y_axis = axis[::-1]
    xv, yv = np.meshgrid(axis, y_axis)
    rr = xv * xv + yv * yv
    inside = rr < 1.0
    xs = xv[inside]
    ys = yv[inside]
    zs = np.sqrt(np.clip(1.0 - xs * xs - ys * ys, 0.0, None))
    normals = np.stack([xs, ys, zs], axis=1)

    nx, ny, nz = normals[:, 0], normals[:, 1], normals[:, 2]
    # Tangent frame: project world +X onto the tangent plane; fall back to +Y
    # where that projection vanishes (n close to +-X).
    tx = 1.0 - nx * nx
    ty = -nx * ny
    tz = -nx * nz
    tangent = np.stack([tx, ty, tz], axis=1)
    bad = np.linalg.norm(tangent, axis=1) < 1e-6
    if bool(bad.any()):
        bx = -nx * ny
        by = 1.0 - ny * ny
        bz = -ny * nz
        fallback = np.stack([bx, by, bz], axis=1)
        tangent[bad] = fallback[bad]
    tangent /= np.maximum(np.linalg.norm(tangent, axis=1, keepdims=True), EPS)
    bitangent = np.cross(normals, tangent)

    # Camera direction is world +Z (orthographic view from the front).
    wo_local = np.stack([tangent[:, 2], bitangent[:, 2], normals[:, 2]], axis=1)

    radiance = np.zeros((normals.shape[0], 3), dtype=np.float64)
    for light in setup["lights"]:
        direction = np.asarray(light["direction"], dtype=np.float64)
        direction = direction / max(float(np.linalg.norm(direction)), EPS)
        color = np.asarray(light["color"], dtype=np.float64)
        intensity = float(light["intensity"])
        wi_local = np.stack(
            [
                tangent @ direction,
                bitangent @ direction,
                normals @ direction,
            ],
            axis=1,
        )
        cos_i = np.clip(wi_local[:, 2], 0.0, None)
        weight = (cos_i * intensity)[:, None] * color[None, :]
        for start in range(0, normals.shape[0], int(chunk)):
            stop = min(start + int(chunk), normals.shape[0])
            feat = reciprocal_features(wi_local[start:stop], wo_local[start:stop])
            f = predict_linear(model, feat, device, chunk_size=int(chunk))
            radiance[start:stop] += f * weight[start:stop]

    high = np.zeros((hi, hi, 3), dtype=np.float64)
    high[inside] = radiance
    return high


def _preview_uint8(high, size, aa, exposure):
    """Box-downsample radiance, apply shared exposure + tone map + gamma."""
    size = int(size)
    aa = int(aa)
    blocks = high.reshape(size, aa, size, aa, 3).mean(axis=(1, 3))
    mapped = 1.0 - np.exp(-np.maximum(blocks, 0.0) * float(exposure))
    srgb = np.power(np.clip(mapped, 0.0, 1.0), 1.0 / 2.2)
    return np.round(srgb * 255.0).astype(np.uint8)


def render_model_previews(model, device, size, aa, out_dir):
    """Render both lighting setups and save PNG files; return metadata."""
    radiance_by_name = {}
    for name, setup in LIGHTING_SETUPS.items():
        radiance_by_name[name] = _render_radiance(model, device, size, aa, setup)

    # One shared exposure so that brightness differences between the two
    # lighting setups remain visible.  This is a qualitative preview, not a
    # calibrated photometric render.
    samples = []
    for high in radiance_by_name.values():
        luma = 0.2126 * high[:, :, 0] + 0.7152 * high[:, :, 1] + 0.0722 * high[:, :, 2]
        samples.append(luma[luma > 0.0])
    combined = np.concatenate(samples) if samples else np.zeros(1)
    if combined.size and float(np.percentile(combined, 99.5)) > 0.0:
        exposure = 2.0 / float(np.percentile(combined, 99.5))
    else:
        exposure = 1.0

    named = {}
    for name, high in radiance_by_name.items():
        filename = f"preview_{name}.png"
        image = _preview_uint8(high, size, aa, exposure)
        Image.fromarray(image).save(Path(out_dir) / filename)
        meta = {
            "description": LIGHTING_SETUPS[name]["description"],
            "lights": LIGHTING_SETUPS[name]["lights"],
            "file": filename,
        }
        named[name] = meta

    return {
        "enabled": True,
        "size": int(size),
        "supersampling": int(aa),
        "view_direction": [0.0, 0.0, 1.0],
        "normal_local": [0.0, 0.0, 1.0],
        "exposure": float(exposure),
        "tone_map": "1 - exp(-exposure * linear_radiance), then gamma 2.2",
        "note": "model-only qualitative sphere preview; shared exposure is arbitrary",
        "lighting": named,
    }


# ---------------------------------------------------------------------------
# Weights interface and CLI
# ---------------------------------------------------------------------------


def load_weights(path, device="cpu"):
    """Load weights.pt written by this script and return (model, metadata).

    The returned model is in eval mode.  Use reciprocal_features(wi, wo) and
    model(torch.from_numpy(features)) to obtain linear reflectance.
    """
    payload = torch.load(path, map_location="cpu")
    hparams = payload.get("hparams", {})
    n_features = int(hparams.get("n_features", len(payload.get("feature_names", FEATURE_NAMES))))
    model = NeuralBRDF(
        n_features=n_features,
        hidden=int(hparams.get("hidden", 128)),
        hidden_layers=int(hparams.get("hidden_layers", 2)),
        out_channels=int(hparams.get("out_channels", 3)),
    )
    model.load_state_dict(payload["state_dict"])
    model.to(device)
    model.eval()
    return model, payload


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Train a reciprocal neural BRDF from measured direction/reflectance rows."
    )
    parser.add_argument("input", type=Path, help="NPZ with wi, wo, rgb arrays of shape (N, 3)")
    parser.add_argument("output_dir", type=Path, help="directory for metrics, weights and previews")
    parser.add_argument("--steps", type=int, default=1200, help="number of gradient steps")
    parser.add_argument("--seed", type=int, default=37, help="random seed for split and training")
    parser.add_argument("--hidden", type=int, default=128, help="MLP hidden width")
    parser.add_argument("--hidden-layers", type=int, default=2, help="number of hidden layers")
    parser.add_argument("--lr", type=float, default=1e-3, help="AdamW learning rate")
    parser.add_argument("--weight-decay", type=float, default=1e-4, help="AdamW weight decay")
    parser.add_argument("--batch-size", type=int, default=2048, help="rows per training step")
    parser.add_argument("--group-deg", type=float, default=10.0, help="incident-direction grouping angle")
    parser.add_argument("--val-frac", type=float, default=0.2, help="target validation row fraction")
    parser.add_argument("--knn-k", type=int, default=5, help="neighbours for the angular kNN baseline")
    parser.add_argument("--knn-max-ref", type=int, default=20000, help="cap on kNN reference rows")
    parser.add_argument("--eval-every", type=int, default=0, help="validation interval; 0 = steps // 10")
    parser.add_argument("--device", type=str, default="cpu", help="torch device, e.g. cpu or cuda")
    parser.add_argument("--preview-size", type=int, default=512, help="output preview width/height; 0 skips previews")
    parser.add_argument("--preview-aa", type=int, default=2, help="supersampling factor for previews")
    return parser.parse_args(argv)


def _validate_args(args):
    if args.steps < 1:
        raise ValueError("--steps must be >= 1")
    if args.hidden < 1 or args.hidden_layers < 1:
        raise ValueError("--hidden and --hidden-layers must be >= 1")
    if args.batch_size < 1:
        raise ValueError("--batch-size must be >= 1")
    if not (0.0 < args.val_frac < 1.0):
        raise ValueError("--val-frac must be in (0, 1)")
    if not (0.0 < args.group_deg <= 180.0):
        raise ValueError("--group-deg must be in (0, 180]")
    if args.knn_k < 1 or args.knn_max_ref < 1:
        raise ValueError("--knn-k and --knn-max-ref must be >= 1")
    if args.lr <= 0.0 or args.weight_decay < 0.0:
        raise ValueError("--lr must be > 0 and --weight-decay must be >= 0")
    if args.preview_size < 0 or (args.preview_size > 0 and args.preview_aa < 1):
        raise ValueError("--preview-size must be >= 0 and --preview-aa must be >= 1")


def main(argv=None):
    args = parse_args(argv)
    _validate_args(args)
    started = time.time()

    np.random.seed(int(args.seed))
    torch.manual_seed(int(args.seed))
    if torch.cuda.is_available():
        torch.backends.cudnn.deterministic = True
        torch.backends.cudnn.benchmark = False
    device = torch.device(args.device)

    data = load_dataset(args.input)
    wi = data["wi"]
    wo = data["wo"]
    rgb = data["rgb"]
    split = make_grouped_split(wi, wo, args.val_frac, args.group_deg, args.seed)
    train_idx = split["train_idx"]
    val_idx = split["val_idx"]

    features = reciprocal_features(wi, wo)
    x_train = features[train_idx]
    x_val = features[val_idx]
    y_train = rgb[train_idx]
    y_val = rgb[val_idx]

    feat_mean = x_train.mean(axis=0).astype(np.float32)
    feat_std = np.maximum(x_train.std(axis=0), 1e-3).astype(np.float32)
    log_scale = log_scale_from_targets(y_train)

    cfg = {
        "steps": int(args.steps),
        "batch_size": int(args.batch_size),
        "lr": float(args.lr),
        "weight_decay": float(args.weight_decay),
        "hidden": int(args.hidden),
        "hidden_layers": int(args.hidden_layers),
        "eval_every": int(args.eval_every),
    }
    model, history = fit_neural_brdf(
        x_train,
        y_train,
        x_val,
        y_val,
        feat_mean,
        feat_std,
        log_scale,
        cfg,
        int(args.seed),
        device,
    )

    pred_val = predict_linear(model, x_val, device)
    pred_train = predict_linear(model, x_train, device)

    # --- non-learned baselines on the same held-out groups -----------------
    lambert_median = fit_lambert_median(y_train)
    pred_lambert = np.broadcast_to(lambert_median[None, :], y_val.shape).copy()
    lambert_cos_albedo = fit_lambert_cosine_median(wi[train_idx], y_train)
    pred_lambert_cos = predict_lambert_cosine(wi[val_idx], lambert_cos_albedo)

    x_train_std = (x_train - feat_mean[None, :]) / feat_std[None, :]
    x_val_std = (x_val - feat_mean[None, :]) / feat_std[None, :]
    pred_knn, knn_info = angular_knn_predict(
        x_train_std,
        y_train,
        x_val_std,
        k=int(args.knn_k),
        max_reference=int(args.knn_max_ref),
        seed=int(args.seed),
    )
    pred_ridge = angular_ridge_predict(x_train_std, y_train, x_val_std, log_scale)

    model_val_metrics = regression_metrics(y_val, pred_val, log_scale)
    model_train_metrics = regression_metrics(y_train, pred_train, log_scale)
    lambert_val_metrics = regression_metrics(y_val, pred_lambert, log_scale)
    lambert_cos_val_metrics = regression_metrics(y_val, pred_lambert_cos, log_scale)
    knn_val_metrics = regression_metrics(y_val, pred_knn, log_scale)
    ridge_val_metrics = regression_metrics(y_val, pred_ridge, log_scale)

    swap_features = reciprocal_features(wo[val_idx], wi[val_idx])
    swap_pred = predict_linear(model, swap_features, device)
    reciprocity = {
        "by_construction": True,
        "feature_max_abs_diff_under_swap": float(
            np.max(np.abs(swap_features.astype(np.float64) - x_val.astype(np.float64)))
        )
        if x_val.size
        else 0.0,
        "prediction_max_abs_diff_under_swap": float(np.max(np.abs(swap_pred - pred_val)))
        if pred_val.size
        else 0.0,
    }

    def ratio_or_none(a, b):
        return float(a / b) if b > 0.0 else None

    comparison = {
        "model_val_rmse": model_val_metrics["rmse"],
        "lambert_median_val_rmse": lambert_val_metrics["rmse"],
        "lambert_cos_median_val_rmse": lambert_cos_val_metrics["rmse"],
        "angular_knn_val_rmse": knn_val_metrics["rmse"],
        "angular_ridge_val_rmse": ridge_val_metrics["rmse"],
        "model_vs_lambert_median_rmse_ratio": ratio_or_none(
            model_val_metrics["rmse"], lambert_val_metrics["rmse"]
        ),
        "model_vs_angular_knn_rmse_ratio": ratio_or_none(
            model_val_metrics["rmse"], knn_val_metrics["rmse"]
        ),
        "model_vs_angular_ridge_rmse_ratio": ratio_or_none(
            model_val_metrics["rmse"], ridge_val_metrics["rmse"]
        ),
        "beats_lambert_median_on_val_rmse": bool(
            model_val_metrics["rmse"] < lambert_val_metrics["rmse"]
        ),
        "beats_angular_knn_on_val_rmse": bool(
            model_val_metrics["rmse"] < knn_val_metrics["rmse"]
        ),
        "beats_angular_ridge_on_val_rmse": bool(
            model_val_metrics["rmse"] < ridge_val_metrics["rmse"]
        ),
    }

    out_dir = Path(args.output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    preview_info = {"enabled": False}
    if args.preview_size > 0:
        preview_info = render_model_previews(
            model, device, int(args.preview_size), int(args.preview_aa), out_dir
        )

    payload = {
        "format": "capture37-reciprocal-brdf-mlp-v1",
        "state_dict": {k: v.detach().to("cpu") for k, v in model.state_dict().items()},
        "feature_names": list(FEATURE_NAMES),
        "normal_local": [0.0, 0.0, 1.0],
        "hparams": {
            "n_features": N_FEATURES,
            "hidden": int(args.hidden),
            "hidden_layers": int(args.hidden_layers),
            "out_channels": 3,
        },
        "training": {
            "seed": int(args.seed),
            "steps": int(args.steps),
            "batch_size": int(args.batch_size),
            "lr": float(args.lr),
            "weight_decay": float(args.weight_decay),
        },
        "target_transform": "log1p(y / log_scale); decode log_scale * expm1(pred)",
        "log_scale": [float(v) for v in log_scale],
    }
    torch.save(payload, out_dir / "weights.pt")

    np.savez_compressed(
        out_dir / "predictions_val.npz",
        wi=wi[val_idx].astype(np.float32),
        wo=wo[val_idx].astype(np.float32),
        rgb=y_val.astype(np.float32),
        pred_neural=pred_val.astype(np.float32),
        pred_lambert_median=pred_lambert.astype(np.float32),
        pred_lambert_cos_median=pred_lambert_cos.astype(np.float32),
        pred_angular_knn=pred_knn.astype(np.float32),
        pred_angular_ridge=pred_ridge.astype(np.float32),
        group_id=split["gids"][val_idx].astype(np.int64),
    )

    metrics = {
        "schema": "capture37-brdf-v1",
        "seed": int(args.seed),
        "steps": int(args.steps),
        "config": {
            "hidden": int(args.hidden),
            "hidden_layers": int(args.hidden_layers),
            "lr": float(args.lr),
            "weight_decay": float(args.weight_decay),
            "batch_size": int(args.batch_size),
            "group_deg": float(args.group_deg),
            "val_frac": float(args.val_frac),
            "knn_k": int(args.knn_k),
            "knn_max_ref": int(args.knn_max_ref),
            "device": str(device),
            "preview_size": int(args.preview_size),
            "preview_aa": int(args.preview_aa),
        },
        "data": {
            "n_input": data["n_input"],
            "n_kept": data["n_kept"],
            "n_dropped_nonfinite_or_zero_direction": data["n_dropped"],
            "n_negative_values_clipped": data["n_negative_values_clipped"],
            "normal_assumption": "local +Z is the surface normal; wi and wo point away from it",
            "rgb_space": "linear reflectance",
        },
        "split": split["info"],
        "features": {
            "names": list(FEATURE_NAMES),
            "count": N_FEATURES,
            "reciprocal_by_construction": True,
            "description": "symmetric combinations of cos_i, cos_o, half-vector, wi.wo and even tangent azimuth terms",
        },
        "target_transform": {
            "name": "log1p",
            "scale_per_channel": [float(v) for v in log_scale],
            "decode": "log_scale * expm1(prediction)",
        },
        "model": {
            "architecture": "MLP with SiLU activations",
            "n_parameters": int(sum(p.numel() for p in model.parameters())),
            "n_features": N_FEATURES,
            "hidden": int(args.hidden),
            "hidden_layers": int(args.hidden_layers),
        },
        "train": model_train_metrics,
        "val": model_val_metrics,
        "baselines": {
            "lambert_median": {
                "description": "per-channel median training reflectance, constant predictor",
                "params": [float(v) for v in lambert_median],
                "val": lambert_val_metrics,
            },
            "lambert_cos_median": {
                "description": "Lambert-style variant: median of rgb / cos_i on lit training rows, times cos_i",
                "params": [float(v) for v in lambert_cos_albedo],
                "val": lambert_cos_val_metrics,
            },
            "angular_knn": {
                "description": "median target of k nearest neighbours in standardized reciprocal angular features",
                "params": knn_info,
                "val": knn_val_metrics,
            },
            "angular_ridge": {
                "description": "closed-form ridge regression on the reciprocal angular features in log1p space",
                "params": {"ridge": 1e-3},
                "val": ridge_val_metrics,
            },
        },
        "comparison": comparison,
        "reciprocity": reciprocity,
        "training_history": history,
        "previews": preview_info,
        "artifacts": {
            "weights": "weights.pt",
            "predictions_val": "predictions_val.npz",
            "metrics": "metrics.json",
        },
        "versions": {
            "numpy": np.__version__,
            "torch": torch.__version__,
            "PIL": Image.__version__,
        },
        "elapsed_seconds": float(time.time() - started),
    }

    with open(out_dir / "metrics.json", "w", encoding="utf-8") as fh:
        json.dump(metrics, fh, indent=2, sort_keys=False)
        fh.write("\n")

    print(
        f"rows: {data['n_kept']} kept / {data['n_input']} input; "
        f"train={split['info']['n_train']} val={split['info']['n_val']} "
        f"({split['info']['method']})"
    )
    print(
        f"val RMSE: neural={model_val_metrics['rmse']:.6g} "
        f"lambert_median={lambert_val_metrics['rmse']:.6g} "
        f"angular_knn={knn_val_metrics['rmse']:.6g} "
        f"angular_ridge={ridge_val_metrics['rmse']:.6g}"
    )
    print("saved metrics.json, weights.pt, predictions_val.npz, previews")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
