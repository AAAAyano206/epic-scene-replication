"""IRIS-FIT R27-R32: learned part-aware, view-dependent colour residual field.

Public entry point:

    fit_view(xyz, normals, parts, observed_rgb, camera_centers, visible,
             options=None) -> (predict, stats)

``predict(camera_center)`` is an inference callable returning an ``[N, 3]``
float tensor in the same sRGB 0..1 convention as ``observed_rgb``.  The fit is
a small residual MLP over geometry, Fourier positional encodings, view and
mirror-reflection directions, and a learned part embedding.  Its per-point
anchor is a robust observed-colour baseline, not a mean over all views.

Only PyTorch and the Python standard library are used.  Importing this module
has no side effects; run this file directly for the small CPU self-test.
"""

from __future__ import annotations

import json
import math
from typing import Any, Mapping, Optional, Tuple

import torch
import torch.nn as nn
import torch.nn.functional as F

__all__ = ["fit_view"]


_DEFAULTS = {
    "steps": 400,
    "seed": 277,
    "batch": 8192,
    "lr": 3.0e-3,
    "weight_decay": 1.0e-4,
    "hidden_dim": 96,
    "hidden_layers": 2,
    "part_dim": 8,
    "pos_freqs": 6,
    "view_freqs": 4,
    "reflection_freqs": 4,
    "max_residual": 0.25,
    "huber_delta": 0.05,
    "highlight_margin": 0.12,
    "highlight_strength": 1.0,
    "eval_batch": 4096,
    "grad_clip": 1.0,
    "chunk_size": 32768,
}

_INT_KEYS = {
    "steps",
    "seed",
    "batch",
    "hidden_dim",
    "hidden_layers",
    "part_dim",
    "pos_freqs",
    "view_freqs",
    "reflection_freqs",
    "eval_batch",
    "chunk_size",
}

_FLOAT_KEYS = {
    "lr",
    "weight_decay",
    "max_residual",
    "huber_delta",
    "highlight_margin",
    "highlight_strength",
    "grad_clip",
}


def _normalise_options(options: Optional[Mapping[str, Any]]) -> Tuple[dict, list]:
    """Validate known options and return plain Python configuration values."""

    if options is None:
        supplied: dict = {}
    elif isinstance(options, Mapping):
        supplied = dict(options)
    else:
        raise TypeError("options must be a mapping or None")

    # A harmless readability alias; the documented name remains ``batch``.
    if "batch" not in supplied and "batch_size" in supplied:
        supplied["batch"] = supplied["batch_size"]

    cfg = dict(_DEFAULTS)
    for key in _DEFAULTS:
        if key in supplied:
            cfg[key] = supplied[key]
    ignored = sorted(
        str(key)
        for key in supplied
        if key not in _DEFAULTS and key != "batch_size"
    )

    for key in _INT_KEYS:
        value = cfg[key]
        if isinstance(value, bool):
            raise TypeError("option %r must be an integer" % key)
        try:
            ivalue = int(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("option %r must be an integer" % key) from exc
        if ivalue != value:
            raise ValueError("option %r must be an integer" % key)
        cfg[key] = ivalue

    for key in _FLOAT_KEYS:
        value = cfg[key]
        if isinstance(value, bool):
            raise TypeError("option %r must be numeric" % key)
        try:
            cfg[key] = float(value)
        except (TypeError, ValueError, OverflowError) as exc:
            raise ValueError("option %r must be numeric" % key) from exc

    if cfg["steps"] < 0:
        raise ValueError("options['steps'] must be >= 0")
    if cfg["batch"] < 1:
        raise ValueError("options['batch'] must be >= 1")
    if cfg["eval_batch"] < 1:
        raise ValueError("options['eval_batch'] must be >= 1")
    if cfg["hidden_dim"] < 4 or cfg["hidden_layers"] < 1:
        raise ValueError("hidden_dim must be >= 4 and hidden_layers >= 1")
    if cfg["part_dim"] < 1:
        raise ValueError("part_dim must be >= 1")
    for key in ("pos_freqs", "view_freqs", "reflection_freqs"):
        if cfg[key] < 0 or cfg[key] > 16:
            raise ValueError("option %r must be in [0, 16]" % key)
    if cfg["chunk_size"] < 1:
        raise ValueError("chunk_size must be >= 1")
    if cfg["lr"] <= 0.0 or not math.isfinite(cfg["lr"]):
        raise ValueError("lr must be finite and > 0")
    if cfg["weight_decay"] < 0.0 or not math.isfinite(cfg["weight_decay"]):
        raise ValueError("weight_decay must be finite and >= 0")
    if not (0.0 <= cfg["max_residual"] <= 1.0):
        raise ValueError("max_residual must be in [0, 1]")
    if not (math.isfinite(cfg["huber_delta"]) and cfg["huber_delta"] > 0.0):
        raise ValueError("huber_delta must be finite and > 0")
    if not (math.isfinite(cfg["highlight_margin"]) and cfg["highlight_margin"] > 0.0):
        raise ValueError("highlight_margin must be finite and > 0")
    if cfg["highlight_strength"] < 0.0 or not math.isfinite(cfg["highlight_strength"]):
        raise ValueError("highlight_strength must be finite and >= 0")
    if cfg["grad_clip"] < 0.0 or not math.isfinite(cfg["grad_clip"]):
        raise ValueError("grad_clip must be finite and >= 0")
    return cfg, ignored


def _validate_tensors(
    xyz: torch.Tensor,
    normals: torch.Tensor,
    parts: torch.Tensor,
    observed_rgb: torch.Tensor,
    camera_centers: torch.Tensor,
    visible: torch.Tensor,
) -> Tuple[int, int, torch.device]:
    tensors = {
        "xyz": xyz,
        "normals": normals,
        "parts": parts,
        "observed_rgb": observed_rgb,
        "camera_centers": camera_centers,
        "visible": visible,
    }
    for name, tensor in tensors.items():
        if not torch.is_tensor(tensor):
            raise TypeError("%s must be a torch.Tensor" % name)

    if xyz.ndim != 2 or xyz.shape[1] != 3:
        raise ValueError("xyz must have shape [N, 3]")
    n = int(xyz.shape[0])
    if n < 1:
        raise ValueError("N must be positive")
    if normals.shape != (n, 3):
        raise ValueError("normals must have shape [N, 3]")
    if parts.shape != (n,):
        raise ValueError("parts must have shape [N]")
    if camera_centers.ndim != 2 or camera_centers.shape[1] != 3:
        raise ValueError("camera_centers must have shape [V, 3]")
    v = int(camera_centers.shape[0])
    if v < 1:
        raise ValueError("V must be positive")
    if observed_rgb.shape != (v, n, 3):
        raise ValueError("observed_rgb must have shape [V, N, 3]")
    if visible.shape != (v, n):
        raise ValueError("visible must have shape [V, N]")

    device = xyz.device
    for name, tensor in tensors.items():
        if tensor.device != device:
            raise ValueError("%s must be on the same device as xyz" % name)

    if parts.is_floating_point() or parts.is_complex() or parts.dtype == torch.bool:
        raise TypeError("parts must be an integer tensor in 0..7")
    part_min = int(parts.min().item())
    part_max = int(parts.max().item())
    if part_min < 0 or part_max > 7:
        raise ValueError("parts must contain only integer part ids in 0..7")

    for name, tensor in (
        ("xyz", xyz),
        ("normals", normals),
        ("camera_centers", camera_centers),
    ):
        if not bool(torch.isfinite(tensor).all().item()):
            raise ValueError("%s must contain only finite values" % name)

    return n, v, device


@torch.no_grad()
def _prepare_baseline(
    observed_rgb: torch.Tensor,
    visible_bool: torch.Tensor,
    device: torch.device,
    chunk_size: int,
    luma: torch.Tensor,
) -> Tuple[torch.Tensor, torch.Tensor, int, int]:
    """Build a robust representative colour for each visible point.

    For every point, the representative is the real observed colour whose
    luminance is closest to the lower per-point median luminance.  Taking a
    real pixel preserves hue instead of averaging across channels/views, and
    the lower median avoids letting a bright specular outlier become the
    anchor.  Invisible observations never participate.
    """

    v_count, n_count = visible_bool.shape
    valid_mask = torch.empty((v_count, n_count), dtype=torch.bool, device=device)
    baseline = torch.zeros((n_count, 3), dtype=torch.float32, device=device)

    for start in range(0, n_count, chunk_size):
        stop = min(n_count, start + chunk_size)
        obs = observed_rgb[:, start:stop]
        if obs.dtype != torch.float32:
            obs = obs.to(dtype=torch.float32)

        mask = visible_bool[:, start:stop]
        mask = mask & torch.isfinite(obs).all(dim=-1)
        mask = mask & (obs >= 0.0).all(dim=-1) & (obs <= 1.0).all(dim=-1)
        valid_mask[:, start:stop] = mask

        zero = torch.zeros((), dtype=torch.float32, device=device)
        safe_obs = torch.where(mask.unsqueeze(-1), obs, zero)
        count = mask.sum(dim=0)
        lum = (safe_obs * luma).sum(dim=-1)
        big = torch.finfo(torch.float32).max
        masked_lum = lum.masked_fill(~mask, big)
        sorted_lum, _ = torch.sort(masked_lum, dim=0, stable=True)

        local_n = stop - start
        ar = torch.arange(local_n, device=device)
        median_index = ((count - 1) // 2).clamp_min(0)
        median_lum = sorted_lum[median_index, ar]
        difference = (lum - median_lum.unsqueeze(0)).abs()
        difference = difference.masked_fill(~mask, big)
        best_view = difference.argmin(dim=0)
        representative = safe_obs[best_view, ar]
        baseline[start:stop] = representative

    return baseline, valid_mask, int(visible_bool.sum().item()), int(valid_mask.sum().item())


@torch.no_grad()
def _fill_zero_view_prior(
    baseline: torch.Tensor,
    counts: torch.Tensor,
    parts: torch.Tensor,
) -> Tuple[torch.Tensor, list, list]:
    """Use a robust per-part photo prior only when a point has no visible views."""

    has_any = counts > 0
    if bool(has_any.any().item()):
        global_prior = torch.median(baseline[has_any], dim=0).values
    else:
        global_prior = torch.full((3,), 0.5, dtype=torch.float32, device=baseline.device)

    part_priors = []
    for part_id in range(8):
        in_part = (parts == part_id) & has_any
        if bool(in_part.any().item()):
            prior = torch.median(baseline[in_part], dim=0).values
        else:
            prior = global_prior
        part_priors.append(prior)
        zero_views = (counts == 0) & (parts == part_id)
        if bool(zero_views.any().item()):
            baseline[zero_views] = prior

    global_list = [float(x) for x in global_prior.detach().cpu().tolist()]
    prior_lists = [
        [float(x) for x in prior.detach().cpu().tolist()] for prior in part_priors
    ]
    return baseline, global_list, prior_lists


@torch.no_grad()
def _prepare_geometry(
    xyz: torch.Tensor,
    normals: torch.Tensor,
    camera_centers: torch.Tensor,
) -> Tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
    device = xyz.device
    xyz_f = xyz.to(dtype=torch.float32)
    normals_f = normals.to(dtype=torch.float32)
    cameras_f = camera_centers.to(dtype=torch.float32)

    center = xyz_f.mean(dim=0)
    centered = xyz_f - center.unsqueeze(0)
    scale = centered.square().mean().sqrt().clamp_min(1.0e-6)
    xyz_norm = centered / scale
    cameras_norm = (cameras_f - center.unsqueeze(0)) / scale

    lengths = normals_f.norm(dim=-1, keepdim=True)
    fallback = torch.zeros_like(normals_f)
    fallback[:, 2] = 1.0
    normals_unit = torch.where(
        lengths > 1.0e-8,
        normals_f / lengths.clamp_min(1.0e-8),
        fallback,
    )
    return xyz_norm, normals_unit, cameras_f, center, scale, cameras_norm


def _encode(x: torch.Tensor, freqs: torch.Tensor) -> torch.Tensor:
    """Concatenate raw x with sin/cos Fourier features of x."""

    if freqs.numel() == 0:
        return x
    angles = x.unsqueeze(-1) * freqs
    return torch.cat(
        [x, torch.sin(angles).flatten(-2), torch.cos(angles).flatten(-2)],
        dim=-1,
    )


class _ResidualColorField(nn.Module):
    """Small residual MLP: geometry + pose -> bounded sRGB residual."""

    def __init__(
        self,
        geometry_dim: int,
        part_dim: int,
        hidden_dim: int,
        hidden_layers: int,
    ) -> None:
        super().__init__()
        self.part_embedding = nn.Embedding(8, part_dim)
        in_dim = geometry_dim + part_dim
        blocks = []
        for _ in range(hidden_layers):
            blocks.extend(
                [
                    nn.Linear(in_dim, hidden_dim),
                    nn.LayerNorm(hidden_dim),
                    nn.SiLU(),
                ]
            )
            in_dim = hidden_dim
        self.backbone = nn.Sequential(*blocks)
        self.head = nn.Linear(in_dim, 3)

        # Start exactly at the robust photo baseline.  Adam can then learn a
        # sparse, bounded residual instead of immediately chasing highlights.
        nn.init.zeros_(self.head.weight)
        nn.init.zeros_(self.head.bias)

    def forward(self, geometry: torch.Tensor, part_ids: torch.Tensor) -> torch.Tensor:
        hidden = torch.cat(
            [geometry, self.part_embedding(part_ids.long())],
            dim=-1,
        )
        return self.head(self.backbone(hidden))


def fit_view(
    xyz: torch.Tensor,
    normals: torch.Tensor,
    parts: torch.Tensor,
    observed_rgb: torch.Tensor,
    camera_centers: torch.Tensor,
    visible: torch.Tensor,
    options: Optional[Mapping[str, Any]] = None,
):
    """Fit the residual colour field and return ``(predict, stats)``.

    All fit inputs must share one device.  On CUDA this is a normal GPU fit;
    the same code also runs on CPU for the small self-test and debugging.
    ``stats`` is made only of JSON-native Python objects.
    """

    cfg, ignored_options = _normalise_options(options)
    n, v_count, device = _validate_tensors(
        xyz, normals, parts, observed_rgb, camera_centers, visible
    )
    parts_long = parts.to(dtype=torch.long)
    visible_bool = visible.to(dtype=torch.bool)

    xyz_norm, normals_unit, _cameras_f, coord_center, coord_scale, cameras_norm = (
        _prepare_geometry(xyz, normals, camera_centers)
    )

    luma = torch.tensor(
        [0.2126, 0.7152, 0.0722],
        dtype=torch.float32,
        device=device,
    )
    baseline, valid_mask, raw_visible_count, valid_pair_count = _prepare_baseline(
        observed_rgb,
        visible_bool,
        device,
        cfg["chunk_size"],
        luma,
    )
    counts = valid_mask.sum(dim=0)
    baseline, global_prior, part_priors = _fill_zero_view_prior(
        baseline, counts, parts_long
    )

    # Geometry feature layout:
    #   Fourier(xyz_norm) + normal + Fourier(view) + Fourier(reflection)
    #   + camera_norm + baseline_rgb + cos(view, normal) + log1p(distance).
    geometry_dim = (
        (3 + 6 * cfg["pos_freqs"])
        + 3
        + (3 + 6 * cfg["view_freqs"])
        + (3 + 6 * cfg["reflection_freqs"])
        + 3
        + 3
        + 2
    )
    in_dim = geometry_dim + cfg["part_dim"]

    xyz_freqs = torch.exp2(
        torch.arange(cfg["pos_freqs"], dtype=torch.float32, device=device)
    )
    view_freqs = torch.exp2(
        torch.arange(cfg["view_freqs"], dtype=torch.float32, device=device)
    )
    reflection_freqs = torch.exp2(
        torch.arange(cfg["reflection_freqs"], dtype=torch.float32, device=device)
    )

    # Fit seeding is local and explicit.  A separate generator drives every
    # minibatch so the sequence does not depend on unrelated RNG consumers.
    torch.manual_seed(cfg["seed"])
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(cfg["seed"])

    model = _ResidualColorField(
        geometry_dim=geometry_dim,
        part_dim=cfg["part_dim"],
        hidden_dim=cfg["hidden_dim"],
        hidden_layers=cfg["hidden_layers"],
    ).to(device)

    def make_geometry(
        idx: torch.Tensor,
        camera: torch.Tensor,
        point_baseline: torch.Tensor,
    ) -> torch.Tensor:
        x = xyz_norm[idx]
        normal = normals_unit[idx]
        cam = camera
        offset = cam - x
        distance = offset.norm(dim=-1, keepdim=True)
        view_dir = offset / distance.clamp_min(1.0e-8)
        cos_view = (view_dir * normal).sum(dim=-1, keepdim=True)
        reflection = 2.0 * cos_view * normal - view_dir
        reflection = F.normalize(reflection, dim=-1, eps=1.0e-8)
        return torch.cat(
            [
                _encode(x, xyz_freqs),
                normal,
                _encode(view_dir, view_freqs),
                _encode(reflection, reflection_freqs),
                cam,
                point_baseline,
                cos_view,
                torch.log1p(distance),
            ],
            dim=-1,
        )

    def predict_pairs(
        idx: torch.Tensor,
        view_idx: torch.Tensor,
        point_baseline: torch.Tensor,
    ) -> torch.Tensor:
        geometry = make_geometry(idx, cameras_norm[view_idx], point_baseline)
        raw_delta = model(geometry, parts_long[idx])
        delta = cfg["max_residual"] * torch.tanh(raw_delta)
        return torch.clamp(point_baseline + delta, 0.0, 1.0)

    def huber_loss(
        prediction: torch.Tensor,
        target: torch.Tensor,
        point_baseline: torch.Tensor,
    ) -> torch.Tensor:
        elementwise = F.huber_loss(
            prediction,
            target,
            delta=cfg["huber_delta"],
            reduction="none",
        ).mean(dim=-1)
        target_lum = (target * luma).sum(dim=-1)
        baseline_lum = (point_baseline * luma).sum(dim=-1)
        excess = (target_lum - baseline_lum).clamp_min(0.0)
        weight = 1.0 / (
            1.0
            + cfg["highlight_strength"]
            * (excess / cfg["highlight_margin"]).square()
        )
        return (elementwise * weight).sum() / weight.sum().clamp_min(1.0e-8)

    # Training only uses points with at least two valid views.  Single-view
    # and zero-view points keep a cautious fallback baseline (see predict).
    sample_weights = torch.where(
        counts >= 2,
        counts.to(dtype=torch.float32),
        torch.zeros_like(counts, dtype=torch.float32),
    )
    eligible_pair_count = int(sample_weights.sum().item())
    training_eligible_points = int((counts >= 2).sum().item())
    actual_batch = min(cfg["batch"], eligible_pair_count) if eligible_pair_count else 0
    eval_size = min(cfg["eval_batch"], eligible_pair_count) if eligible_pair_count else 0

    train_generator = torch.Generator(device=device)
    train_generator.manual_seed(int(cfg["seed"]) + 1009)
    eval_generator = torch.Generator(device=device)
    eval_generator.manual_seed(int(cfg["seed"]) + 9173)

    def sample_pairs(
        sample_count: int,
        generator: torch.Generator,
    ) -> Tuple[torch.Tensor, torch.Tensor]:
        idx = torch.multinomial(
            sample_weights,
            num_samples=sample_count,
            replacement=True,
            generator=generator,
        )
        selected_count = counts[idx].to(dtype=torch.float32)
        draw = torch.rand(
            sample_count,
            dtype=torch.float32,
            device=device,
            generator=generator,
        ) * selected_count
        # Guard against a float32 rounding landing exactly on selected_count.
        draw = torch.minimum(draw, selected_count - 1.0e-4)
        point_visible = valid_mask[:, idx].transpose(0, 1)
        cumulative = point_visible.to(dtype=torch.int32).cumsum(dim=1)
        view_idx = (cumulative <= draw.unsqueeze(1)).sum(dim=1)
        view_idx = view_idx.clamp(max=v_count - 1).long()
        return idx, view_idx

    def evaluate_loss(
        eval_idx: torch.Tensor,
        eval_view_idx: torch.Tensor,
        eval_target: torch.Tensor,
        eval_baseline: torch.Tensor,
    ) -> float:
        was_training = model.training
        model.eval()
        with torch.no_grad():
            prediction = predict_pairs(eval_idx, eval_view_idx, eval_baseline)
            value = huber_loss(prediction, eval_target, eval_baseline)
        model.train(was_training)
        return float(value.detach().cpu().item())

    loss_start: Optional[float] = None
    loss_end: Optional[float] = None
    eval_idx = None
    eval_view_idx = None
    eval_target = None
    eval_baseline = None
    if eval_size > 0:
        eval_idx, eval_view_idx = sample_pairs(eval_size, eval_generator)
        eval_baseline = baseline[eval_idx]
        eval_target = observed_rgb[eval_view_idx, eval_idx].to(dtype=torch.float32)
        loss_start = evaluate_loss(
            eval_idx, eval_view_idx, eval_target, eval_baseline
        )

    steps_completed = 0
    last_train_loss: Optional[float] = None
    trained = False

    if cfg["steps"] > 0 and eligible_pair_count > 0:
        optimizer = torch.optim.AdamW(
            model.parameters(),
            lr=cfg["lr"],
            weight_decay=cfg["weight_decay"],
        )
        model.train()
        for step_index in range(cfg["steps"]):
            if cfg["steps"] > 1:
                fraction = float(step_index) / float(cfg["steps"] - 1)
                factor = 0.05 + 0.95 * 0.5 * (1.0 + math.cos(math.pi * fraction))
            else:
                factor = 1.0
            for group in optimizer.param_groups:
                group["lr"] = cfg["lr"] * factor

            idx, view_idx = sample_pairs(actual_batch, train_generator)
            point_baseline = baseline[idx]
            target = observed_rgb[view_idx, idx].to(dtype=torch.float32)
            prediction = predict_pairs(idx, view_idx, point_baseline)
            loss = huber_loss(prediction, target, point_baseline)
            if not bool(torch.isfinite(loss).item()):
                break

            optimizer.zero_grad(set_to_none=True)
            loss.backward()
            if cfg["grad_clip"] > 0.0:
                torch.nn.utils.clip_grad_norm_(model.parameters(), cfg["grad_clip"])
            optimizer.step()
            steps_completed += 1
            last_train_loss = float(loss.detach().cpu().item())
        trained = steps_completed > 0

    if eval_size > 0:
        loss_end = evaluate_loss(
            eval_idx, eval_view_idx, eval_target, eval_baseline
        )
    model.eval()

    # Per-point predictions always exist.  Only points with at least two
    # valid observations are allowed to move off their robust baseline.
    @torch.no_grad()
    def predict(camera_center: torch.Tensor) -> torch.Tensor:
        if not torch.is_tensor(camera_center):
            camera = torch.as_tensor(
                camera_center, dtype=torch.float32, device=device
            )
        else:
            camera = camera_center.to(device=device, dtype=torch.float32)
        if camera.ndim != 1 or camera.numel() != 3:
            raise ValueError("camera_center must have shape [3]")
        if not bool(torch.isfinite(camera).all().item()):
            raise ValueError("camera_center must contain only finite values")

        camera_norm = (camera - coord_center) / coord_scale
        output = baseline.clone()
        for start in range(0, n, cfg["chunk_size"]):
            stop = min(n, start + cfg["chunk_size"])
            active_local = torch.nonzero(
                counts[start:stop] >= 2, as_tuple=False
            ).flatten()
            if active_local.numel() == 0:
                continue
            idx = active_local + start
            point_baseline = baseline[idx]
            camera_batch = camera_norm.unsqueeze(0).expand(idx.numel(), -1)
            geometry = make_geometry(idx, camera_batch, point_baseline)
            raw_delta = model(geometry, parts_long[idx])
            delta = cfg["max_residual"] * torch.tanh(raw_delta)
            output[idx] = torch.clamp(point_baseline + delta, 0.0, 1.0)
        return torch.clamp(output, 0.0, 1.0)

    # These attributes make the fitted object convenient to inspect without
    # changing the required callable interface.
    predict.model = model  # type: ignore[attr-defined]
    predict.baseline = baseline  # type: ignore[attr-defined]
    predict.config = dict(cfg)  # type: ignore[attr-defined]

    parameter_count = int(sum(parameter.numel() for parameter in model.parameters()))
    loss_change = (
        float(loss_end - loss_start)
        if loss_start is not None and loss_end is not None
        else None
    )

    part_counts_list = (
        torch.bincount(parts_long, minlength=8).detach().cpu().tolist()
    )
    model_config = {
        "name": "ResidualPartViewColorField",
        "input_dim": int(in_dim),
        "geometry_feature_dim": int(geometry_dim),
        "geometry_feature_layout": [
            "fourier_xyz",
            "unit_normal",
            "fourier_view_direction",
            "fourier_reflection",
            "normalised_camera_center",
            "robust_point_baseline_rgb",
            "cos_view_normal",
            "log1p_scaled_camera_distance",
        ],
        "part_embedding_dim": int(cfg["part_dim"]),
        "part_embedding_count": 8,
        "hidden_dim": int(cfg["hidden_dim"]),
        "hidden_layers": int(cfg["hidden_layers"]),
        "activation": "silu",
        "normalisation": "layernorm",
        "output_dim": 3,
        "parameter_count": parameter_count,
        "positional_frequencies": {
            "xyz": int(cfg["pos_freqs"]),
            "view": int(cfg["view_freqs"]),
            "reflection": int(cfg["reflection_freqs"]),
            "basis": "2**k, k=0..F-1; sin/cos",
        },
        "residual_formula": "clamp(baseline + max_residual*tanh(mlp), 0, 1)",
        "residual_limit": float(cfg["max_residual"]),
        "part_counts": [int(x) for x in part_counts_list],
    }
    training_config = {
        "steps_requested": int(cfg["steps"]),
        "steps_completed": int(steps_completed),
        "seed": int(cfg["seed"]),
        "batch_requested": int(cfg["batch"]),
        "actual_batch": int(actual_batch),
        "eval_batch": int(eval_size),
        "optimizer": "AdamW",
        "lr": float(cfg["lr"]),
        "lr_schedule": "cosine to 5% of lr",
        "weight_decay": float(cfg["weight_decay"]),
        "grad_clip": float(cfg["grad_clip"]),
        "sampled_training_pairs": int(actual_batch * steps_completed),
        "trained": bool(trained),
        "last_train_loss": last_train_loss,
    }
    stats = {
        "api_version": "field27-v1",
        "status": "ok",
        "loss_start": loss_start,
        "loss_end": loss_end,
        "loss_change": loss_change,
        "valid_points": int((counts > 0).sum().item()),
        "training_eligible_points": int(training_eligible_points),
        "single_view_fallback_points": int((counts == 1).sum().item()),
        "zero_view_fallback_points": int((counts == 0).sum().item()),
        "total_points": int(n),
        "views": int(v_count),
        "raw_visible_pairs": int(raw_visible_count),
        "valid_visible_pairs": int(valid_pair_count),
        "invalid_visible_pairs": int(raw_visible_count - valid_pair_count),
        "post_sanitise_counts_by_part": [
            int(((parts_long == p) & (counts > 0)).sum().item()) for p in range(8)
        ],
        "model_config": model_config,
        "training_config": training_config,
        "loss_config": {
            "name": "highlight-weighted Huber RGB loss",
            "huber_delta": float(cfg["huber_delta"]),
            "highlight_margin": float(cfg["highlight_margin"]),
            "highlight_strength": float(cfg["highlight_strength"]),
            "weight": "1 / (1 + strength * (relu(target_lum - baseline_lum)/margin)^2)",
            "reduction": "mean over sampled visible pairs",
        },
        "baseline_config": {
            "method": "real-colour representative nearest lower median luminance",
            "per_point": "closest observed RGB to lower median visible-view luminance",
            "special_fallback": "visible <= 1 never receives learned residual",
            "zero_view_fallback": "per-part median of robust visible-point baselines",
            "estimate_global_prior_rgb": [float(x) for x in global_prior],
            "estimate_part_prior_rgb": part_priors,
            "samples_are_never_all_computed_each_step": True,
            "device_type": str(device.type),
        },
        "options_ignored": ignored_options,
    }

    return predict, stats


def _self_test() -> None:
    """Small CPU-only smoke test; importing the module does not run this."""

    generator = torch.Generator().manual_seed(17)
    n, v_count = 128, 5
    xyz = (
        torch.rand((n, 3), generator=generator)
        * torch.tensor([2.4, 1.2, 4.0])
        - torch.tensor([1.2, 0.6, 2.0])
    )
    normals = torch.randn((n, 3), generator=generator)
    normals = F.normalize(normals, dim=-1, eps=1.0e-8)
    parts = torch.arange(n, dtype=torch.long) % 8

    palette = torch.tensor(
        [
            [0.82, 0.20, 0.16],
            [0.15, 0.34, 0.78],
            [0.90, 0.86, 0.79],
            [0.16, 0.17, 0.18],
            [0.31, 0.63, 0.27],
            [0.78, 0.56, 0.14],
            [0.44, 0.28, 0.68],
            [0.56, 0.61, 0.66],
        ],
        dtype=torch.float32,
    )
    angles = (
        torch.arange(v_count, dtype=torch.float32) * (math.pi * 2.0 / v_count)
    )
    cameras = torch.stack(
        [
            torch.cos(angles) * 4.0,
            torch.sin(angles) * 4.0,
            torch.full((v_count,), 2.1, dtype=torch.float32),
        ],
        dim=-1,
    )
    visible = torch.rand((v_count, n), generator=generator) < 0.80
    visible[:, 0] = False
    visible[:, 1] = False
    visible[0, 1] = True
    visible[:3, 2:] = True

    view_delta = cameras[:, None, :] - xyz[None, :, :]
    view_dir = F.normalize(view_delta, dim=-1, eps=1.0e-8)
    ndotv = (view_dir * normals[None, :, :]).sum(dim=-1)
    base = palette[parts][None, :, :].expand(v_count, n, 3)
    observed = base.clone()
    observed = observed + 0.10 * ndotv.unsqueeze(-1) * torch.tensor(
        [0.7, 0.2, -0.1]
    ).reshape(1, 1, 3)
    observed = observed + 0.11 * torch.clamp(ndotv, min=0.0).pow(8).unsqueeze(-1)
    observed = observed.clamp(0.02, 0.98)
    # Use zero where not visible; fit_view must exclude these positions.
    observed = torch.where(visible.unsqueeze(-1), observed, torch.zeros_like(observed))

    predict, stats = fit_view(
        xyz,
        normals,
        parts,
        observed,
        cameras,
        visible.to(torch.uint8),
        options={
            "steps": 12,
            "seed": 277,
            "batch": 96,
            "eval_batch": 96,
            "hidden_dim": 24,
            "hidden_layers": 2,
            "part_dim": 4,
            "pos_freqs": 2,
            "view_freqs": 2,
            "reflection_freqs": 2,
        },
    )
    prediction = predict(cameras[0])
    assert prediction.shape == (n, 3), prediction.shape
    assert prediction.dtype == torch.float32, prediction.dtype
    assert bool(torch.isfinite(prediction).all().item())
    assert float(prediction.min().item()) >= 0.0
    assert float(prediction.max().item()) <= 1.0
    assert callable(predict)
    assert stats["valid_points"] == int((visible.any(dim=0)).sum().item())
    assert stats["zero_view_fallback_points"] >= 1
    assert stats["single_view_fallback_points"] >= 1
    assert stats["training_eligible_points"] >= 1
    assert isinstance(stats["loss_start"], float)
    assert isinstance(stats["loss_end"], float)
    assert math.isfinite(stats["loss_start"]) and math.isfinite(stats["loss_end"])
    json.dumps(stats, allow_nan=False)
    print(
        "field27 CPU self-test OK:",
        "valid_points=%d" % stats["valid_points"],
        "loss_start=%.6f" % stats["loss_start"],
        "loss_end=%.6f" % stats["loss_end"],
    )


if __name__ == "__main__":
    _self_test()
