"""Part-level neural appearance synthesis on one fixed vehicle geometry.

Public API::

    model, trace = fit(obs, xyz, normals, views, valid, part, albedo,
                       steps=850, seed=1259)

Inputs (all torch tensors on the same device; the intended path is CUDA):

    obs      float (N, K, 3)   observed sRGB colours in [0, 1]
    xyz      float (N, 3)      fixed car-coordinate positions in metres
    normals  float (N, 3)      fixed surface normals (need not be unit length)
    views    float (N, K, 3)   unit point-to-camera directions
    valid    bool  (N, K)      training-ray selector; invalid slots never read
    part     long  (N,)        part id in {0:other, 1:paint, 2:glass,
                               3:tire/wheel, 4:light, 5:plate/grille}
    albedo   float (N, 3)      coarse per-point sRGB prior

The returned ``model(points, view)`` takes a 1-D long point index tensor and
the matching (M, 3) view directions, and returns (M, 3) sRGB colours.  It is
an ``nn.Module`` and supports ordinary chunked / no-grad inference; the
forward pass itself chunks long queries to bound peak memory.

Appearance model
----------------
* ``point base``: one free sRGB logit colour per point.  It starts from the
  per-point mean of the valid observations (falling back to the supplied
  albedo where no ray is valid) and keeps being optimised.  It absorbs
  per-point colour differences that geometry and view alone cannot explain.
* A shared small MLP consumes geometry (normalised xyz and normals with
  Fourier terms), viewing direction, the reflected view direction and the
  normal-view cosine.  A part embedding conditions the shared trunk through
  FiLM layers, and six separate output heads emit the part-specific residual
  and a view-dependent (parallax) specular branch.
* The specular branch gets a learned non-negative gain per point and enters
  additively, so highlights slide across views instead of being baked into
  the base colour.  Because the conditioning and output head both depend on
  ``part``, two points with the same xyz/normal but different part ids (for
  example a rim and the adjacent paint) cannot share a residual head.

Only valid rays are ever indexed during training.  N can be 300,000 with
K = 14: no (N, K, hidden) tensor is materialised; we keep one flat index list
of valid rays and draw fixed-size mini-batches from it.  Invalid obs/view
slots may safely contain NaN or arbitrary values.

The module depends only on torch (plus the standard library) and includes a
small runnable self-test at the bottom.
"""

from __future__ import annotations

import json
import math

import torch
from torch import nn
from torch.nn import functional as F

__all__ = ["fit"]


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------
_PART_COUNT = 6
_EMB_DIM = 16
_HIDDEN = 64
_XYZ_FREQS = (1.0, 2.0)
_DIR_FREQS = (1.0, 2.0, 4.0)
# 13 raw geometry/direction features plus Fourier features for xyz, normal,
# view and reflection direction.
_FEATURE_DIM = 13 + 3 * 2 * len(_XYZ_FREQS) + 3 * 3 * 2 * len(_DIR_FREQS)

_RESID_SCALE = 0.5          # bounded sRGB residual amplitude
_SPEC_SCALE = 0.6           # bounded sRGB specular amplitude
_SPEC_GAIN_INIT = -2.0      # softplus(-2) ~= 0.127 initial specular gain
_BASE_EPS = 1e-3

_BATCH_OBS = 8192           # valid training rays per optimisation step
_QUERY_CHUNK = 32768        # max point queries per inference chunk
_PROBE_MAX = 16384          # fixed valid-ray probe used for the trace
_LOG_EVERY = 10

_LR_BASE = 4.0e-2
_LR_GAIN = 2.0e-2
_LR_NEURAL = 3.0e-3
_LR_FLOOR = 0.1             # cosine decay ends at 10% of the initial lr
_WEIGHT_DECAY = 1.0e-5
_GRAD_CLIP = 5.0
_SEED_MOD = 2**31 - 1


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------
def _unit(x: torch.Tensor) -> torch.Tensor:
    """Return unit vectors with a finite fallback for zero-length input."""
    return x / x.norm(dim=-1, keepdim=True).clamp_min(1e-8)


def _fourier(x: torch.Tensor, freqs: torch.Tensor) -> torch.Tensor:
    """Return sin/cos Fourier features for the last dimension of x."""
    waves = x.unsqueeze(-1) * freqs
    return torch.cat((torch.sin(waves).flatten(-2), torch.cos(waves).flatten(-2)), dim=-1)


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------
class PartAppearanceModel(nn.Module):
    """Point base plus a part-conditioned shared residual/specular MLP."""

    def __init__(
        self,
        xyz: torch.Tensor,
        normals: torch.Tensor,
        albedo: torch.Tensor,
        part: torch.Tensor,
    ) -> None:
        super().__init__()
        if xyz.ndim != 2 or xyz.shape[-1] != 3:
            raise ValueError("xyz must have shape (N, 3)")
        if normals.shape != xyz.shape or albedo.shape != xyz.shape:
            raise ValueError("normals and albedo must match the xyz shape")
        if part.shape != (xyz.shape[0],):
            raise ValueError("part must have shape (N,)")
        if xyz.shape[0] == 0:
            raise ValueError("at least one point is required")

        device = xyz.device
        xyz_f = xyz.detach().to(dtype=torch.float32)
        # Geometry normalisation is data driven, so the model does not depend
        # on where the car origin happens to be placed.
        center = xyz_f.mean(dim=0)
        scale = (xyz_f - center).norm(dim=-1).mean().clamp_min(1e-3)
        self.register_buffer("xyz_norm", ((xyz_f - center) / scale).contiguous())
        self.register_buffer("normals", normals.detach().to(dtype=torch.float32).contiguous())
        self.register_buffer("part_ids", part.detach().to(dtype=torch.long).contiguous())
        self.register_buffer(
            "_xyz_freqs", torch.tensor(_XYZ_FREQS, dtype=torch.float32, device=device)
        )
        self.register_buffer(
            "_dir_freqs", torch.tensor(_DIR_FREQS, dtype=torch.float32, device=device)
        )

        # Per-point base colour in sRGB logit space.  The caller passes the
        # valid-observation mean (or the albedo fallback) as initialisation.
        albedo_safe = albedo.detach().to(dtype=torch.float32).clamp(_BASE_EPS, 1.0 - _BASE_EPS)
        base_logits = torch.log(albedo_safe) - torch.log1p(-albedo_safe)
        self.base_logits = nn.Parameter(base_logits.contiguous())
        # Per-point scalar gain for the shared view-dependent specular branch.
        self.spec_gain = nn.Parameter(
            torch.full(
                (xyz.shape[0], 1),
                _SPEC_GAIN_INIT,
                dtype=torch.float32,
                device=device,
            )
        )

        self.part_emb = nn.Embedding(_PART_COUNT, _EMB_DIM)
        nn.init.normal_(self.part_emb.weight, mean=0.0, std=0.05)

        self.fc1 = nn.Linear(_FEATURE_DIM + _EMB_DIM, _HIDDEN)
        self.fc2 = nn.Linear(_HIDDEN, _HIDDEN)
        self.fc3 = nn.Linear(_HIDDEN, _HIDDEN)
        # Part-conditioned FiLM blocks; zero initialisation keeps the shared
        # trunk well behaved at the start of fitting.
        self.film1 = nn.Linear(_EMB_DIM, 2 * _HIDDEN)
        self.film2 = nn.Linear(_EMB_DIM, 2 * _HIDDEN)
        for layer in (self.film1, self.film2):
            nn.init.zeros_(layer.weight)
            nn.init.zeros_(layer.bias)

        # One residual/specular head per part: (part, hidden, 6), where the
        # 6 output channels are 3 residual RGB + 3 specular RGB.
        self.head_weight = nn.Parameter(torch.zeros(_PART_COUNT, _HIDDEN, 6, device=device))
        self.head_bias = nn.Parameter(torch.zeros(_PART_COUNT, 6, device=device))
        # Start exactly at the albedo prior (zero residual); gradients reach
        # the shared trunk from the second optimisation step onward.

    # -- feature construction ------------------------------------------------
    def _features(self, points: torch.Tensor, view: torch.Tensor, emb: torch.Tensor) -> torch.Tensor:
        x = self.xyz_norm[points]
        n = _unit(self.normals[points])
        v = _unit(view)
        n_dot_v = (n * v).sum(dim=-1, keepdim=True).clamp(-1.0, 1.0)
        # Mirror direction of the view about the normal: the environment
        # direction sampled by a glossy coat at this point.
        reflection = 2.0 * n_dot_v * n - v
        return torch.cat(
            (
                x,
                n,
                v,
                reflection,
                n_dot_v,
                _fourier(x, self._xyz_freqs),
                _fourier(n, self._dir_freqs),
                _fourier(v, self._dir_freqs),
                _fourier(reflection, self._dir_freqs),
                emb,
            ),
            dim=-1,
        )

    # -- core forward for one bounded chunk ---------------------------------
    def _forward_chunk(self, points: torch.Tensor, view: torch.Tensor) -> torch.Tensor:
        part = self.part_ids[points]
        emb = self.part_emb(part)
        h = F.silu(self.fc1(self._features(points, view, emb)))

        scale, shift = self.film1(emb).chunk(2, dim=-1)
        h = h * (1.0 + 0.5 * torch.tanh(scale)) + shift
        h = F.silu(self.fc2(h))

        scale, shift = self.film2(emb).chunk(2, dim=-1)
        h = h * (1.0 + 0.5 * torch.tanh(scale)) + shift
        h = F.silu(self.fc3(h))

        # Gather each point's own part head (no shared output weights).
        weight = self.head_weight[part]
        out = torch.bmm(h.unsqueeze(1), weight).squeeze(1)
        out = out + self.head_bias[part]

        base = torch.sigmoid(self.base_logits[points])
        residual = _RESID_SCALE * torch.tanh(out[:, :3])
        specular = _SPEC_SCALE * torch.tanh(out[:, 3:])
        gain = F.softplus(self.spec_gain[points])
        rgb = base + residual + gain * specular
        return rgb.clamp(0.0, 1.0)

    # -- public forward ------------------------------------------------------
    def forward(self, points: torch.Tensor, view: torch.Tensor) -> torch.Tensor:
        """Predict sRGB for ``points`` observed along matching ``view`` rays."""
        if not torch.is_tensor(points) or not torch.is_tensor(view):
            raise TypeError("points and view must be torch tensors")
        points = points.long()
        if points.ndim != 1:
            raise ValueError("points must be a 1-D long index tensor")
        if view.ndim != 2 or view.shape[-1] != 3:
            raise ValueError("view must have shape (M, 3)")
        if view.shape[0] != points.numel():
            raise ValueError("points and view must describe the same M queries")
        if points.device != self.xyz_norm.device:
            raise ValueError("points must be on the same device as the model")
        view = view.to(device=self.xyz_norm.device, dtype=self.xyz_norm.dtype)
        if points.numel() == 0:
            return torch.zeros(
                (0, 3), dtype=self.base_logits.dtype, device=self.xyz_norm.device
            )

        chunks: list[torch.Tensor] = []
        total = points.numel()
        for start in range(0, total, _QUERY_CHUNK):
            stop = min(start + _QUERY_CHUNK, total)
            chunks.append(self._forward_chunk(points[start:stop], view[start:stop]))
        return chunks[0] if len(chunks) == 1 else torch.cat(chunks, dim=0)


# ---------------------------------------------------------------------------
# Input validation
# ---------------------------------------------------------------------------
def _prepare(
    obs: torch.Tensor,
    xyz: torch.Tensor,
    normals: torch.Tensor,
    views: torch.Tensor,
    valid: torch.Tensor,
    part: torch.Tensor,
    albedo: torch.Tensor,
):
    named = (
        ("obs", obs),
        ("xyz", xyz),
        ("normals", normals),
        ("views", views),
        ("valid", valid),
        ("part", part),
        ("albedo", albedo),
    )
    for name, value in named:
        if not torch.is_tensor(value):
            raise TypeError(f"{name} must be a torch tensor")
    device = obs.device
    for name, value in named:
        if value.device != device:
            raise ValueError(f"{name} is on {value.device}, expected {device}")

    if obs.ndim != 3 or obs.shape[-1] != 3:
        raise ValueError("obs must have shape (N, K, 3)")
    n_points, n_views, _ = obs.shape
    if n_points == 0 or n_views == 0:
        raise ValueError("obs must contain at least one point and one view")
    if xyz.shape != (n_points, 3):
        raise ValueError("xyz must have shape (N, 3)")
    if normals.shape != (n_points, 3):
        raise ValueError("normals must have shape (N, 3)")
    if views.shape != (n_points, n_views, 3):
        raise ValueError("views must have shape (N, K, 3)")
    if valid.shape != (n_points, n_views):
        raise ValueError("valid must have shape (N, K)")
    if part.shape != (n_points,):
        raise ValueError("part must have shape (N,)")
    if albedo.shape != (n_points, 3):
        raise ValueError("albedo must have shape (N, 3)")

    obs = obs.to(dtype=torch.float32)
    xyz = xyz.to(dtype=torch.float32)
    normals = normals.to(dtype=torch.float32)
    views = views.to(dtype=torch.float32)
    albedo = albedo.to(dtype=torch.float32)
    valid = valid.to(dtype=torch.bool)
    part = part.to(dtype=torch.long)

    if not bool(torch.isfinite(xyz).all()):
        raise ValueError("xyz contains non-finite values")
    if not bool(torch.isfinite(normals).all()):
        raise ValueError("normals contains non-finite values")
    if not bool(torch.isfinite(albedo).all()):
        raise ValueError("albedo contains non-finite values")
    if int(part.min().item()) < 0 or int(part.max().item()) >= _PART_COUNT:
        raise ValueError(f"part ids must lie in [0, {_PART_COUNT - 1}]")
    if not bool(valid.any()):
        raise ValueError("valid contains no usable observation")
    return obs, xyz, normals, views, valid, part, albedo


# ---------------------------------------------------------------------------
# Data-driven point-base initialisation (valid rays only)
# ---------------------------------------------------------------------------
def _mean_initial_colour(
    obs: torch.Tensor,
    valid: torch.Tensor,
    albedo: torch.Tensor,
    chunk: int = _QUERY_CHUNK,
) -> torch.Tensor:
    """Return the per-point valid-observation mean, with albedo as fallback."""
    n_points = obs.shape[0]
    count = valid.sum(dim=1)
    total = torch.zeros(
        (n_points, 3), dtype=torch.float32, device=obs.device
    )
    zero = torch.zeros((), dtype=obs.dtype, device=obs.device)
    with torch.no_grad():
        for start in range(0, n_points, chunk):
            stop = min(start + chunk, n_points)
            mask = valid[start:stop].unsqueeze(-1)
            # torch.where selects away NaN / arbitrary entries in invalid slots.
            observations = torch.where(mask, obs[start:stop], zero)
            total[start:stop] = observations.sum(dim=1)
        mean = total / count.clamp_min(1).unsqueeze(-1).to(torch.float32)
        initial = torch.where((count > 0).unsqueeze(-1), mean, albedo)
    return initial


# ---------------------------------------------------------------------------
# Evaluation helper for the deterministic trace probe
# ---------------------------------------------------------------------------
def _probe_metrics(
    model: PartAppearanceModel,
    probe: torch.Tensor,
    obs_flat: torch.Tensor,
    views_flat: torch.Tensor,
    n_views: int,
):
    with torch.no_grad():
        points = torch.div(probe, n_views, rounding_mode="floor")
        prediction = model(points, views_flat[probe])
        error = (prediction - obs_flat[probe]).abs()
        mae = error.mean()
        mse = error.square().mean()
        loss = 0.8 * mae + 0.2 * mse
        point_part = model.part_ids[points]
        by_part = []
        for part_id in range(_PART_COUNT):
            mask = point_part == part_id
            if bool(mask.any()):
                by_part.append(float(error[mask].mean().item()))
            else:
                by_part.append(None)
    return float(loss.item()), float(mae.item()), by_part


# ---------------------------------------------------------------------------
# Public fitting entry point
# ---------------------------------------------------------------------------
def fit(
    obs: torch.Tensor,
    xyz: torch.Tensor,
    normals: torch.Tensor,
    views: torch.Tensor,
    valid: torch.Tensor,
    part: torch.Tensor,
    albedo: torch.Tensor,
    steps: int = 850,
    seed: int = 1259,
):
    """Fit part-specific appearance residuals to valid multi-view rays.

    Returns ``(model, trace)`` where ``model(points, view) -> (M, 3)`` sRGB
    and ``trace`` is a JSON-serialisable list of probe-loss records.  All
    inputs are expected on the same torch device (CUDA for the intended run).
    """
    obs, xyz, normals, views, valid, part, albedo = _prepare(
        obs, xyz, normals, views, valid, part, albedo
    )
    steps = int(steps)
    if steps < 1:
        raise ValueError("steps must be at least 1")
    seed = int(seed) % _SEED_MOD

    torch.manual_seed(seed)
    device = obs.device
    n_points, n_views, _ = obs.shape
    base_init = _mean_initial_colour(obs, valid, albedo)
    model = PartAppearanceModel(xyz, normals, base_init, part).to(device)

    # Flattened arrays: only valid ray indices are ever used to index these.
    obs_flat = obs.reshape(-1, 3)
    views_flat = views.reshape(-1, 3)
    valid_idx = torch.nonzero(valid.reshape(-1), as_tuple=False).reshape(-1)
    n_valid = int(valid_idx.numel())
    if n_valid == 0:  # defensive; _prepare already checked
        raise ValueError("valid contains no usable observation")

    # Deterministic, evenly spaced subset of valid rays for the trace loss.
    probe_count = min(_PROBE_MAX, n_valid)
    if probe_count == n_valid:
        probe = valid_idx
    else:
        offsets = (
            torch.arange(probe_count, dtype=torch.long, device=device) * (n_valid - 1)
        ) // max(probe_count - 1, 1)
        probe = valid_idx[offsets]

    first_loss, first_mae, first_part_mae = _probe_metrics(
        model, probe, obs_flat, views_flat, n_views
    )
    trace: list[dict] = [
        {
            "step": 0,
            "loss": first_loss,
            "mae": first_mae,
            "valid_rays": n_valid,
            "n_points": n_points,
            "part_mae": first_part_mae,
        }
    ]

    neural_params = [
        parameter
        for name, parameter in model.named_parameters()
        if name not in ("base_logits", "spec_gain")
    ]
    optimizer = torch.optim.Adam(
        [
            {"params": [model.base_logits], "lr": _LR_BASE},
            {"params": [model.spec_gain], "lr": _LR_GAIN},
            {"params": neural_params, "lr": _LR_NEURAL, "weight_decay": _WEIGHT_DECAY},
        ],
        betas=(0.9, 0.99),
        eps=1e-8,
    )
    base_lrs = [group["lr"] for group in optimizer.param_groups]
    generator = torch.Generator(device=device)
    generator.manual_seed(seed + 1)

    for step in range(1, steps + 1):
        draws = torch.randint(
            0, n_valid, (_BATCH_OBS,), device=device, generator=generator
        )
        ray = valid_idx[draws]
        points = torch.div(ray, n_views, rounding_mode="floor")
        target = obs_flat[ray]
        prediction = model(points, views_flat[ray])
        diff = prediction - target
        # Robust L1-dominant objective on sRGB; invalid slots are never read.
        data_loss = 0.8 * diff.abs().mean() + 0.2 * diff.square().mean()
        if not bool(torch.isfinite(data_loss).detach()):
            raise FloatingPointError(f"non-finite loss at step {step}")

        optimizer.zero_grad(set_to_none=True)
        data_loss.backward()
        torch.nn.utils.clip_grad_norm_(
            model.parameters(), _GRAD_CLIP, error_if_nonfinite=True
        )
        optimizer.step()

        # Cosine decay (no warm-up needed: the residual starts at zero).
        progress = step / steps
        lr_scale = _LR_FLOOR + (1.0 - _LR_FLOOR) * 0.5 * (
            1.0 + math.cos(math.pi * progress)
        )
        for group, lr0 in zip(optimizer.param_groups, base_lrs):
            group["lr"] = lr0 * lr_scale

        if step == steps or step % _LOG_EVERY == 0:
            probe_loss, probe_mae, part_mae = _probe_metrics(
                model, probe, obs_flat, views_flat, n_views
            )
            record = {
                "step": step,
                "loss": probe_loss,
                "mae": probe_mae,
                "train_loss": float(data_loss.detach().item()),
                "valid_rays": n_valid,
            }
            if step == steps:
                record["part_mae"] = part_mae
            trace.append(record)

    optimizer.zero_grad(set_to_none=True)
    model.eval()
    return model, trace


# ---------------------------------------------------------------------------
# Self-test (CUDA when available, CPU otherwise; run: python transfer.py)
# ---------------------------------------------------------------------------
def _self_test() -> None:
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    torch.manual_seed(1259)

    n_points, n_views = 150, 6
    raw_normals = torch.randn(n_points, 3, device=device)
    normals = _unit(raw_normals)
    xyz = normals * torch.tensor([2.2, 0.85, 4.2], device=device)

    # Six points share xyz/normals/albedo/views and differ only in part id.
    xyz[1:6] = xyz[0]
    normals[1:6] = normals[0]

    part = torch.randint(0, _PART_COUNT, (n_points,), device=device)
    part[:6] = torch.arange(_PART_COUNT, device=device)
    part = part.long()

    views = _unit(
        normals[:, None, :] * 0.6 + torch.randn(n_points, n_views, 3, device=device)
    )
    views[1:6] = views[0]

    albedo = 0.15 + 0.55 * torch.rand(n_points, 3, device=device)
    albedo[1:6] = albedo[0]

    n = normals[:, None, :]
    n_dot_v = (n * views).sum(dim=-1, keepdim=True).clamp(-1.0, 1.0)
    reflection = 2.0 * n_dot_v * n - views
    light = _unit(torch.tensor([0.25, 0.8, 0.45], device=device))
    highlight = (reflection * light).sum(dim=-1, keepdim=True).clamp_min(0.0).pow(4.0)
    part_tint = torch.tensor(
        [
            [0.02, 0.02, 0.02],
            [0.30, 0.05, 0.02],
            [0.02, 0.18, 0.30],
            [0.16, 0.14, 0.12],
            [0.30, 0.26, 0.05],
            [0.06, 0.14, 0.24],
        ],
        device=device,
    )
    part_spec = torch.tensor([0.05, 0.22, 0.16, 0.05, 0.30, 0.07], device=device)
    target = (
        albedo[:, None, :]
        + 0.18 * part_tint[part][:, None, :]
        + part_spec[part][:, None, None] * highlight
        * torch.tensor([1.0, 0.9, 0.75], device=device)
    ).clamp(0.02, 0.98)

    valid = torch.rand(n_points, n_views, device=device) > 0.2
    valid[:, 0] = True  # every point contributes at least one valid ray

    # Poison invalid slots: a correct fit must never read them.
    obs = target.clone()
    obs[~valid] = float("nan")
    masked_views = views.clone()
    masked_views[~valid] = float("nan")

    with torch.no_grad():
        point_index = (
            torch.arange(n_points, device=device).unsqueeze(1).expand(n_points, n_views)
        )[valid]
        targets = obs[valid]
        valid_views = masked_views[valid]
        baseline_mae = float((albedo[point_index] - targets).abs().mean().item())

    model, trace = fit(
        obs, xyz, normals, masked_views, valid, part, albedo, steps=80, seed=1259
    )

    json.dumps(trace, allow_nan=False)
    assert trace and all(math.isfinite(entry["loss"]) for entry in trace)
    assert trace[-1]["loss"] < trace[0]["loss"], (trace[0]["loss"], trace[-1]["loss"])
    assert set(trace[-1]["part_mae"]) == {None} or all(
        value is None or math.isfinite(value) for value in trace[-1]["part_mae"]
    )

    with torch.no_grad():
        predicted = model(point_index, valid_views)
        learned_mae = float((predicted - targets).abs().mean().item())
        assert predicted.shape == targets.shape
        assert bool(torch.isfinite(predicted).all())
        assert bool((predicted >= 0.0).all()) and bool((predicted <= 1.0).all())
        assert learned_mae < baseline_mae, (learned_mae, baseline_mae)

        # Same xyz / normals / albedo / view, different part: outputs differ.
        shared_view = masked_views[0, 0].reshape(1, 3).expand(6, 3).contiguous()
        part_probe = model(torch.arange(6, device=device), shared_view)
        separation = float((part_probe[1] - part_probe[3]).abs().max().item())
        assert separation > 1e-4, separation

        empty = model(
            torch.empty(0, dtype=torch.long, device=device),
            torch.empty(0, 3, device=device),
        )
        assert empty.shape == (0, 3)

    # Differentiability with respect to the observation direction.
    probe_ids = torch.arange(8, device=device)
    probe_view = shared_view[0].reshape(1, 3).expand(8, 3).clone().requires_grad_(True)
    probe_out = model(probe_ids, probe_view)
    view_grad = torch.autograd.grad(probe_out.square().mean(), probe_view)[0]
    assert view_grad is not None and bool(torch.isfinite(view_grad).all())
    assert float(view_grad.abs().sum().item()) > 0.0

    print(
        "transfer.py self-test passed on %s: "
        "probe loss %.6f -> %.6f, albedo MAE %.6f -> %.6f, part separation %.4f"
        % (
            device,
            trace[0]["loss"],
            trace[-1]["loss"],
            baseline_mae,
            learned_mae,
            separation,
        )
    )


if __name__ == "__main__":
    _self_test()
