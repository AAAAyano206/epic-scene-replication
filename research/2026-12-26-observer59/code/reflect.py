"""Differentiable neural inverse rendering for multi-view car paint observations.

Public API::

    model, trace = fit(obs, base, normals, views, valid, steps=520, seed=59)

``obs`` is linear RGB with shape (N, K, 3), ``views`` holds unit point-to-camera
directions, and ``valid`` selects the training observations.  The returned
model has the required ``model(points, view)``, ``model.diffuse()`` and
``model.environment(view)`` entry points.  Only training observations selected
by ``valid`` are ever read; invalid slots may contain arbitrary values.

The forward model is intentionally compact for large point clouds:

    diffuse = albedo * (1 - F) * E(n)
    specular = F * lobe(roughness, n, h) * E(glossy reflection direction)

``E`` is one shared softplus MLP over a fixed Fourier direction encoding, ``F``
is the Schlick Fresnel term for a dielectric clearcoat (F0 = 0.04), and the
bounded specular lobe gives each point an independently learned roughness.
Each point also has a learned normal residual and an albedo offset from its
supplied prior.  All parameters live in the returned ``nn.Module``.
"""

from __future__ import annotations

import json
import math

import torch
from torch import nn
from torch.nn import functional as F


_ROUGH_MIN = 0.06
_ROUGH_MAX = 0.90
_ROUGH_INIT = 0.32
_NORMAL_RESIDUAL = 0.35
_F0 = 0.04
_ENCODING_FREQS = 5
_ENV_HIDDEN = 64
_QUERY_CHUNK = 32768
_BATCH_OBS = 12288
_ROBUST_EPS = 0.01
_BASE_PRIOR_W = 0.01
_ROUGH_PRIOR_W = 0.004
_NORMAL_PRIOR_W = 0.005
_LOG_EVERY = 10


def _unit(x: torch.Tensor) -> torch.Tensor:
    """Return unit vectors, with a finite zero fallback."""
    return x / x.norm(dim=-1, keepdim=True).clamp_min(1e-8)


class _EnvironmentMLP(nn.Module):
    """Shared positive environment light as a function of direction."""

    def __init__(self, ambient_rgb: torch.Tensor) -> None:
        super().__init__()
        ambient = ambient_rgb.detach().to(dtype=torch.float32, device="cpu").reshape(-1)
        if ambient.numel() == 1:
            ambient = ambient.expand(3).clone()
        if ambient.numel() != 3:
            raise ValueError("ambient_rgb must contain one or three values")
        ambient = ambient.clamp_min(1e-4)

        self.register_buffer(
            "freqs",
            torch.arange(1, _ENCODING_FREQS + 1, dtype=torch.float32),
        )
        in_features = 3 + 2 * 3 * _ENCODING_FREQS
        self.net = nn.Sequential(
            nn.Linear(in_features, _ENV_HIDDEN),
            nn.SiLU(),
            nn.Linear(_ENV_HIDDEN, _ENV_HIDDEN),
            nn.SiLU(),
            nn.Linear(_ENV_HIDDEN, 3),
        )
        last = self.net[-1]
        nn.init.normal_(last.weight, mean=0.0, std=0.01)
        with torch.no_grad():
            # softplus(bias) starts at the robust median observed light gain.
            last.bias.copy_(torch.log(torch.expm1(ambient)))

    def _encode(self, direction: torch.Tensor) -> torch.Tensor:
        d = _unit(direction)
        waves = d.unsqueeze(-1) * self.freqs
        return torch.cat(
            (
                d,
                torch.sin(waves).flatten(-2),
                torch.cos(waves).flatten(-2),
            ),
            dim=-1,
        )

    def forward(self, direction: torch.Tensor) -> torch.Tensor:
        # Softplus guarantees non-negative linear RGB radiance/irradiance.
        return F.softplus(self.net(self._encode(direction))) + 1e-4


class PaintReflectanceModel(nn.Module):
    """Per-point paint reflectance plus a shared neural environment."""

    def __init__(
        self,
        base: torch.Tensor,
        normals: torch.Tensor,
        ambient_rgb: torch.Tensor | None = None,
    ) -> None:
        super().__init__()
        if base.ndim != 2 or base.shape[-1] != 3:
            raise ValueError("base must have shape (N, 3)")
        if normals.shape != base.shape:
            raise ValueError("normals must have the same shape as base")

        device = base.device
        base_f = base.detach().to(dtype=torch.float32)
        normals_f = normals.detach().to(dtype=torch.float32)
        if not bool(torch.isfinite(base_f).all()):
            raise ValueError("base contains non-finite values")
        if not bool(torch.isfinite(normals_f).all()):
            raise ValueError("normals contain non-finite values")
        normals_f = _unit(normals_f)
        if bool((normals_f.square().sum(dim=-1) <= 1e-12).any()):
            raise ValueError("normals must be non-zero")

        # Keep sigmoid parameterization away from exact numerical saturation.
        base_f = base_f.clamp(1e-3, 1.0 - 1e-3)
        self.num_points = int(base_f.shape[0])
        self.register_buffer("base_prior", base_f.clone())
        self.register_buffer("color_logit", torch.logit(base_f))
        self.register_buffer("normal_prior", normals_f.clone())
        self.color_delta = nn.Parameter(torch.zeros_like(base_f))
        raw_rough = math.log(
            (_ROUGH_INIT - _ROUGH_MIN) / (_ROUGH_MAX - _ROUGH_INIT)
        )
        self.roughness_raw = nn.Parameter(
            torch.full((self.num_points,), raw_rough, dtype=torch.float32, device=device)
        )
        self.normal_raw = nn.Parameter(
            torch.zeros((self.num_points, 3), dtype=torch.float32, device=device)
        )

        if ambient_rgb is None:
            ambient_rgb = torch.full((3,), 0.7, dtype=torch.float32)
        ambient = torch.as_tensor(
            ambient_rgb, dtype=torch.float32, device=device
        ).detach().reshape(-1)
        if ambient.numel() == 1:
            ambient = ambient.expand(3).clone()
        if ambient.numel() != 3:
            raise ValueError("ambient_rgb must contain one or three values")
        self.environment_net = _EnvironmentMLP(ambient).to(device)
        self.register_buffer(
            "fresnel_f0",
            torch.full((3,), _F0, dtype=torch.float32, device=device),
        )

    def diffuse(self) -> torch.Tensor:
        """Return the learned linear RGB albedo for all N points."""
        return torch.sigmoid(self.color_logit + self.color_delta)

    def roughness(self) -> torch.Tensor:
        """Return the bounded per-point scalar roughness."""
        return _ROUGH_MIN + (_ROUGH_MAX - _ROUGH_MIN) * torch.sigmoid(
            self.roughness_raw
        )

    def normal_residual(self) -> torch.Tensor:
        """Return the bounded additive residual in normal space."""
        return _NORMAL_RESIDUAL * torch.tanh(self.normal_raw)

    def normals(self) -> torch.Tensor:
        """Return the learned unit normals for all N points."""
        return _unit(self.normal_prior + self.normal_residual())

    def environment(self, view: torch.Tensor) -> torch.Tensor:
        """Evaluate linear RGB environment light along direction(s) ``view``."""
        if not isinstance(view, torch.Tensor):
            raise TypeError("view must be a torch.Tensor")
        if view.ndim < 1 or view.shape[-1] != 3:
            raise ValueError("view must have a trailing dimension of size 3")
        if not view.is_floating_point():
            raise TypeError("view must be a floating-point tensor")
        if view.device != self.color_logit.device:
            raise ValueError("view and model must be on the same device")
        if view.numel() == 0:
            return self.color_logit.new_zeros(view.shape)

        flat = view.reshape(-1, 3).to(dtype=self.color_logit.dtype)
        parts = []
        for start in range(0, flat.shape[0], _QUERY_CHUNK):
            stop = min(start + _QUERY_CHUNK, flat.shape[0])
            parts.append(self.environment_net(flat[start:stop]))
        return torch.cat(parts, dim=0).reshape(view.shape)

    def forward(self, points: torch.Tensor, view: torch.Tensor) -> torch.Tensor:
        """Render selected global point indices from point-to-camera views."""
        if not isinstance(points, torch.Tensor) or not isinstance(view, torch.Tensor):
            raise TypeError("points and view must be torch.Tensors")
        if points.ndim != 1:
            raise ValueError("points must be a one-dimensional tensor")
        if not (points.dtype == torch.int64 or points.dtype == torch.int32):
            raise TypeError("points must have an integer dtype")
        if view.ndim != 2 or view.shape[-1] != 3:
            raise ValueError("view must have shape (M, 3)")
        if not view.is_floating_point():
            raise TypeError("view must be a floating-point tensor")
        if points.device != self.color_logit.device or view.device != self.color_logit.device:
            raise ValueError("points, view and model must be on the same device")
        if points.shape[0] != view.shape[0]:
            raise ValueError("points and view must have the same leading dimension")
        if points.numel() == 0:
            return self.color_logit.new_zeros((0, 3))

        points = points.to(dtype=torch.long)
        low = int(points.min().item())
        high = int(points.max().item())
        if low < 0 or high >= self.num_points:
            raise IndexError("point index outside the model's point cloud")

        view = view.to(dtype=self.color_logit.dtype)
        all_diffuse = self.diffuse()
        all_roughness = self.roughness()
        all_normals = self.normals()

        parts = []
        for start in range(0, points.shape[0], _QUERY_CHUNK):
            stop = min(start + _QUERY_CHUNK, points.shape[0])
            idx = points[start:stop]
            v = _unit(view[start:stop])
            n = all_normals[idx]
            albedo = all_diffuse[idx]
            roughness = all_roughness[idx]

            nv = (n * v).sum(dim=-1).clamp_min(0.0)
            h = _unit(n + v)
            ndoth = (n * h).sum(dim=-1).clamp(0.0, 1.0)
            vdoth = (v * h).sum(dim=-1).clamp(0.0, 1.0)
            reflection = _unit(2.0 * nv.unsqueeze(-1) * n - v)

            env_n = self.environment(n)
            env_r = self.environment(reflection)

            # A rough interface mixes the mirror radiance with normal light.
            gloss = (1.0 - roughness).clamp(0.0, 1.0).pow(1.5)
            spec_light = (
                env_r * gloss.unsqueeze(-1)
                + env_n * (1.0 - gloss.unsqueeze(-1))
            )

            fresnel = self.fresnel_f0 + (1.0 - self.fresnel_f0) * (
                (1.0 - vdoth).clamp_min(0.0).pow(5.0).unsqueeze(-1)
            )
            # Bounded, smooth highlight lobe; no division by roughness.
            lobe = torch.exp(
                -(1.0 - ndoth) / (roughness.square() + 0.02)
            )
            rgb = (
                albedo * (1.0 - fresnel) * env_n
                + fresnel * lobe.unsqueeze(-1) * spec_light
            )
            parts.append(rgb)
        return torch.cat(parts, dim=0)


def fit(
    obs: torch.Tensor,
    base: torch.Tensor,
    normals: torch.Tensor,
    views: torch.Tensor,
    valid: torch.Tensor,
    steps: int = 520,
    seed: int = 59,
) -> tuple[PaintReflectanceModel, list[dict[str, float | int]]]:
    """Fit a differentiable paint model using valid observations only.

    Inputs must share one device.  CUDA tensors are the intended deployment;
    CPU tensors are accepted for the bundled small self-test.  No held-out
    observation or external state is consulted.  Returns the fitted model and
    a JSON-serializable list of minibatch loss records.
    """
    if not all(
        isinstance(t, torch.Tensor) for t in (obs, base, normals, views, valid)
    ):
        raise TypeError("obs, base, normals, views and valid must be tensors")

    if obs.ndim != 3 or obs.shape[-1] != 3:
        raise ValueError("obs must have shape (N, K, 3)")
    n_points, n_views = int(obs.shape[0]), int(obs.shape[1])
    if n_points <= 0 or n_views <= 0:
        raise ValueError("the point cloud and observation count must be non-empty")
    if base.shape != (n_points, 3):
        raise ValueError("base must have shape (N, 3)")
    if normals.shape != (n_points, 3):
        raise ValueError("normals must have shape (N, 3)")
    if views.shape != (n_points, n_views, 3):
        raise ValueError("views must have shape (N, K, 3)")
    if valid.shape != (n_points, n_views):
        raise ValueError("valid must have shape (N, K)")

    device = obs.device
    for value in (base, normals, views, valid):
        if value.device != device:
            raise ValueError("all inputs must share one device")
    for name, value in (
        ("obs", obs),
        ("base", base),
        ("normals", normals),
        ("views", views),
    ):
        if not value.is_floating_point():
            raise TypeError(f"{name} must be floating-point")
    if valid.dtype != torch.bool:
        raise TypeError("valid must be a boolean tensor")
    if not bool(torch.isfinite(base).all()):
        raise ValueError("base contains non-finite values")
    normals_f = normals.detach().to(dtype=torch.float32)
    if not bool(torch.isfinite(normals_f).all()):
        raise ValueError("normals contain non-finite values")
    if bool((normals_f.square().sum(dim=-1) <= 1e-12).any()):
        raise ValueError("normals must be non-zero")

    try:
        steps = int(steps)
        seed = int(seed)
    except (TypeError, ValueError) as exc:
        raise TypeError("steps and seed must be integers") from exc
    if steps < 0:
        raise ValueError("steps must be non-negative")

    # Build a sorted list of valid flat observation indices.  Never inspect
    # obs or views at invalid slots, even if those slots contain NaN or junk.
    flat_valid = torch.arange(
        n_points * n_views, dtype=torch.long, device=device
    ).reshape(n_points, n_views)[valid]
    num_valid = int(flat_valid.numel())
    valid_points = flat_valid // n_views

    if num_valid:
        obs_valid = obs.reshape(-1, 3)[flat_valid].to(dtype=torch.float32)
        views_valid = views.reshape(-1, 3)[flat_valid].to(dtype=torch.float32)
        if not bool(torch.isfinite(obs_valid).all()):
            raise ValueError("a valid observation contains non-finite RGB")
        if not bool(torch.isfinite(views_valid).all()):
            raise ValueError("a valid view contains a non-finite direction")
        if bool((views_valid.norm(dim=-1) <= 1e-6).any()):
            raise ValueError("a valid view has zero length")
        views_valid = _unit(views_valid)

        base_valid = base.reshape(n_points, 3)[valid_points].to(dtype=torch.float32)
        ratio = (obs_valid.clamp_min(0.0) + 0.02) / (
            base_valid.clamp_min(0.01) + 0.02
        )
        ambient = ratio.median(dim=0).values.clamp(0.1, 8.0).detach().to(
            dtype=torch.float32, device="cpu"
        )
        del base_valid, ratio
    else:
        obs_valid = obs.new_empty((0, 3), dtype=torch.float32)
        views_valid = views.new_empty((0, 3), dtype=torch.float32)
        ambient = torch.full((3,), 0.7, dtype=torch.float32)

    # nn.Linear initialization and local sampling are both reproducible.
    torch.manual_seed(seed)
    model = PaintReflectanceModel(
        base.detach().to(dtype=torch.float32, device="cpu"),
        normals.detach().to(dtype=torch.float32, device="cpu"),
        ambient,
    ).to(device)

    if steps == 0 or num_valid == 0:
        model.eval()
        return model, []

    counts = valid.sum(dim=1, dtype=torch.long)
    starts = counts.cumsum(dim=0) - counts
    active = torch.nonzero(counts > 0, as_tuple=False).reshape(-1)
    num_active = int(active.numel())
    generator = torch.Generator(device=device)
    generator.manual_seed(seed)

    optimizer = torch.optim.Adam(
        [
            {"params": [model.color_delta], "lr": 0.040},
            {"params": [model.roughness_raw], "lr": 0.020},
            {"params": [model.normal_raw], "lr": 0.006},
            {
                "params": list(model.environment_net.parameters()),
                "lr": 0.003,
                "weight_decay": 1e-5,
            },
        ],
        betas=(0.9, 0.99),
        eps=1e-8,
    )
    min_factor = 0.15

    def lr_factor(step: int) -> float:
        if steps <= 1:
            return 1.0
        progress = min(float(step) / float(steps - 1), 1.0)
        return min_factor + (1.0 - min_factor) * 0.5 * (
            1.0 + math.cos(math.pi * progress)
        )

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_factor)
    trace: list[dict[str, float | int]] = []
    all_observations = num_valid <= _BATCH_OBS

    for step in range(steps):
        optimizer.zero_grad(set_to_none=True)

        if all_observations:
            sample_points = valid_points
            sample_views = views_valid
            sample_targets = obs_valid
        else:
            # Point-balanced effective observation sampling: every active
            # point has equal expected weight, and one valid view is drawn
            # uniformly for each selected point.
            chosen = active[
                torch.randint(
                    0,
                    num_active,
                    (_BATCH_OBS,),
                    dtype=torch.long,
                    device=device,
                    generator=generator,
                )
            ]
            chosen_counts = counts[chosen]
            offsets = (
                torch.rand(
                    _BATCH_OBS,
                    dtype=torch.float32,
                    device=device,
                    generator=generator,
                )
                * chosen_counts.to(dtype=torch.float32)
            ).to(dtype=torch.long)
            offsets = torch.minimum(offsets, chosen_counts - 1)
            slots = starts[chosen] + offsets
            sample_points = valid_points[slots]
            sample_views = views_valid[slots]
            sample_targets = obs_valid[slots]

        prediction = model(sample_points, sample_views)
        residual = prediction - sample_targets
        # Charbonnier loss: smooth L1-like gradients for robust view outliers.
        data_loss = (
            torch.sqrt(residual.square() + _ROBUST_EPS * _ROBUST_EPS)
            - _ROBUST_EPS
        ).mean()

        # Sparse parameters receive regularization only when observed in the
        # minibatch; this prevents Adam from dragging unseen colors every step.
        unique_points = torch.unique(sample_points)
        diffuse_loss = (
            model.diffuse()[unique_points] - model.base_prior[unique_points]
        ).square().mean()
        roughness_loss = (
            model.roughness()[unique_points] - _ROUGH_INIT
        ).square().mean()
        normal_loss = model.normal_raw[unique_points].square().mean()
        reg_loss = (
            _BASE_PRIOR_W * diffuse_loss
            + _ROUGH_PRIOR_W * roughness_loss
            + _NORMAL_PRIOR_W * normal_loss
        )
        loss = data_loss + reg_loss

        if not bool(torch.isfinite(loss).detach()):
            raise FloatingPointError(f"non-finite loss at step {step}")
        if (
            step == 0
            or step == steps - 1
            or (step + 1) % _LOG_EVERY == 0
        ):
            trace.append(
                {
                    "step": step + 1,
                    "loss": float(loss.detach().item()),
                    "data": float(data_loss.detach().item()),
                    "reg": float(reg_loss.detach().item()),
                    "batch": int(sample_points.numel()),
                    "valid_observations": num_valid,
                }
            )

        loss.backward()
        torch.nn.utils.clip_grad_norm_(
            model.parameters(), max_norm=10.0, error_if_nonfinite=True
        )
        optimizer.step()
        scheduler.step()

    optimizer.zero_grad(set_to_none=True)
    model.eval()
    return model, trace


def _self_test() -> None:
    """Small CPU smoke/learning/gradient test for the complete API."""
    torch.manual_seed(20261226)
    n_points, n_views = 32, 6
    base = torch.rand(n_points, 3) * 0.32 + 0.06
    raw_normals = torch.randn(n_points, 3)
    raw_normals[:, 1] += 0.8
    normals = _unit(raw_normals)
    views = _unit(normals[:, None, :] + 0.35 * torch.randn(n_points, n_views, 3))
    roughness = 0.15 + 0.30 * torch.rand(n_points)
    valid = torch.ones((n_points, n_views), dtype=torch.bool)
    valid[:, -1] = False
    valid[0, 0] = False

    def toy_env(direction: torch.Tensor) -> torch.Tensor:
        d = _unit(direction)
        lum = (
            0.80
            + 0.40 * d[..., 1].clamp_min(0.0)
            + 0.10 * d[..., 0]
            + 0.05 * d[..., 2]
        ).clamp_min(0.05)
        return lum.unsqueeze(-1) * torch.tensor([1.0, 0.95, 0.88])

    nv = (normals[:, None, :] * views).sum(dim=-1).clamp_min(0.0)
    h = _unit(normals[:, None, :] + views)
    ndoth = (normals[:, None, :] * h).sum(dim=-1).clamp(0.0, 1.0)
    vdoth = (views * h).sum(dim=-1).clamp(0.0, 1.0)
    reflection = _unit(2.0 * nv.unsqueeze(-1) * normals[:, None, :] - views)
    fresnel = 0.04 + 0.96 * (1.0 - vdoth).pow(5.0)
    gloss = (1.0 - roughness)[:, None].pow(1.5)
    env_n = toy_env(normals)
    env_r = toy_env(reflection)
    spec_light = (
        gloss.unsqueeze(-1) * env_r
        + (1.0 - gloss.unsqueeze(-1)) * env_n[:, None, :]
    )
    lobe = torch.exp(-(1.0 - ndoth) / (roughness[:, None].square() + 0.02))
    target = (
        base[:, None, :] * (1.0 - fresnel).unsqueeze(-1) * env_n[:, None, :]
        + fresnel.unsqueeze(-1) * lobe.unsqueeze(-1) * spec_light
    )

    # Invalid slots are deliberately poisoned: a correct fit must ignore them.
    obs = target.clone()
    masked_views = views.clone()
    obs[~valid] = float("nan")
    masked_views[~valid] = float("nan")

    model, trace = fit(
        obs, base, normals, masked_views, valid, steps=24, seed=59
    )
    json.dumps(trace, allow_nan=False)
    assert trace and all(math.isfinite(item["loss"]) for item in trace)
    assert min(item["loss"] for item in trace) < trace[0]["loss"]

    diffuse = model.diffuse()
    assert diffuse.shape == (n_points, 3)
    assert bool(torch.isfinite(diffuse).all())
    assert bool((diffuse >= 0.0).all() and (diffuse <= 1.0).all())
    env_out = model.environment(normals)
    assert env_out.shape == (n_points, 3)
    assert bool(torch.isfinite(env_out).all()) and bool((env_out > 0.0).all())
    probe = torch.tensor([0, 3, 7], dtype=torch.long)
    rendered = model(probe, normals[probe])
    assert rendered.shape == (3, 3)
    assert bool(torch.isfinite(rendered).all())
    empty = model(torch.empty((0,), dtype=torch.long), torch.empty((0, 3)))
    assert empty.shape == (0, 3)

    # Differentiability with respect to both the viewpoint and the parameters.
    probe_view = normals[probe].clone().detach().requires_grad_(True)
    value = model(probe, probe_view).square().mean()
    gradients = torch.autograd.grad(
        value, (probe_view, *tuple(model.parameters())), allow_unused=True
    )
    assert gradients[0] is not None
    assert bool(torch.isfinite(gradients[0]).all())
    assert any(
        grad is not None and bool(torch.isfinite(grad).all())
        for grad in gradients[1:]
    )
    print(
        "reflect.py CPU self-test passed; "
        f"first loss={trace[0]['loss']:.6f}, last loss={trace[-1]['loss']:.6f}"
    )


if __name__ == "__main__":
    _self_test()
