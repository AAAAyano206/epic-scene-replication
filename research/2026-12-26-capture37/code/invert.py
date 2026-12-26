#!/usr/bin/env python3
"""Differentiable joint light/material/neural inverse rendering for BRDF rows.

Usage:
    python invert.py INPUT.npz OUT_DIR --steps 1600 --seed 37

INPUT.npz contains float32 arrays ``wi``, ``wo`` and ``rgb`` of shape (N, 3).
The local frame has +Z as its normal; both directions are unit vectors in the
upper hemisphere and point away from the surface.  ``rgb`` is a linear-light
RGB BRDF value.  Optional truth arrays are read only after training for
reporting; they never enter a loss, optimizer, split, normalization, anchor or
model-selection decision.

By default the real measured BRDF rows are used in a controlled lighting
protocol: every distinct incident direction is treated as a separate lamp and
its whole outgoing-direction slice is multiplied by a known, positive,
non-identical scalar gain generated deterministically from the seed.  Only the
multiplied observations enter fitting; the simulated gains are used for
post-hoc recovery scoring and never as regression labels or optimizer inputs.
Pass ``--input-already-scaled`` to use externally supplied observations
instead (optional truth arrays in the npz are then read only after training for
reporting).

For either mode the observation model treats every distinct incident direction
as a separate lamp with one unknown positive, achromatic scalar multiplier.
The joint model is

    rgb_hat(row) = intensity[incident_group] * (
        isotropic_GGX(wi, wo; albedo, metallic, roughness, dielectric_F0)
        * exp(2 * tanh(reciprocal_MLP(features(wi, wo))))
    )

The MLP features are symmetric under exchanging wi and wo and invariant to a
common rotation about the normal.  The network is zero-initialized in its
last layer, so it starts exactly at the GGX model.  It is a bounded,
multiplicative residual, not an unconstrained replacement for the physics.

A whole-outgoing-direction holdout is chosen with the seed.  Validation rows
are used only after the fixed-length training run.  A GGX-only ablation is
refit from the same initialization with the same step budget.  No truth or
validation signal guides fitting, stopping, the schedule, or checkpoint
selection.

Outputs below OUT_DIR are metrics.json, pred.npz and weights.pt.  The script
uses only the standard library, numpy and PyTorch and performs no network I/O.
This is a controlled inverse-rendering protocol on measured BRDFs, not a
vehicle calibration.
"""

from __future__ import annotations

import argparse
import json
import math
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import torch
from torch import nn
from torch.nn import functional as F

EPS = 1e-8
PI = math.pi
FEATURE_NAMES = (
    "cos_i_plus_cos_o",
    "sqrt_cos_i_cos_o",
    "abs_cos_i_minus_cos_o",
    "cos_delta_i_o",
    "cos_normal_half",
    "cos_delta_azimuth",
    "cos_i_cos_o",
    "sin_i_sin_o",
)
N_FEATURES = len(FEATURE_NAMES)
ROUGHNESS_MIN = 0.03
ROUGHNESS_MAX = 0.97
DIELECTRIC_F0_MIN = 0.001
DIELECTRIC_F0_MAX = 0.12
MAX_LOG_GAIN = 2.0
PROTOCOL_LOG_GAIN_SPAN = 0.60
PROTOCOL_SEED_OFFSET = 104729


# ---------------------------------------------------------------------------
# Data handling and reciprocal features (numpy)
# ---------------------------------------------------------------------------


def _sanitize_directions(direction: np.ndarray, name: str) -> np.ndarray:
    arr = np.asarray(direction)
    if arr.ndim != 2 or arr.shape[1] != 3:
        raise ValueError(f"{name} must have shape (N, 3), got {arr.shape}")
    if not np.isfinite(arr).all():
        raise ValueError(f"{name} contains non-finite values")
    arr = arr.astype(np.float64, copy=False)
    lengths = np.linalg.norm(arr, axis=1)
    if np.any(lengths < 1e-8):
        raise ValueError(f"{name} contains a zero-length direction")
    unit = arr / lengths[:, None]
    if np.any(unit[:, 2] < -1e-4):
        raise ValueError(f"{name} must point into the upper hemisphere (+Z)")
    # Snap tiny negative roundoff at the horizon and renormalize.
    unit[:, 2] = np.clip(unit[:, 2], 0.0, 1.0)
    unit /= np.maximum(np.linalg.norm(unit, axis=1, keepdims=True), EPS)
    return unit.astype(np.float32)


def _sanitize_rgb(rgb: np.ndarray, n_rows: int) -> Tuple[np.ndarray, int]:
    arr = np.asarray(rgb)
    if arr.shape != (n_rows, 3):
        raise ValueError(f"rgb must have shape ({n_rows}, 3), got {arr.shape}")
    arr = arr.astype(np.float64, copy=False)
    if not np.isfinite(arr).all():
        raise ValueError("rgb contains non-finite values")
    if np.any(arr < -1e-5):
        raise ValueError("rgb must be non-negative linear-light BRDF values")
    clipped = np.maximum(arr, 0.0)
    if not np.any(clipped > 0.0):
        raise ValueError("rgb is identically zero")
    return clipped.astype(np.float32), int(np.count_nonzero(arr < 0.0))


def reciprocal_features(wi: np.ndarray, wo: np.ndarray) -> np.ndarray:
    """Eight isotropic, wi<->wo symmetric angular features."""
    wi = np.asarray(wi, dtype=np.float64)
    wo = np.asarray(wo, dtype=np.float64)
    if wi.shape != wo.shape or wi.ndim != 2 or wi.shape[1] != 3:
        raise ValueError("wi and wo must have matching (N, 3) shapes")
    ci = np.clip(wi[:, 2], 0.0, 1.0)
    co = np.clip(wo[:, 2], 0.0, 1.0)
    si = np.sqrt(np.maximum(1.0 - ci * ci, 0.0))
    so = np.sqrt(np.maximum(1.0 - co * co, 0.0))
    dot = np.clip(np.sum(wi * wo, axis=1), -1.0, 1.0)
    half = wi + wo
    half_norm = np.maximum(np.linalg.norm(half, axis=1), EPS)
    cos_half = np.clip(half[:, 2] / half_norm, 0.0, 1.0)
    denom = np.maximum(si * so, EPS)
    cos_dphi = np.where(
        (si > 1e-7) & (so > 1e-7),
        np.clip(
            (wi[:, 0] * wo[:, 0] + wi[:, 1] * wo[:, 1]) / denom,
            -1.0,
            1.0,
        ),
        0.0,
    )
    features = np.stack(
        [
            ci + co,
            np.sqrt(np.clip(ci * co, 0.0, 1.0)),
            np.abs(ci - co),
            dot,
            cos_half,
            cos_dphi,
            ci * co,
            si * so,
        ],
        axis=1,
    )
    return features.astype(np.float32)


def direction_groups(directions: np.ndarray, tolerance_deg: float) -> Tuple[np.ndarray, np.ndarray]:
    """Greedy angular direction groups, preserving first-appearance order.

    Returns (group_ids, unit_centres).  Directions within tolerance_deg of an
    existing centre join that group; this turns repeated Cartesian-grid
    directions into discrete lights (for wi) or whole holdout units (for wo).
    """
    unit = np.asarray(directions, dtype=np.float64)
    if unit.ndim != 2 or unit.shape[1] != 3:
        raise ValueError("directions must have shape (N, 3)")
    if not (0.0 < tolerance_deg < 45.0):
        raise ValueError("group tolerance must be in (0, 45) degrees")
    threshold = math.cos(math.radians(float(tolerance_deg)))
    centres = np.empty((0, 3), dtype=np.float64)
    ids = np.empty(unit.shape[0], dtype=np.int64)
    for row, vec in enumerate(unit):
        if centres.shape[0]:
            dots = centres @ vec
            nearest = int(np.argmax(dots))
            if float(dots[nearest]) >= threshold:
                ids[row] = nearest
                continue
        ids[row] = centres.shape[0]
        centres = np.vstack((centres, vec[None, :]))
    if centres.shape[0] == 0:
        raise ValueError("no directions to group")
    centres /= np.maximum(np.linalg.norm(centres, axis=1, keepdims=True), EPS)
    return ids, centres.astype(np.float32)


def holdout_by_outgoing_group(
    outgoing_group: np.ndarray,
    val_fraction: float,
    seed: int,
    light_group: Optional[np.ndarray] = None,
    n_lights: Optional[int] = None,
) -> Tuple[np.ndarray, np.ndarray, Dict[str, object]]:
    """Hold out complete outgoing-direction groups, deterministic in seed.

    If light_group/n_lights are supplied, retry the shuffle until every light
    has at least one training row.  This only uses the input geometry and split
    seed; observations and truth are never consulted.
    """
    gids = np.asarray(outgoing_group, dtype=np.int64)
    if gids.ndim != 1:
        raise ValueError("outgoing_group must be one-dimensional")
    unique = np.unique(gids)
    if unique.size < 2:
        raise ValueError("whole-outgoing holdout needs at least two outgoing groups")
    if not (0.0 < float(val_fraction) < 1.0):
        raise ValueError("val_fraction must be in (0, 1)")
    target = max(1, int(round(float(val_fraction) * gids.size)))
    rng = np.random.default_rng(int(seed))
    chosen: Optional[np.ndarray] = None
    for _attempt in range(256):
        perm = rng.permutation(unique)
        picked: List[int] = []
        count = 0
        # Keep the final group for training; this guarantees non-empty train.
        for g in perm[:-1]:
            picked.append(int(g))
            count += int(np.sum(gids == g))
            if count >= target:
                break
        if not picked:
            picked = [int(perm[0])]
        candidate = np.asarray(picked, dtype=np.int64)
        val_mask = np.isin(gids, candidate)
        if light_group is None or n_lights is None:
            chosen = candidate
            break
        train_light_counts = np.bincount(
            np.asarray(light_group, dtype=np.int64)[~val_mask],
            minlength=int(n_lights),
        )
        if np.all(train_light_counts > 0):
            chosen = candidate
            break
    if chosen is None:
        raise ValueError(
            "could not hold out outgoing groups while retaining a training row "
            "for every incident-direction light"
        )
    val_mask = np.isin(gids, chosen)
    train_idx = np.flatnonzero(~val_mask).astype(np.int64)
    val_idx = np.flatnonzero(val_mask).astype(np.int64)
    if train_idx.size == 0 or val_idx.size == 0:
        raise ValueError("outgoing-group holdout produced an empty split")
    info: Dict[str, object] = {
        "method": "held_out_complete_outgoing_direction_groups",
        "grouping_tolerance_deg": None,
        "target_val_fraction": float(val_fraction),
        "actual_val_fraction": float(val_mask.mean()),
        "n_train_rows": int(train_idx.size),
        "n_val_rows": int(val_idx.size),
        "n_outgoing_groups": int(unique.size),
        "n_val_groups": int(chosen.size),
        "val_group_ids": [int(v) for v in chosen],
        "row_level_random_split": False,
        "validation_used_for_fit": False,
        "early_stopping": False,
        "checkpoint_selection_used_validation": False,
    }
    return train_idx, val_idx, info


def simulate_lamp_gains(
    n_lights: int, anchor: int, seed: int
) -> Tuple[np.ndarray, Dict[str, object]]:
    """Deterministic known non-identical positive gains for the protocol only.

    A shuffled, evenly spaced log-gain span is shifted so the chosen anchor is
    exactly one.  This makes gains distinct while keeping the common exposure
    gauge defined before optimization.  The returned truth is never a loss
    target: callers use it only to produce the scaled observations and for
    scoring after fitting.
    """
    n_lights = int(n_lights)
    anchor = int(anchor)
    if n_lights < 2:
        raise ValueError("the simulated-light protocol needs at least two lights")
    if not (0 <= anchor < n_lights):
        raise ValueError("anchor light index is out of range")
    logs = np.linspace(
        -PROTOCOL_LOG_GAIN_SPAN,
        PROTOCOL_LOG_GAIN_SPAN,
        n_lights,
        dtype=np.float64,
    )
    rng = np.random.default_rng((int(seed) + PROTOCOL_SEED_OFFSET) & 0xFFFFFFFF)
    rng.shuffle(logs)
    logs -= logs[anchor]
    gains = np.exp(logs)
    info: Dict[str, object] = {
        "enabled": True,
        "rule": (
            "shuffle evenly spaced log gains in [-span, +span] using "
            "numpy default_rng(seed + offset), then divide by anchor gain"
        ),
        "log_gain_span": float(PROTOCOL_LOG_GAIN_SPAN),
        "seed": int(seed),
        "seed_offset": int(PROTOCOL_SEED_OFFSET),
        "anchor_id": int(anchor),
        "anchor_gain_fixed": 1.0,
        "all_gains_strictly_positive": bool(np.all(gains > 0.0)),
        "all_gains_distinct": bool(np.all(np.diff(np.sort(gains)) > 0.0)),
    }
    return gains.astype(np.float32), info


# ---------------------------------------------------------------------------
# Torch models
# ---------------------------------------------------------------------------


def _logit(value: float) -> float:
    p = min(max(float(value), 1e-5), 1.0 - 1e-5)
    return math.log(p / (1.0 - p))


def _inv_sigmoid_tensor(value: float) -> torch.Tensor:
    return torch.tensor(_logit(value), dtype=torch.float32)


class PaintGGX(nn.Module):
    """Isotropic metallic/roughness GGX, with a tunable dielectric F0."""

    def __init__(self, base_init: Sequence[float]) -> None:
        super().__init__()
        base_init = np.asarray(base_init, dtype=np.float64)
        if base_init.shape != (3,):
            raise ValueError("base_init must have three channels")
        base_init = np.clip(base_init, 0.02, 0.85)
        self.base_raw = nn.Parameter(
            torch.tensor([_logit(float(v)) for v in base_init], dtype=torch.float32)
        )
        self.metallic_raw = nn.Parameter(_inv_sigmoid_tensor(0.10))
        initial_rough_fraction = (0.42 - ROUGHNESS_MIN) / (
            ROUGHNESS_MAX - ROUGHNESS_MIN
        )
        self.roughness_raw = nn.Parameter(
            _inv_sigmoid_tensor(initial_rough_fraction)
        )
        initial_f0_fraction = (0.04 - DIELECTRIC_F0_MIN) / (
            DIELECTRIC_F0_MAX - DIELECTRIC_F0_MIN
        )
        self.dielectric_f0_raw = nn.Parameter(
            _inv_sigmoid_tensor(initial_f0_fraction)
        )

    def material_parameters(self) -> Dict[str, torch.Tensor]:
        base = torch.sigmoid(self.base_raw)
        metallic = torch.sigmoid(self.metallic_raw)
        roughness = ROUGHNESS_MIN + (ROUGHNESS_MAX - ROUGHNESS_MIN) * torch.sigmoid(
            self.roughness_raw
        )
        dielectric_f0 = DIELECTRIC_F0_MIN + (
            DIELECTRIC_F0_MAX - DIELECTRIC_F0_MIN
        ) * torch.sigmoid(self.dielectric_f0_raw)
        return {
            "base_color_rgb": base,
            "metallic": metallic,
            "roughness": roughness,
            "dielectric_f0": dielectric_f0,
        }

    def forward(self, wi: torch.Tensor, wo: torch.Tensor) -> torch.Tensor:
        if wi.ndim != 2 or wi.shape != wo.shape or wi.shape[1] != 3:
            raise ValueError("wi and wo must have matching shape (B, 3)")
        pars = self.material_parameters()
        base = pars["base_color_rgb"]
        metallic = pars["metallic"]
        roughness = pars["roughness"]
        dielectric_f0 = pars["dielectric_f0"]

        ci = wi[:, 2].clamp(0.0, 1.0)
        co = wo[:, 2].clamp(0.0, 1.0)
        half = wi + wo
        half_norm = torch.sqrt(torch.sum(half * half, dim=1).clamp_min(1e-16))
        nh = (half[:, 2] / half_norm).clamp(0.0, 1.0)
        vh = 0.5 * (
            torch.sum(wi * half, dim=1) + torch.sum(wo * half, dim=1)
        ) / half_norm
        vh = vh.clamp(0.0, 1.0)

        alpha = roughness.square()
        alpha2 = alpha.square()
        denom = nh.square() * (alpha2 - 1.0) + 1.0
        D = alpha2 / (PI * denom.square().clamp_min(1e-12))

        # G1(v) / (n.v) is finite at grazing incidence.  With the standard
        # separable Smith GGX factor G=G1(i)G1(o), this cancels the 4 ci co
        # denominator in the specular BRDF without a 0/0 singularity.
        g_over_i = 2.0 / (
            ci + torch.sqrt(alpha2 + (1.0 - alpha2) * ci.square()).clamp_min(1e-12)
        )
        g_over_o = 2.0 / (
            co + torch.sqrt(alpha2 + (1.0 - alpha2) * co.square()).clamp_min(1e-12)
        )
        f0 = metallic * base + (1.0 - metallic) * dielectric_f0
        F0 = f0.unsqueeze(0).expand(wi.shape[0], -1)
        fresnel = F0 + (1.0 - F0) * torch.pow((1.0 - vh).clamp(0.0, 1.0), 5.0).unsqueeze(1)
        specular = (
            D.unsqueeze(1)
            * fresnel
            * g_over_i.unsqueeze(1)
            * g_over_o.unsqueeze(1)
            / 4.0
        )
        diffuse = (
            (1.0 - metallic) * base.unsqueeze(0) / PI
        ).expand(wi.shape[0], -1)
        return (diffuse + specular).clamp_min(1e-10)


class ResidualMLP(nn.Module):
    """Small reciprocal correction: log-gain = bound * tanh(MLP(features))."""

    def __init__(self, n_features: int, hidden: int = 48) -> None:
        super().__init__()
        self.fc1 = nn.Linear(int(n_features), int(hidden))
        self.fc2 = nn.Linear(int(hidden), int(hidden))
        self.fc3 = nn.Linear(int(hidden), 3)
        nn.init.zeros_(self.fc3.weight)
        nn.init.zeros_(self.fc3.bias)

    def forward(self, features: torch.Tensor) -> torch.Tensor:
        hidden = F.silu(self.fc1(features))
        hidden = F.silu(self.fc2(hidden))
        return MAX_LOG_GAIN * torch.tanh(self.fc3(hidden))


class LogIntensities(nn.Module):
    """Positive per-light scalars; the anchor light is fixed to exactly one."""

    def __init__(self, n_lights: int, anchor: int, initial: torch.Tensor) -> None:
        super().__init__()
        n_lights = int(n_lights)
        anchor = int(anchor)
        if not (0 <= anchor < n_lights):
            raise ValueError("anchor light index is out of range")
        self.n_lights = n_lights
        self.anchor = anchor
        initial = torch.as_tensor(initial, dtype=torch.float32)
        if initial.shape != (n_lights,):
            raise ValueError("initial intensity vector has the wrong shape")
        initial_log = torch.log(initial.clamp_min(1e-6))
        relative = initial_log - initial_log[anchor]
        mask = torch.ones(n_lights, dtype=torch.bool)
        mask[anchor] = False
        self.register_buffer("anchor_mask", mask)
        self.raw = nn.Parameter(relative[mask].clone())
        self.register_buffer("anchor_log_value", relative[anchor].clone())

    def values(self) -> torch.Tensor:
        full = torch.zeros(
            self.n_lights,
            dtype=self.raw.dtype,
            device=self.raw.device,
        )
        full = full + self.anchor_log_value
        full = full.masked_scatter(self.anchor_mask, self.raw)
        # A fixed scalar gauge removes the common exposure ambiguity.  The
        # clamp only guards numerical optimization, never sees truth.
        full = full.clamp(-7.0, 7.0)
        return torch.exp(full)


# ---------------------------------------------------------------------------
# Training and evaluation
# ---------------------------------------------------------------------------


def _fit(
    *,
    model: PaintGGX,
    residual: Optional[ResidualMLP],
    intensities: LogIntensities,
    features_normalized: torch.Tensor,
    wi: torch.Tensor,
    wo: torch.Tensor,
    light_ids: torch.Tensor,
    rgb: torch.Tensor,
    target_log: torch.Tensor,
    target_scale: torch.Tensor,
    train_idx: torch.Tensor,
    steps: int,
    batch_size: int,
    seed: int,
    lr: float,
    intensity_lr: float,
    residual_weight: float,
    label: str,
) -> List[Dict[str, float]]:
    """Fixed-length minibatch optimization using training rows only."""
    if steps <= 0:
        raise ValueError("steps must be positive")
    n_train = int(train_idx.numel())
    if n_train == 0:
        raise ValueError("training split is empty")
    effective_batch = min(int(batch_size), n_train)
    if effective_batch <= 0:
        raise ValueError("batch_size must be positive")

    model.train()
    if residual is not None:
        residual.train()
    groups: List[Dict[str, object]] = [
        {"params": list(model.parameters()), "lr": float(lr), "weight_decay": 1e-5},
        {
            "params": list(intensities.parameters()),
            "lr": float(intensity_lr),
            "weight_decay": 0.0,
        },
    ]
    if residual is not None:
        groups.append(
            {
                "params": list(residual.parameters()),
                "lr": float(lr),
                "weight_decay": 1e-5,
            }
        )
    optimizer = torch.optim.Adam(groups, betas=(0.9, 0.99), eps=1e-8)

    def schedule(step: int) -> float:
        progress = min(max(float(step) / float(steps), 0.0), 1.0)
        return 0.08 + 0.92 * 0.5 * (1.0 + math.cos(math.pi * progress))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, schedule)
    generator = torch.Generator(device="cpu")
    generator.manual_seed(int(seed))
    history: List[Dict[str, float]] = []
    report_every = max(1, int(steps) // 20)
    parameters = [p for group in optimizer.param_groups for p in group["params"]]
    # Drop duplicate tensor references while preserving order for clipping.
    unique_parameters: List[torch.Tensor] = []
    seen = set()
    for parameter in parameters:
        ident = id(parameter)
        if ident not in seen:
            seen.add(ident)
            unique_parameters.append(parameter)

    for step in range(1, int(steps) + 1):
        optimizer.zero_grad(set_to_none=True)
        local = torch.randint(
            0, n_train, (effective_batch,), generator=generator, dtype=torch.int64
        )
        batch = train_idx[local.to(train_idx.device)]
        physical = model(wi[batch], wo[batch])
        if residual is None:
            log_gain = None
            correction = None
        else:
            log_gain = residual(features_normalized[batch])
            correction = torch.exp(log_gain)
        s = intensities.values()[light_ids[batch]].unsqueeze(1)
        predicted = s * physical
        if correction is not None:
            predicted = predicted * correction
        predicted = predicted.clamp_min(1e-12)
        data_loss = F.mse_loss(
            torch.log1p(predicted / target_scale),
            target_log[batch],
        )
        if log_gain is None:
            regularization = predicted.new_zeros(())
        else:
            regularization = float(residual_weight) * torch.mean(log_gain.square())
        loss = data_loss + regularization
        if not torch.isfinite(loss):
            raise RuntimeError(f"{label}: non-finite loss at step {step}")
        loss.backward()
        grad_norm = torch.nn.utils.clip_grad_norm_(unique_parameters, 5.0)
        if not torch.isfinite(grad_norm):
            raise RuntimeError(f"{label}: non-finite gradient at step {step}")
        optimizer.step()
        scheduler.step()
        if step == 1 or step == int(steps) or step % report_every == 0:
            history.append(
                {
                    "step": int(step),
                    "data_log_loss": float(data_loss.detach().cpu()),
                    "residual_regularizer": float(regularization.detach().cpu()),
                    "total_loss": float(loss.detach().cpu()),
                }
            )
    return history


def _predict_all(
    model: PaintGGX,
    residual: Optional[ResidualMLP],
    intensities: LogIntensities,
    wi: torch.Tensor,
    wo: torch.Tensor,
    features_normalized: torch.Tensor,
    light_ids: torch.Tensor,
) -> Tuple[np.ndarray, np.ndarray, Optional[np.ndarray]]:
    """Return scaled prediction, scaled physical component, optional log-gain."""
    model.eval()
    if residual is not None:
        residual.eval()
    with torch.no_grad():
        physical = model(wi, wo)
        s = intensities.values()[light_ids].unsqueeze(1)
        physical_scaled = s * physical
        if residual is None:
            pred = physical_scaled
            log_gain_np: Optional[np.ndarray] = None
        else:
            log_gain = residual(features_normalized)
            pred = physical_scaled * torch.exp(log_gain)
            log_gain_np = log_gain.detach().cpu().numpy().astype(np.float32)
        pred_np = pred.detach().cpu().numpy().astype(np.float32)
        physical_np = physical_scaled.detach().cpu().numpy().astype(np.float32)
    if not np.isfinite(pred_np).all() or not np.isfinite(physical_np).all():
        raise RuntimeError("prediction contains non-finite values")
    return pred_np, physical_np, log_gain_np


def _error_metrics(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, object]:
    y = np.asarray(y_true, dtype=np.float64)
    p = np.asarray(y_pred, dtype=np.float64)
    if y.shape != p.shape or y.ndim != 2 or y.shape[1] != 3:
        raise ValueError("metric inputs must have matching (N, 3) shapes")
    err = p - y
    sse = float(np.sum(err * err))
    true_energy = float(np.sum(y * y))
    rms_true = math.sqrt(true_energy / max(y.size, 1))
    mse = sse / max(y.size, 1)
    rmse = math.sqrt(mse)
    mae = float(np.mean(np.abs(err))) if y.size else float("nan")
    centered = y - y.mean(axis=0, keepdims=True)
    sst = float(np.sum(centered * centered))

    def scalar_metrics(a: np.ndarray, b: np.ndarray) -> Dict[str, float]:
        e = b - a
        s = float(np.sum(e * e))
        r2 = float("nan")
        cc = a - a.mean(axis=0, keepdims=True) if a.ndim == 2 else a - a.mean()
        total = float(np.sum(cc * cc))
        if total > 1e-20:
            r2 = 1.0 - s / total
        out: Dict[str, float] = {
            "rmse": math.sqrt(s / max(a.size, 1)),
            "mae": float(np.mean(np.abs(e))),
        }
        if not math.isnan(r2):
            out["r2"] = r2
        return out

    result: Dict[str, object] = {
        "n_rows": int(y.shape[0]),
        "n_values": int(y.size),
        "rmse": rmse,
        "mae": mae,
        "relative_rmse": math.sqrt(sse / true_energy) if true_energy > 0 else None,
        "rms_true": rms_true,
        "bias": float(np.mean(err)),
        "r2": (1.0 - sse / sst) if sst > 1e-20 else None,
    }
    result["per_channel"] = [
        scalar_metrics(y[:, channel : channel + 1], p[:, channel : channel + 1])
        for channel in range(3)
    ]
    for entry in result["per_channel"]:  # type: ignore[assignment]
        entry.pop("r2", None)
    if not math.isfinite(float(result["rmse"])):
        raise RuntimeError("non-finite RMSE")
    return result


def _json_compatible(obj):
    if isinstance(obj, dict):
        return {str(k): _json_compatible(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_json_compatible(v) for v in obj]
    if isinstance(obj, np.ndarray):
        return _json_compatible(obj.tolist())
    if isinstance(obj, (np.bool_, bool)):
        return bool(obj)
    if isinstance(obj, (np.floating, float)):
        value = float(obj)
        if not math.isfinite(value):
            return None
        return value
    if isinstance(obj, (np.integer, int)):
        return int(obj)
    if obj is None or isinstance(obj, str):
        return obj
    raise TypeError(f"cannot JSON-serialize {type(obj)!r}")


def _material_to_numbers(model: PaintGGX) -> Dict[str, object]:
    with torch.no_grad():
        pars = model.material_parameters()
        base = pars["base_color_rgb"].detach().cpu().numpy().astype(float)
        metallic = float(pars["metallic"].detach().cpu())
        roughness = float(pars["roughness"].detach().cpu())
        dielectric_f0 = float(pars["dielectric_f0"].detach().cpu())
    f0 = metallic * base + (1.0 - metallic) * dielectric_f0
    return {
        "base_color_rgb": [float(v) for v in base],
        "metallic": metallic,
        "roughness": roughness,
        "dielectric_f0": dielectric_f0,
        "derived": {
            "ggx_alpha": roughness * roughness,
            "f0_rgb": [float(v) for v in f0],
            "diffuse_rgb": [float(v) for v in (1.0 - metallic) * base],
        },
    }


# ---------------------------------------------------------------------------
# Optional truth is read only after fitting has completed
# ---------------------------------------------------------------------------


_INTENSITY_TRUTH_KEYS = (
    "light_intensity",
    "light_intensities",
    "true_light_intensity",
    "true_light_intensities",
    "intensity_true",
    "true_intensity",
    "intensities",
    "intensity",
)

_MATERIAL_TRUTH_KEYS = {
    "roughness": ("true_roughness", "roughness_true", "truth_roughness"),
    "metallic": ("true_metallic", "metallic_true", "truth_metallic"),
    "dielectric_f0": (
        "true_dielectric_f0",
        "dielectric_f0_true",
        "truth_dielectric_f0",
    ),
    "base_color_rgb": (
        "true_base_color",
        "true_base_color_rgb",
        "base_color_true",
        "truth_base_color",
    ),
}


def _truth_intensity_after_training(
    input_path: Path,
    light_ids: np.ndarray,
    n_lights: int,
) -> Tuple[Optional[np.ndarray], Dict[str, object]]:
    """Load optional truth solely for post-hoc reporting; never call before fit."""
    info: Dict[str, object] = {
        "available": False,
        "used_for_fit": False,
        "source_key": None,
        "interpretation": None,
    }
    with np.load(input_path, allow_pickle=False) as data:
        key = next((k for k in _INTENSITY_TRUTH_KEYS if k in data.files), None)
        if key is None:
            info["reason"] = "no optional truth intensity key was present"
            return None, info
        arr = np.asarray(data[key], dtype=np.float64)
    if not np.isfinite(arr).all() or np.any(arr <= 0.0):
        info["reason"] = "optional truth intensity array is non-finite or non-positive"
        return None, info
    n_rows = int(light_ids.size)
    within_group_std = 0.0
    if arr.ndim == 2 and arr.shape[1] == 1:
        arr = arr[:, 0]
    if arr.ndim == 1 and arr.shape[0] == n_rows:
        values = np.empty(n_lights, dtype=np.float64)
        for light in range(n_lights):
            rows = arr[light_ids == light]
            if rows.size == 0:
                info["reason"] = "per-row truth intensity does not cover every light"
                return None, info
            within_group_std = max(
                within_group_std,
                float(np.max(np.abs(rows - rows.mean()))),
            )
            values[light] = float(rows.mean())
        interpretation = "per_row_then_group_mean"
    elif arr.ndim == 1 and arr.shape[0] == n_lights:
        values = arr.copy()
        interpretation = "per_light_in_first_appearance_group_order"
    else:
        info["reason"] = (
            f"optional truth intensity shape {list(arr.shape)} is neither "
            f"(N,) nor ({n_lights},)"
        )
        return None, info
    info.update(
        {
            "available": True,
            "source_key": key,
            "interpretation": interpretation,
            "within_group_max_abs_deviation": float(within_group_std),
        }
    )
    return values, info


def _intensity_error_metrics(
    recovered: np.ndarray,
    truth: np.ndarray,
    anchor: int,
) -> Dict[str, object]:
    recovered = np.asarray(recovered, dtype=np.float64)
    truth = np.asarray(truth, dtype=np.float64)
    if recovered.shape != truth.shape:
        raise ValueError("recovered and truth intensity shapes differ")
    denom = float(np.dot(recovered, recovered))
    scale = float(np.dot(recovered, truth) / denom) if denom > 0 else float("nan")
    aligned = scale * recovered
    err = aligned - truth
    true_rms = math.sqrt(float(np.mean(truth * truth)))
    recovery = {
        "n_lights": int(truth.size),
        "gauge_scale_to_truth": scale,
        "rmse_after_common_scale": math.sqrt(float(np.mean(err * err))),
        "mae_after_common_scale": float(np.mean(np.abs(err))),
        "relative_rmse_after_common_scale": math.sqrt(
            float(np.mean(err * err))
        ) / max(true_rms, 1e-20),
        "max_abs_relative_error_after_common_scale": float(
            np.max(np.abs(err) / np.maximum(np.abs(truth), 1e-20))
        ),
    }
    if truth.size >= 2 and np.std(truth) > 0 and np.std(recovered) > 0:
        recovery["pearson_correlation"] = float(np.corrcoef(recovered, truth)[0, 1])
    else:
        recovery["pearson_correlation"] = None
    # Also report the primary gauge directly: anchor set to one on both sides.
    anchored_truth = truth * (float(recovered[anchor]) / float(truth[anchor]))
    anchored_err = recovered - anchored_truth
    recovery["anchor_id"] = int(anchor)
    recovery["anchored_rmse"] = math.sqrt(
        float(np.mean(anchored_err * anchored_err))
    )
    recovery["anchored_relative_rmse"] = recovery["anchored_rmse"] / max(
        math.sqrt(float(np.mean(anchored_truth * anchored_truth))), 1e-20
    )
    recovery["anchored_mae"] = float(np.mean(np.abs(anchored_err)))
    recovery["per_light"] = [
        {
            "light_id": int(light),
            "truth": float(truth[light]),
            "recovered_anchor_gauge": float(recovered[light]),
            "truth_anchor_gauge": float(anchored_truth[light]),
            "anchored_absolute_error": float(abs(anchored_err[light])),
            "truth_common_scale_aligned": float(aligned[light]),
            "common_scale_absolute_error": float(abs(err[light])),
        }
        for light in range(truth.size)
    ]
    return recovery


def _truth_material_after_training(
    input_path: Path,
    recovered: Dict[str, object],
) -> Dict[str, object]:
    """Load optional truth material scalars/vectors after training, for reporting."""
    out: Dict[str, object] = {"available": False, "used_for_fit": False, "fields": {}}
    with np.load(input_path, allow_pickle=False) as data:
        for name, candidates in _MATERIAL_TRUTH_KEYS.items():
            key = next((k for k in candidates if k in data.files), None)
            if key is None:
                continue
            arr = np.asarray(data[key], dtype=np.float64)
            if not np.isfinite(arr).all():
                continue
            if name == "base_color_rgb":
                if arr.size % 3 != 0:
                    continue
                flat = arr.reshape(-1, 3)
                if flat.shape[0] == 0:
                    continue
                true_values = np.mean(flat, axis=0)
                got = np.asarray(recovered[name], dtype=np.float64)
                entry = {
                    "source_key": key,
                    "truth": [float(v) for v in true_values],
                    "absolute_error": [float(v) for v in np.abs(got - true_values)],
                }
            else:
                true_value = float(np.mean(arr))
                got_value = float(recovered[name])
                entry = {
                    "source_key": key,
                    "truth": true_value,
                    "absolute_error": abs(got_value - true_value),
                }
            out["fields"][name] = entry
    out["available"] = bool(out["fields"])
    return out


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Joint differentiable inverse rendering of measured BRDF rows "
            "with per-light scalar uncertain illumination, isotropic GGX and "
            "a small reciprocal neural residual."
        )
    )
    parser.add_argument("input", type=Path, help="input .npz with wi, wo, rgb")
    parser.add_argument("out_dir", type=Path, help="output directory")
    parser.add_argument("--steps", type=int, default=1600, help="optimizer steps")
    parser.add_argument("--seed", type=int, default=37, help="split and training seed")
    parser.add_argument("--batch-size", type=int, default=1024)
    parser.add_argument("--lr", type=float, default=2.5e-3)
    parser.add_argument("--intensity-lr", type=float, default=2.5e-2)
    parser.add_argument(
        "--residual-reg",
        type=float,
        default=0.005,
        help="coefficient of mean squared neural log-gain",
    )
    parser.add_argument("--hidden", type=int, default=48)
    parser.add_argument("--val-fraction", type=float, default=0.2)
    parser.add_argument("--group-tol-deg", type=float, default=0.25)
    parser.add_argument(
        "--device",
        choices=("cpu", "cuda", "auto"),
        default="cpu",
        help="CPU default is bitwise-friendlier for this small problem",
    )
    parser.add_argument(
        "--no-neural",
        action="store_true",
        help="skip the primary neural-correction run and report GGX-only only",
    )
    parser.add_argument(
        "--input-already-scaled",
        action="store_true",
        help=(
            "do not apply the default simulated lamp-gain protocol; treat input "
            "rgb as already scaled and use optional truth arrays only after fit"
        ),
    )
    return parser


def main(argv: Optional[Sequence[str]] = None) -> None:
    args = _build_parser().parse_args(argv)
    started = time.time()
    if args.steps <= 0:
        raise ValueError("--steps must be positive")
    if args.batch_size <= 0:
        raise ValueError("--batch-size must be positive")
    if args.hidden <= 0:
        raise ValueError("--hidden must be positive")
    if args.lr <= 0.0 or args.intensity_lr <= 0.0:
        raise ValueError("learning rates must be positive")
    if args.residual_reg < 0.0:
        raise ValueError("--residual-reg must be non-negative")
    if args.device == "auto":
        device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    else:
        device = torch.device(args.device)
    if device.type == "cuda" and not torch.cuda.is_available():
        raise ValueError("CUDA was requested but is not available")

    np.random.seed(int(args.seed))
    torch.manual_seed(int(args.seed))
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(int(args.seed))

    with np.load(args.input, allow_pickle=False) as data:
        missing = [name for name in ("wi", "wo", "rgb") if name not in data.files]
        if missing:
            raise ValueError(f"input is missing required arrays: {', '.join(missing)}")
        wi_np = _sanitize_directions(data["wi"], "wi")
        wo_np = _sanitize_directions(data["wo"], "wo")
        if wi_np.shape[0] != wo_np.shape[0]:
            raise ValueError("wi and wo must contain the same number of rows")
        rgb_measured_np, n_negative_clipped = _sanitize_rgb(
            data["rgb"], wi_np.shape[0]
        )
        input_index_np = np.asarray(data["index"]) if "index" in data.files else None
        if input_index_np is not None and input_index_np.shape[0] != wi_np.shape[0]:
            raise ValueError("optional input index has a different row count")
    n_rows = int(wi_np.shape[0])
    if n_rows < 4:
        raise ValueError("at least four measurement rows are required")

    light_ids, light_centres = direction_groups(wi_np, args.group_tol_deg)
    outgoing_ids, outgoing_centres = direction_groups(wo_np, args.group_tol_deg)
    n_lights = int(light_centres.shape[0])
    if n_lights < 2:
        raise ValueError("at least two discrete incident directions are required")
    n_outgoing = int(outgoing_centres.shape[0])
    if n_outgoing < 2:
        raise ValueError("at least two discrete outgoing directions are required")

    train_idx_np, val_idx_np, split_info = holdout_by_outgoing_group(
        outgoing_ids,
        float(args.val_fraction),
        int(args.seed),
        light_group=light_ids,
        n_lights=n_lights,
    )
    split_info["grouping_tolerance_deg"] = float(args.group_tol_deg)
    split_info["n_incident_light_groups"] = n_lights
    split_info["n_outgoing_direction_groups"] = n_outgoing

    # Choose the exposure anchor from geometry alone (training row counts), so
    # selecting the gauge never depends on any intensity value or truth.
    train_light_counts_for_anchor = np.bincount(
        light_ids[train_idx_np], minlength=n_lights
    )
    anchor = int(np.argmax(train_light_counts_for_anchor))

    protocol_gain_np: Optional[np.ndarray] = None
    if args.input_already_scaled:
        rgb_np = rgb_measured_np.copy()
        protocol_info: Dict[str, object] = {
            "enabled": False,
            "mode": "input_rgb_used_as_already_scaled_observation",
            "truth_used_for_fit": False,
            "truth_used_to_form_protocol_observations": False,
            "note": (
                "No synthetic observation gains were applied. Any optional "
                "truth arrays are opened only after fitting completes."
            ),
        }
    else:
        protocol_gain_np, simulated_info = simulate_lamp_gains(
            n_lights, anchor, int(args.seed)
        )
        rgb_np = (
            rgb_measured_np.astype(np.float64)
            * protocol_gain_np[light_ids, None].astype(np.float64)
        ).astype(np.float32)
        if not np.isfinite(rgb_np).all() or np.any(rgb_np <= 0.0):
            raise RuntimeError("simulated lamp-gain protocol produced invalid targets")
        protocol_info = {
            **simulated_info,
            "mode": "simulated_per_light_scalar_gain_applied_to_input_rgb",
            "truth_used_for_fit": False,
            "truth_used_to_form_protocol_observations": True,
            "truth_intensity_anchor_gauge": [
                float(v) for v in protocol_gain_np
            ],
            "truth_use_detail": (
                "The gains multiply observations to create the protocol target. "
                "They are never passed to the loss, optimizer, initialization, "
                "feature normalization, schedule or checkpoint selection."
            ),
        }

    features_np = reciprocal_features(wi_np, wo_np)
    train_idx = torch.as_tensor(train_idx_np, dtype=torch.long, device=device)
    val_idx = torch.as_tensor(val_idx_np, dtype=torch.long, device=device)
    features = torch.as_tensor(features_np, dtype=torch.float32, device=device)
    feature_mean = features[train_idx].mean(dim=0)
    feature_std = features[train_idx].std(dim=0, unbiased=False).clamp_min(1e-3)
    features_normalized = (features - feature_mean) / feature_std
    wi = torch.as_tensor(wi_np, dtype=torch.float32, device=device)
    wo = torch.as_tensor(wo_np, dtype=torch.float32, device=device)
    rgb = torch.as_tensor(rgb_np, dtype=torch.float32, device=device)
    light_tensor = torch.as_tensor(light_ids, dtype=torch.long, device=device)

    # All initialization statistics below use training rows only.
    train_y_np = rgb_np[train_idx_np].astype(np.float64)
    target_scale_np = np.quantile(train_y_np, 0.80, axis=0)
    floor_scale = np.maximum(np.max(np.abs(train_y_np), axis=0) * 1e-4, 1e-8)
    target_scale_np = np.maximum(target_scale_np, floor_scale)
    target_scale = torch.as_tensor(
        target_scale_np.astype(np.float32), dtype=torch.float32, device=device
    )
    target_log = torch.log1p(rgb / target_scale)

    light_luminance = np.zeros(n_lights, dtype=np.float64)
    light_counts = np.zeros(n_lights, dtype=np.float64)
    train_light = light_ids[train_idx_np]
    for light in range(n_lights):
        rows = train_light == light
        light_counts[light] = int(np.sum(rows))
        if np.any(rows):
            light_luminance[light] = float(
                np.mean(np.sum(train_y_np[rows], axis=1))
            )
    if np.any(light_counts == 0):
        raise ValueError("a light has no training rows after the holdout")
    anchor_luminance = max(float(light_luminance[anchor]), 1e-12)
    initial_intensity_np = np.maximum(light_luminance / anchor_luminance, 0.05)
    initial_intensity_np[anchor] = 1.0
    initial_intensity = torch.as_tensor(
        initial_intensity_np.astype(np.float32), dtype=torch.float32, device=device
    )
    mean_initial_intensity = max(
        float(np.mean(initial_intensity_np[train_light])), 1e-6
    )
    base_init = np.clip(
        PI * np.median(train_y_np, axis=0) / mean_initial_intensity,
        0.02,
        0.85,
    )
    initial_material = {
        "base_color_rgb": [float(v) for v in base_init],
        "metallic": 0.10,
        "roughness": 0.42,
        "dielectric_f0": 0.04,
    }

    torch.manual_seed(int(args.seed))
    full_model = PaintGGX(base_init).to(device)
    full_residual = ResidualMLP(N_FEATURES, args.hidden).to(device)
    ablation_model = PaintGGX(base_init).to(device)
    ablation_model.load_state_dict(full_model.state_dict())
    full_intensities = LogIntensities(n_lights, anchor, initial_intensity).to(device)
    ablation_intensities = LogIntensities(n_lights, anchor, initial_intensity).to(device)

    fit_common = dict(
        model=None,
        residual=None,
        intensities=None,
        features_normalized=features_normalized,
        wi=wi,
        wo=wo,
        light_ids=light_tensor,
        rgb=rgb,
        target_log=target_log,
        target_scale=target_scale,
        train_idx=train_idx,
        steps=int(args.steps),
        batch_size=int(args.batch_size),
        seed=int(args.seed),
        lr=float(args.lr),
        intensity_lr=float(args.intensity_lr),
        residual_weight=float(args.residual_reg),
    )

    # GGX-only ablation: no neural correction at any point.
    ablation_history = _fit(
        **{
            **fit_common,
            "model": ablation_model,
            "intensities": ablation_intensities,
            "label": "ggx-only ablation",
        }
    )
    ablation_pred, ablation_physical, _ = _predict_all(
        ablation_model,
        None,
        ablation_intensities,
        wi,
        wo,
        features_normalized,
        light_tensor,
    )
    ablation_pars = _material_to_numbers(ablation_model)
    ablation_s = (
        ablation_intensities.values().detach().cpu().numpy().astype(np.float64)
    )

    if not args.no_neural:
        full_history = _fit(
            **{
                **fit_common,
                "model": full_model,
                "residual": full_residual,
                "intensities": full_intensities,
                "label": "neural-correction model",
            }
        )
        full_pred, full_physical_component, full_log_gain = _predict_all(
            full_model,
            full_residual,
            full_intensities,
            wi,
            wo,
            features_normalized,
            light_tensor,
        )
    else:
        full_history = []
        full_pred = ablation_pred.copy()
        full_physical_component = ablation_physical.copy()
        full_log_gain = None
        full_model = ablation_model
        full_intensities = ablation_intensities
        full_residual = None

    full_pars = _material_to_numbers(full_model)
    full_s = full_intensities.values().detach().cpu().numpy().astype(np.float64)

    # External truth is first opened here -- after all fitting is finished.
    # In the default protocol mode the deterministic simulated gains are the
    # reporting truth; they entered optimization only through the scaled data.
    external_truth: Optional[np.ndarray] = None
    if args.input_already_scaled:
        external_truth, external_truth_info = _truth_intensity_after_training(
            args.input, light_ids, n_lights
        )
    else:
        external_truth_info = {
            "available": False,
            "used_for_fit": False,
            "reason": "external truth not queried while simulated protocol is active",
        }
    if protocol_gain_np is not None:
        truth_intensity = protocol_gain_np.astype(np.float64)
        truth_intensity_info = {
            "available": True,
            "used_for_fit": False,
            "source": "deterministic_protocol_simulation",
        }
    else:
        truth_intensity = external_truth
        truth_intensity_info = external_truth_info
    intensity_error: Optional[Dict[str, object]] = None
    if truth_intensity is not None:
        intensity_error = _intensity_error_metrics(full_s, truth_intensity, anchor)
    truth_anchor_gauge: Optional[List[float]] = None
    if truth_intensity is not None:
        normalized_truth = truth_intensity * (
            float(full_s[anchor]) / float(truth_intensity[anchor])
        )
        truth_anchor_gauge = [float(v) for v in normalized_truth]
    recovery_info: Dict[str, object] = {
        "available": truth_intensity is not None,
        "used_for_fit": False,
        "truth_info": truth_intensity_info,
        "truth_source": (
            "simulated_protocol_gains"
            if protocol_gain_np is not None
            else (
                "optional_truth_arrays_after_training"
                if external_truth is not None
                else "not_available"
            )
        ),
        "truth_intensity_anchor_gauge": truth_anchor_gauge,
        "recovered_intensity_anchor_gauge": [float(v) for v in full_s],
        "recovered_intensity_summary": {
            "min": float(np.min(full_s)),
            "max": float(np.max(full_s)),
            "max_over_min": float(np.max(full_s) / max(np.min(full_s), 1e-20)),
            "geometric_mean": float(np.exp(np.mean(np.log(np.maximum(full_s, 1e-20))))),
            "n_adjacent_sorted_gaps_below_1e-12": int(
                np.count_nonzero(np.abs(np.diff(np.sort(full_s))) < 1e-12)
            ),
        },
        "error_against_truth": intensity_error,
        "interpretation": (
            "Only relative intensity is identifiable: one achromatic common scale "
            "is fixed by the anchor. Error metrics align a common scalar and also "
            "report the anchor-normalized gauge. No truth is used in fitting."
        ),
        "ablation_ggx_only_anchor_gauge": [float(v) for v in ablation_s],
    }
    material_truth_info = _truth_material_after_training(args.input, full_pars)

    # Metrics on the observed-scaled-BRDF target; no row-wise post-hoc selection.
    full_train_metrics = _error_metrics(rgb_np[train_idx_np], full_pred[train_idx_np])
    full_val_metrics = _error_metrics(rgb_np[val_idx_np], full_pred[val_idx_np])
    ablation_train_metrics = _error_metrics(
        rgb_np[train_idx_np], ablation_pred[train_idx_np]
    )
    ablation_val_metrics = _error_metrics(rgb_np[val_idx_np], ablation_pred[val_idx_np])
    full_phys_train_metrics = _error_metrics(
        rgb_np[train_idx_np], full_physical_component[train_idx_np]
    )
    full_phys_val_metrics = _error_metrics(
        rgb_np[val_idx_np], full_physical_component[val_idx_np]
    )

    def training_transform_rmse(indices: np.ndarray, prediction: np.ndarray) -> float:
        target_log_np = np.log1p(rgb_np[indices] / target_scale_np.astype(np.float32))
        pred_log_np = np.log1p(prediction[indices] / target_scale_np.astype(np.float32))
        return float(
            np.sqrt(np.mean((pred_log_np.astype(np.float64) - target_log_np) ** 2))
        )

    full_train_metrics["log1p_target_rmse"] = training_transform_rmse(
        train_idx_np, full_pred
    )
    full_val_metrics["log1p_target_rmse"] = training_transform_rmse(
        val_idx_np, full_pred
    )
    ablation_train_metrics["log1p_target_rmse"] = training_transform_rmse(
        train_idx_np, ablation_pred
    )
    ablation_val_metrics["log1p_target_rmse"] = training_transform_rmse(
        val_idx_np, ablation_pred
    )

    residual_stats: Dict[str, object] = {"enabled": full_log_gain is not None}
    if full_log_gain is not None:
        residual_stats.update(
            {
                "form": (
                    "multiplicative isotropic residual: "
                    "f = f_GGX * exp(2*tanh(MLP(symmetric_features)))"
                ),
                "features": list(FEATURE_NAMES),
                "hidden_width": int(args.hidden),
                "feature_normalization": "train-only mean and population std",
                "feature_mean_train": [float(v) for v in feature_mean.detach().cpu()],
                "feature_std_train": [float(v) for v in feature_std.detach().cpu()],
                "log_gain_bound": float(MAX_LOG_GAIN),
                "correction_range": [
                    float(math.exp(-MAX_LOG_GAIN)),
                    float(math.exp(MAX_LOG_GAIN)),
                ],
                "mean_squared_log_gain_train": float(
                    np.mean(full_log_gain[train_idx_np].astype(np.float64) ** 2)
                ),
                "mean_squared_log_gain_val": float(
                    np.mean(full_log_gain[val_idx_np].astype(np.float64) ** 2)
                ),
                "mean_abs_log_gain_val": float(np.mean(np.abs(full_log_gain[val_idx_np]))),
                "n_parameters": int(sum(p.numel() for p in full_residual.parameters())),
                "reciprocal_by_construction": True,
                "isotropic_by_construction": True,
                "residual_regularizer_coefficient": float(args.residual_reg),
                "note": (
                    "The network is zero-initialized in its output layer; the "
                    "GGX-only refit is a separate ablation, not post-hoc removal."
                ),
            }
        )
    else:
        residual_stats.update(
            {"note": "primary neural correction was skipped with --no-neural"}
        )

    outputs = {
        "metrics": "metrics.json",
        "predictions": "pred.npz",
        "weights": "weights.pt",
    }
    metrics: Dict[str, object] = {
        "schema": "capture37-neural-inverse-rendering-v1",
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "seed": int(args.seed),
        "elapsed_seconds": float(time.time() - started),
        "summary": {
            "validation_rmse_neural_corrected": full_val_metrics["rmse"],
            "validation_rmse_ggx_only_ablation": ablation_val_metrics["rmse"],
            "validation_rmse_physical_component_of_neural_model": full_phys_val_metrics[
                "rmse"
            ],
            "intensity_relative_rmse_after_common_scale": (
                None
                if intensity_error is None
                else intensity_error["relative_rmse_after_common_scale"]
            ),
            "materials_are_effective_parameters_not_calibration": True,
        },
        "protocol": {
            "task": "differentiable neural inverse rendering under simulated lamp intensities",
            "calibration_claim": "not a vehicle or real lamp calibration",
            "observation_target": (
                "linear RGB BRDF multiplied by one lamp scalar per incident "
                "direction; in the default mode that scalar is a known simulated "
                "gain and the recovery challenge is to solve it without labels"
            ),
            "truth_used_for_fit": False,
            "truth_used_to_form_protocol_observations": (
                not bool(args.input_already_scaled)
            ),
            "validation_used_for_fit": False,
            "validation_guided_early_stopping": False,
            "validation_guided_checkpoint_selection": False,
            "controlled_inverse_rendering": True,
            "notes": [
                "Incident-direction groups are treated as distinct simulated lamps.",
                "All lamp weights are positive scalar and achromatic.",
                "A single anchor lamp intensity is fixed to one to remove common exposure ambiguity.",
                "Only the training split contributes to losses, gradients, initialization statistics, or schedules.",
                "The simulated gains are used only to form observations and for post-hoc scoring; they are never passed to the loss, optimizer or initialization.",
                "In --input-already-scaled mode, optional truth arrays are opened only after both fixed-length fits finish.",
            ],
            "simulation": protocol_info,
        },
        "input": {
            "n_rows": n_rows,
            "n_wi_float_columns": 3,
            "n_wo_float_columns": 3,
            "n_rgb_columns": 3,
            "rgb_space": "linear RGB BRDF",
            "directions": "unit vectors, local +Z normal, pointing away from the surface",
            "groups_tolerance_deg": float(args.group_tol_deg),
            "n_negative_rgb_values_clipped_to_zero": n_negative_clipped,
            "vector_columns_are_xyz": True,
            "rgb_measurement_is_unscaled_input": (
                not bool(args.input_already_scaled)
            ),
            "rgb_fit_target_is_scaled_observation": True,
        },
        "split": split_info,
        "training": {
            "steps_primary": int(args.steps),
            "steps_ggx_only_ablation": int(args.steps),
            "total_gradient_steps": int(args.steps) * (1 if args.no_neural else 2),
            "batch_size": int(args.batch_size),
            "optimizer": "Adam(betas=(0.9,0.99)) with fixed cosine decay to 8% lr",
            "learning_rate_model": float(args.lr),
            "learning_rate_intensity": float(args.intensity_lr),
            "residual_regularization": float(args.residual_reg),
            "gradient_global_norm_clip": 5.0,
            "target_scale_per_channel_from_train_q80": [
                float(v) for v in target_scale_np
            ],
            "objective": "mean squared error on log1p(predicted_observed_BRDF / train_q80_scale)",
            "selection": "last fixed-budget iterate only; no validation-based selection",
            "history_primary": full_history,
            "history_ggx_only_ablation": ablation_history,
            "device": str(device),
            "determinism": "fixed hashes of numpy/PyTorch RNG; CPU is the default",
        },
        "illumination": recovery_info,
        "material_parameters": {
            "model": "isotropic metallic/roughness GGX with tunable dielectric F0",
            "primary_neural_model": full_pars,
            "ggx_only_ablation": ablation_pars,
            "initial_primary": initial_material,
            "truth_comparison_after_training": material_truth_info,
            "limitations": (
                "Base colour, metallic, roughness and dielectric F0 are fitted to "
                "real MERL data only under this controlled forward model; they "
                "are effective parameters, not independently measured material "
                "constitutive properties."
            ),
        },
        "neural_residual": residual_stats,
        "errors": {
            "primary_neural_corrected": {
                "train": full_train_metrics,
                "validation": full_val_metrics,
                "description": (
                    "Final fixed-length joint model with GGX times learned "
                    "bounded reciprocal multiplicative residual and learned lamp scalars."
                ),
            },
            "ggx_only_ablation_refit": {
                "train": ablation_train_metrics,
                "validation": ablation_val_metrics,
                "description": (
                    "Separate GGX-only fit from identical initialization, "
                    "training split, fixed step budget and optimizer schedule; "
                    "no neural correction at any point."
                ),
            },
            "ggx_component_of_primary_model": {
                "train": full_phys_train_metrics,
                "validation": full_phys_val_metrics,
                "description": (
                    "Post-hoc diagnostic: remove only the learned log-gain from "
                    "the final primary model, keeping its jointly fitted GGX "
                    "parameter vector and lamp intensities. It is not the main ablation."
                ),
            },
            "metric_target": "observed scaled linear RGB BRDF (pred vs input rgb)",
        },
        "artifacts": outputs,
        "versions": {
            "python": ".".join(str(v) for v in __import__("sys").version_info[:3]),
            "numpy": np.__version__,
            "torch": torch.__version__,
        },
    }

    args.out_dir.mkdir(parents=True, exist_ok=True)
    with open(args.out_dir / "metrics.json", "w", encoding="utf-8") as handle:
        json.dump(_json_compatible(metrics), handle, indent=2, allow_nan=False)
        handle.write("\n")

    val_mask = np.zeros(n_rows, dtype=bool)
    val_mask[val_idx_np] = True
    pred_arrays = {
        "wi": wi_np.astype(np.float32),
        "wo": wo_np.astype(np.float32),
        "rgb": rgb_np.astype(np.float32),
        "rgb_observed": rgb_np.astype(np.float32),
        "rgb_measured": rgb_measured_np.astype(np.float32),
        "pred": full_pred,
        "pred_train": full_pred[train_idx_np],
        "pred_val": full_pred[val_idx_np],
        "pred_ggx_only_ablation": ablation_pred,
        "pred_ggx_only_ablation_train": ablation_pred[train_idx_np],
        "pred_ggx_only_ablation_val": ablation_pred[val_idx_np],
        "pred_ggx_component_of_primary": full_physical_component,
        "pred_ggx_component_of_primary_val": full_physical_component[val_idx_np],
        "train_idx": train_idx_np,
        "val_idx": val_idx_np,
        "val_mask": val_mask,
        "light_id": light_ids.astype(np.int64),
        "outgoing_group_id": outgoing_ids.astype(np.int64),
        "recovered_intensity": full_s.astype(np.float32),
        "recovered_intensity_ggx_only_ablation": ablation_s.astype(np.float32),
    }
    if full_log_gain is not None:
        pred_arrays["residual_log_gain"] = full_log_gain
    if input_index_np is not None:
        pred_arrays["index"] = input_index_np
    np.savez_compressed(args.out_dir / "pred.npz", **pred_arrays)

    checkpoint: Dict[str, object] = {
        "schema": "capture37-neural-inverse-rendering-weights-v1",
        "seed": int(args.seed),
        "feature_names": list(FEATURE_NAMES),
        "feature_mean_train": feature_mean.detach().cpu(),
        "feature_std_train": feature_std.detach().cpu(),
        "target_scale_q80": target_scale.detach().cpu(),
        "light_centres_pre_first_appearance": torch.as_tensor(light_centres),
        "light_anchor": int(anchor),
        "light_anchor_direction": light_centres[anchor].tolist(),
        "n_lights": int(n_lights),
        "shared": {
            "wi_normalization": "unit length in local +Z upper hemisphere",
            "target_transform": "log1p(rgb / target_scale_q80)",
            "log_gain_bound": float(MAX_LOG_GAIN),
            "residual_form": "f_ggx * exp(log_gain)",
            "primary_neural_model": {
                "paint_state_dict": full_model.state_dict(),
                "residual_state_dict": (
                    full_residual.state_dict() if full_residual is not None else None
                ),
                "intensity_state_dict": full_intensities.state_dict(),
                "recovered_intensity_anchor_gauge": torch.as_tensor(full_s),
                "material_parameters": full_pars,
            },
            "ggx_only_ablation": {
                "paint_state_dict": ablation_model.state_dict(),
                "intensity_state_dict": ablation_intensities.state_dict(),
                "recovered_intensity_anchor_gauge": torch.as_tensor(ablation_s),
                "material_parameters": ablation_pars,
            },
        },
        "config": {
            "steps": int(args.steps),
            "batch_size": int(args.batch_size),
            "learning_rate_model": float(args.lr),
            "learning_rate_intensity": float(args.intensity_lr),
            "residual_reg": float(args.residual_reg),
            "hidden": int(args.hidden),
            "val_fraction": float(args.val_fraction),
            "group_tol_deg": float(args.group_tol_deg),
            "device": str(device),
            "input_already_scaled": bool(args.input_already_scaled),
            "protocol_log_gain_span": float(PROTOCOL_LOG_GAIN_SPAN),
            "protocol_seed_offset": int(PROTOCOL_SEED_OFFSET),
        },
        "metrics_summary": {
            "primary_validation": full_val_metrics,
            "ggx_only_validation": ablation_val_metrics,
        },
    }
    torch.save(checkpoint, args.out_dir / "weights.pt")

    print(
        f"rows={n_rows} lights={n_lights} outgoing_groups={n_outgoing} "
        f"train={train_idx_np.size} val={val_idx_np.size}"
    )
    print(
        "validation RMSE: "
        f"neural={full_val_metrics['rmse']:.6g} "
        f"ggx_only_refit={ablation_val_metrics['rmse']:.6g}"
    )
    print("wrote metrics.json, pred.npz, weights.pt")


if __name__ == "__main__":
    main()
