"""Neural inverse rendering factorization for multi-view paint and glass.

The public entry point is::

    model, trace = fit(obs, dirs, valid, normals, part, xyz, steps=900, seed=781)

``obs`` contains linear RGB observations, ``dirs`` contains unit point-to-camera
directions, and ``valid`` selects the photographs that may be read.  Invalid
slots are never used, including when they contain non-finite values.

The returned ``model`` exposes the required API::

    body, spec, r, gain = model.components(ids, view)

All four outputs have shape ``(len(ids), 3)`` and live on the model device.
``body`` is linear diffuse/body colour, ``spec`` is the fitted original
specular contribution, and ``r`` is the unit mirror reflection direction.
The shared direction network produces a positive environment whose sphere
mean is 0.18.  Consequently ``spec == gain * model.environment(r)`` and
``body + spec`` is the reconstructed colour.  A new environment with sphere
mean 0.18 can replace ``spec`` with ``gain * new_env(r)``.

Only differentiable torch components are used.  No texture, external model,
held-out image, or non-valid observation is consulted during fitting.
"""

from __future__ import annotations

import math

import torch
from torch import nn
from torch.nn import functional as F


_ENV_MEAN = 0.18
_ENV_EPS = 1e-4
_BODY_EPS = 1e-4
_ROBUST_EPS = 0.02

_ROUGH_MIN = 0.03
_ROUGH_MAX = 0.90
_ROUGH_INIT = (0.38, 0.12)  # paint, glass
_F0_MIN = 0.02
_F0_MAX = 0.15
_F0_INIT = (0.04, 0.06)  # paint, glass
_SPEC_INIT = (24.0, 36.0)  # normalized-environment response scale
_SPEC_EPS = 0.05

_ENV_HIDDEN = 64
_ENV_FREQS = (1.0, 2.0, 4.0, 8.0, 16.0)
_ENV_PROBES = 128
_BATCH_OBS = 8192

_W_HINGE = 0.80
_W_LOW = 0.015
_W_CELL_DEV = 0.06
_W_CELL_ANCHOR = 0.03
_W_PART_ANCHOR = 0.01
_W_ROUGH = 0.002
_W_F0 = 0.002
_W_SPEC_SCALE = 0.0002


def _unit_or(x: torch.Tensor, fallback: torch.Tensor) -> torch.Tensor:
    """Return unit vectors, using ``fallback`` where the norm vanishes."""
    norm = x.norm(dim=-1, keepdim=True)
    safe = norm > 1e-12
    return torch.where(safe, x / norm.clamp_min(1e-12), fallback)


def _safe_unit(x: torch.Tensor) -> torch.Tensor:
    """Return unit vectors with a deterministic unit-axis fallback."""
    axis = torch.zeros_like(x)
    axis[..., -1] = 1.0
    return _unit_or(x, axis)


def _inv_softplus(x: torch.Tensor) -> torch.Tensor:
    """Numerically safe inverse of softplus for positive initialization."""
    x = torch.as_tensor(x, dtype=torch.float32)
    clipped = x.clamp(1e-7, 20.0)
    small = torch.log(torch.expm1(clipped))
    return torch.where(x > 20.0, x, small)


def _logit(p: torch.Tensor) -> torch.Tensor:
    p = p.clamp(1e-5, 1.0 - 1e-5)
    return torch.log(p / (1.0 - p))


def _fibonacci_sphere(count: int) -> torch.Tensor:
    """Deterministic near-uniform directions on the unit sphere."""
    i = torch.arange(count, dtype=torch.float64)
    z = 1.0 - (2.0 * i + 1.0) / float(count)
    r = torch.sqrt((1.0 - z.square()).clamp_min(0.0))
    phi = (math.pi * (3.0 - math.sqrt(5.0))) * i
    directions = torch.stack(
        (r * torch.cos(phi), r * torch.sin(phi), z), dim=-1
    )
    return directions.to(dtype=torch.float32)


def _make_cells(
    xyz: torch.Tensor, part_index: torch.Tensor
) -> tuple[torch.Tensor, int]:
    """Assign deterministic part-local surface cells from surface positions."""
    n_points = int(xyz.shape[0])
    cells = torch.zeros(n_points, dtype=torch.long, device=xyz.device)
    offset = 0
    for part_id in (0, 1):
        selected = torch.nonzero(part_index == part_id, as_tuple=False).reshape(-1)
        count = int(selected.numel())
        if count == 0:
            continue
        if count < 8:
            cells[selected] = offset
            offset += 1
            continue
        points = xyz[selected].to(dtype=torch.float32)
        lo = torch.quantile(points, 0.10, dim=0)
        hi = torch.quantile(points, 0.90, dim=0)
        extent = (hi - lo).clamp_min(1e-5)
        # A surface is locally two-dimensional; this keeps cells populated.
        bins = int(math.ceil(math.sqrt(float(count) / 10.0)))
        bins = max(2, min(8, bins))
        grid = ((points - lo) / extent * float(bins)).floor().long()
        grid = grid.clamp(0, bins - 1)
        raw_id = grid[:, 0] * (bins * bins) + grid[:, 1] * bins + grid[:, 2]
        unique, inverse = torch.unique(raw_id, return_inverse=True)
        cells[selected] = inverse + offset
        offset += int(unique.numel())
    return cells, offset


class _DirectionEnvironment(nn.Module):
    """Positive shared environment over directions with fixed sphere mean."""

    def __init__(self) -> None:
        super().__init__()
        self.register_buffer(
            "freqs", torch.tensor(_ENV_FREQS, dtype=torch.float32)
        )
        self.register_buffer("probes", _fibonacci_sphere(_ENV_PROBES))
        in_features = 3 + 2 * 3 * len(_ENV_FREQS)
        self.hidden = nn.Sequential(
            nn.Linear(in_features, _ENV_HIDDEN),
            nn.SiLU(),
            nn.Linear(_ENV_HIDDEN, _ENV_HIDDEN),
            nn.SiLU(),
        )
        self.out = nn.Linear(_ENV_HIDDEN, 3)
        # Small initial output variation keeps the normalized environment
        # non-uniform while starting close to a neutral mean radiance.
        nn.init.normal_(self.out.weight, mean=0.0, std=0.04)
        nn.init.zeros_(self.out.bias)

    def _features(self, direction: torch.Tensor) -> torch.Tensor:
        d = _safe_unit(direction.to(dtype=torch.float32))
        waves = d.unsqueeze(-1) * self.freqs
        return torch.cat(
            (d, torch.sin(waves).flatten(-2), torch.cos(waves).flatten(-2)),
            dim=-1,
        )

    def _raw(self, direction: torch.Tensor) -> torch.Tensor:
        logits = self.out(self.hidden(self._features(direction)))
        return F.softplus(logits) + _ENV_EPS

    def forward(self, direction: torch.Tensor) -> torch.Tensor:
        original_shape = direction.shape
        flat = direction.reshape(-1, 3)
        raw = self._raw(flat)
        probe = self._raw(self.probes)
        # Normalize by one scalar over directions and channels so colour
        # ratios remain free and the sphere mean is exactly 0.18.
        normalizer = probe.mean().clamp_min(1e-8)
        return (raw * (_ENV_MEAN / normalizer)).reshape(original_shape)


class FactorModel(nn.Module):
    """Per-point body colour plus a shared neural specular environment."""

    def __init__(
        self,
        normals: torch.Tensor,
        part_index: torch.Tensor,
        cells: torch.Tensor,
        num_cells: int,
        low_target: torch.Tensor,
        body_init: torch.Tensor,
        exposure: float,
    ) -> None:
        super().__init__()
        self.num_points = int(normals.shape[0])
        self.num_cells = int(num_cells)
        self.register_buffer("normals", normals.to(dtype=torch.float32).clone())
        self.register_buffer("part_index", part_index.to(dtype=torch.long).clone())
        self.register_buffer("cell_id", cells.to(dtype=torch.long).clone())
        self.register_buffer("low_target", low_target.to(dtype=torch.float32).clone())
        self.register_buffer(
            "exposure_t", torch.tensor(float(exposure), dtype=torch.float32)
        )

        init_body = body_init.to(dtype=torch.float32).clamp_min(_BODY_EPS + 1e-5)
        body_raw = _inv_softplus(init_body - _BODY_EPS)
        self.body_raw = nn.Parameter(body_raw)

        self._rough_init = torch.tensor(_ROUGH_INIT, dtype=torch.float32)
        self._f0_init = torch.tensor(_F0_INIT, dtype=torch.float32)
        self._spec_init = torch.tensor(_SPEC_INIT, dtype=torch.float32)
        self.register_buffer("rough_init", self._rough_init)
        self.register_buffer("f0_init", self._f0_init)
        self.register_buffer("spec_init", self._spec_init)

        rough_fraction = (self._rough_init - _ROUGH_MIN) / (_ROUGH_MAX - _ROUGH_MIN)
        self.rough_raw = nn.Parameter(_logit(rough_fraction))
        f0_fraction = (self._f0_init - _F0_MIN) / (_F0_MAX - _F0_MIN)
        self.f0_raw = nn.Parameter(_logit(f0_fraction))
        self.spec_raw = nn.Parameter(_inv_softplus(self._spec_init - _SPEC_EPS))

        self.env = _DirectionEnvironment()

    def _body_normalized(self) -> torch.Tensor:
        return _BODY_EPS + F.softplus(self.body_raw)

    def _signature(self) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
        roughness = _ROUGH_MIN + (_ROUGH_MAX - _ROUGH_MIN) * torch.sigmoid(
            self.rough_raw
        )
        f0 = _F0_MIN + (_F0_MAX - _F0_MIN) * torch.sigmoid(self.f0_raw)
        spec_scale = _SPEC_EPS + F.softplus(self.spec_raw)
        return roughness, f0, spec_scale

    def roughness(self) -> torch.Tensor:
        """Return per-point isotropic scalar roughness in [0.03, 0.90]."""
        roughness, _, _ = self._signature()
        return roughness[self.part_index]

    def fresnel_f0(self) -> torch.Tensor:
        """Return the learned scalar normal-incidence reflectance per point."""
        _, f0, _ = self._signature()
        return f0[self.part_index]

    def environment(self, direction: torch.Tensor) -> torch.Tensor:
        """Evaluate the positive environment with sphere mean 0.18."""
        if not isinstance(direction, torch.Tensor):
            raise TypeError("direction must be a torch.Tensor")
        if not direction.is_floating_point():
            raise TypeError("direction must be floating-point")
        if direction.ndim < 1 or direction.shape[-1] != 3:
            raise ValueError("direction must have a trailing dimension of size 3")
        device = self.exposure_t.device
        if direction.device != device:
            raise ValueError("direction and model must be on the same device")
        if direction.numel() == 0:
            return direction.new_zeros(tuple(direction.shape[:-1]) + (3,), dtype=torch.float32)
        return self.env(direction)

    def _validate_query(
        self, ids: torch.Tensor, view: torch.Tensor
    ) -> tuple[torch.Tensor, torch.Tensor]:
        device = self.exposure_t.device
        if not isinstance(view, torch.Tensor):
            raise TypeError("view must be a torch.Tensor")
        if not view.is_floating_point():
            raise TypeError("view must be floating-point")
        if view.ndim != 2 or view.shape[-1] != 3:
            raise ValueError("view must have shape (M, 3)")
        if view.device != device:
            raise ValueError("view and model must be on the same device")
        if not isinstance(ids, torch.Tensor):
            ids = torch.as_tensor(ids, dtype=torch.long, device=device)
        if ids.dtype not in (
            torch.int8,
            torch.int16,
            torch.int32,
            torch.int64,
            torch.uint8,
        ):
            raise TypeError("ids must have an integer dtype")
        if ids.device != device:
            raise ValueError("ids and model must be on the same device")
        if ids.ndim != 1:
            raise ValueError("ids must be one-dimensional")
        if ids.shape[0] != view.shape[0]:
            raise ValueError("ids and view must have the same leading dimension")
        index = ids.to(dtype=torch.long)
        if index.numel() > 0:
            if int(index.min().item()) < 0 or int(index.max().item()) >= self.num_points:
                raise IndexError("point index outside the model point cloud")
        return index, view.to(dtype=torch.float32)

    def _direction_terms(
        self, index: torch.Tensor, view: torch.Tensor
    ) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        """Compute reflection, Fresnel, roughness lobe, and positive gain."""
        n_original = self.normals[index]
        v = _safe_unit(view)
        nv_raw = (n_original * v).sum(dim=-1, keepdim=True)
        n_face = torch.where(nv_raw < 0.0, -n_original, n_original)
        ndv = nv_raw.abs()

        h_sum = n_face + v
        h_norm = h_sum.norm(dim=-1, keepdim=True)
        h = torch.where(
            h_norm > 1e-10,
            h_sum / h_norm.clamp_min(1e-10),
            n_face,
        )
        ndoth = (n_face * h).sum(dim=-1).clamp(0.0, 1.0)
        vdoth = (v * h).sum(dim=-1).clamp(0.0, 1.0)

        reflected = 2.0 * nv_raw * n_original - v
        r = _safe_unit(reflected)

        roughness, f0, spec_scale = self._signature()
        part = self.part_index[index]
        roughness_i = roughness[part]
        f0_i = f0[part]
        scale_i = spec_scale[part]

        fresnel = f0_i + (1.0 - f0_i) * (1.0 - vdoth).clamp_min(0.0).pow(5.0)
        # Bounded isotropic microfacet lobe; no division by roughness.
        lobe = torch.exp(
            -(1.0 - ndoth) / (roughness_i.square() + 0.02)
        ) * (1.0 - 0.25 * roughness_i)
        gain_units = (scale_i * fresnel * lobe).clamp_min(1e-8)
        return r, gain_units, roughness_i, f0_i, ndv

    def _decompose_normalized(
        self, index: torch.Tensor, view: torch.Tensor
    ) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        r, gain_units, _, _, _ = self._direction_terms(index, view)
        env_r = self.env(r)
        body = self._body_normalized()[index]
        spec = gain_units.unsqueeze(-1) * env_r
        return body, spec, r, gain_units

    def components(
        self, ids: torch.Tensor, view: torch.Tensor
    ) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor, torch.Tensor]:
        """Return (body, spec, r, gain), each shaped (len(ids), 3).

        ``ids`` select global point indices and ``view`` holds unit
        point-to-camera directions.  ``gain * new_env(r)`` is the relit
        specular term for a new environment whose sphere mean is 0.18.
        """
        index, view_f = self._validate_query(ids, view)
        if index.numel() == 0:
            empty = self.exposure_t.new_zeros((0, 3), dtype=torch.float32)
            return empty, empty.clone(), empty.clone(), empty.clone()

        body, spec, r, gain_units = self._decompose_normalized(index, view_f)
        gain_scalar = gain_units * self.exposure_t
        gain = gain_scalar.unsqueeze(-1).expand(-1, 3).contiguous()
        # Scale both terms by the same robust exposure used during fitting.
        # This preserves spec == gain * environment(r) up to float rounding.
        spec_out = spec * self.exposure_t
        body_out = body * self.exposure_t
        return body_out, spec_out, r, gain

    def forward(self, ids: torch.Tensor, view: torch.Tensor) -> torch.Tensor:
        body, spec, _, _ = self.components(ids, view)
        return body + spec


def _lower_quantile_targets(
    obs: torch.Tensor, valid: torch.Tensor, level: float = 0.20
) -> torch.Tensor:
    """Per-point per-channel low quantile, reading valid obs only."""
    n_points, n_views = int(obs.shape[0]), int(obs.shape[1])
    values = obs.to(dtype=torch.float32).clamp_min(0.0)
    values = torch.where(
        valid.unsqueeze(-1), values, torch.full_like(values, float("inf"))
    )
    sorted_values, _ = torch.sort(values, dim=1)
    counts = valid.sum(dim=1, dtype=torch.long).clamp_min(1)
    index = torch.floor((counts - 1).to(torch.float32) * level).long()
    index = index.clamp(0, max(n_views - 1, 0))
    gathered = sorted_values[
        torch.arange(n_points, device=obs.device)[:,None], index.unsqueeze(-1).expand(-1, 3),
        torch.arange(3, device=obs.device).unsqueeze(0),
    ]
    gathered = torch.where(
        counts.unsqueeze(-1) > 0, gathered, torch.zeros_like(gathered)
    )
    return torch.nan_to_num(gathered, nan=0.0, posinf=0.0, neginf=0.0)


def _cell_regularizers(
    model: FactorModel, body: torch.Tensor
) -> tuple[torch.Tensor, torch.Tensor, torch.Tensor]:
    """Return cell-deviation, cell-anchor and part-anchor penalties."""
    low = model.low_target
    cell = model.cell_id
    count = torch.bincount(cell, minlength=model.num_cells).clamp_min(1)
    count_f = count.to(dtype=body.dtype).unsqueeze(-1)
    cell_body_sum = body.new_zeros((model.num_cells, 3)).index_add_(0, cell, body)
    cell_low_sum = low.new_zeros((model.num_cells, 3)).index_add_(0, cell, low)
    cell_body_mean = cell_body_sum / count_f
    cell_low_mean = cell_low_sum / count_f
    cell_deviation = (body - cell_body_mean[cell]).square().mean()
    cell_anchor = (cell_body_mean - cell_low_mean).square().mean()

    part = model.part_index
    part_anchor = body.new_zeros(())
    for part_id in (0, 1):
        selected = part == part_id
        if bool(selected.any()):
            part_anchor = part_anchor + (
                body[selected].mean(dim=0) - low[selected].mean(dim=0)
            ).square().mean()
    part_anchor = part_anchor / 2.0
    return cell_deviation, cell_anchor, part_anchor


def _json_float(value: torch.Tensor) -> float:
    result = float(value.detach().to(dtype=torch.float64).mean().cpu().item())
    if not math.isfinite(result):
        raise FloatingPointError("non-finite trace value")
    return result


@torch.no_grad()
def _summary(
    model: FactorModel,
    targets: torch.Tensor,
    point_ids: torch.Tensor,
    directions: torch.Tensor,
    valid_count: int,
    generator: torch.Generator,
    device: torch.device,
) -> dict[str, object]:
    """Compute small JSON-safe reconstruction statistics."""
    if valid_count == 0:
        return {
            "mean_body_rgb": [0.0, 0.0, 0.0],
            "mean_spec_rgb": [0.0, 0.0, 0.0],
            "mean_gain_rgb": [0.0, 0.0, 0.0],
            "mean_reflection_norm": 0.0,
            "reconstruction_charbonnier": 0.0,
            "sample_count": 0,
        }
    take = min(valid_count, 4096)
    if valid_count <= take:
        chosen = torch.arange(valid_count, device=device, dtype=torch.long)
    else:
        chosen = torch.randint(
            0, valid_count, (take,), dtype=torch.long, device=device,
            generator=generator,
        )
    body, spec, r, gain = model.components(
        point_ids[chosen], directions[chosen]
    )
    pred = body + spec
    residual = pred - targets[chosen]
    robust = (
        torch.sqrt(residual.square() + _ROBUST_EPS * _ROBUST_EPS) - _ROBUST_EPS
    ).mean()
    return {
        "mean_body_rgb": body.mean(dim=0).detach().cpu().tolist(),
        "mean_spec_rgb": spec.mean(dim=0).detach().cpu().tolist(),
        "mean_gain_rgb": gain.mean(dim=0).detach().cpu().tolist(),
        "mean_reflection_norm": _json_float(r.norm(dim=-1)),
        "reconstruction_charbonnier": _json_float(robust),
        "sample_count": int(take),
    }


def fit(
    obs: torch.Tensor,
    dirs: torch.Tensor,
    valid: torch.Tensor,
    normals: torch.Tensor,
    part: torch.Tensor,
    xyz: torch.Tensor,
    steps: int = 900,
    seed: int = 781,
) -> tuple[FactorModel, dict[str, object]]:
    """Fit the factorized paint/glass appearance model on valid photos only.

    Inputs are linear RGB observations shaped (N, K, 3), unit point-to-camera
    directions (N, K, 3), a boolean validity mask (N, K), surface normals
    (N, 3), part labels (N,) with 1=paint and 2=glass, and point positions
    (N, 3).  All inputs must share one device.  CUDA is the intended setting;
    CPU tensors are accepted for small deterministic checks.

    The trace is a plain dictionary containing Python scalars and lists only.
    """
    tensors = (obs, dirs, valid, normals, part, xyz)
    if not all(isinstance(value, torch.Tensor) for value in tensors):
        raise TypeError("obs, dirs, valid, normals, part and xyz must be tensors")
    if obs.ndim != 3 or obs.shape[-1] != 3:
        raise ValueError("obs must have shape (N, K, 3)")
    n_points, n_views = int(obs.shape[0]), int(obs.shape[1])
    if n_points <= 0 or n_views <= 0:
        raise ValueError("the point set and observation count must be non-empty")
    if dirs.shape != (n_points, n_views, 3):
        raise ValueError("dirs must have shape (N, K, 3)")
    if valid.shape != (n_points, n_views):
        raise ValueError("valid must have shape (N, K)")
    if normals.shape != (n_points, 3):
        raise ValueError("normals must have shape (N, 3)")
    if part.shape != (n_points,):
        raise ValueError("part must have shape (N,)")
    if xyz.shape != (n_points, 3):
        raise ValueError("xyz must have shape (N, 3)")

    device = obs.device
    for name, value in (
        ("dirs", dirs), ("valid", valid), ("normals", normals),
        ("part", part), ("xyz", xyz),
    ):
        if value.device != device:
            raise ValueError(f"{name} and obs must share one device")
    for name, value in (("obs", obs), ("dirs", dirs), ("normals", normals), ("xyz", xyz)):
        if not value.is_floating_point():
            raise TypeError(f"{name} must be floating-point")
    if valid.dtype != torch.bool:
        raise TypeError("valid must have a boolean dtype")
    if part.is_floating_point() or part.dtype == torch.bool:
        raise TypeError("part must have an integer dtype")
    if not bool(torch.isfinite(normals).all()):
        raise ValueError("normals contain non-finite values")
    normals_f = _safe_unit(normals.to(dtype=torch.float32))
    if bool((normals_f.square().sum(dim=-1) <= 1e-12).any()):
        raise ValueError("normals must be non-zero")
    if not bool(torch.isfinite(xyz).all()):
        raise ValueError("xyz contains non-finite values")

    part_long = part.to(dtype=torch.long)
    if bool(((part_long != 1) & (part_long != 2)).any()):
        raise ValueError("part must contain only 1 (paint) or 2 (glass)")
    part_index = (part_long == 2).to(dtype=torch.long)

    try:
        steps = int(steps)
        seed = int(seed)
    except (TypeError, ValueError) as exc:
        raise TypeError("steps and seed must be integers") from exc
    if steps < 0:
        raise ValueError("steps must be non-negative")

    # Collect only valid flat observation slots before inspecting observations
    # or directions.  Poisoned invalid slots therefore cannot enter training.
    flat_valid = torch.nonzero(valid.reshape(-1), as_tuple=False).reshape(-1)
    num_valid = int(flat_valid.numel())
    counts = valid.sum(dim=1, dtype=torch.long)

    if num_valid > 0:
        obs_valid = obs.reshape(-1, 3)[flat_valid].to(dtype=torch.float32)
        dirs_valid = dirs.reshape(-1, 3)[flat_valid].to(dtype=torch.float32)
        if not bool(torch.isfinite(obs_valid).all()):
            raise ValueError("a valid observation contains non-finite linear RGB")
        if not bool(torch.isfinite(dirs_valid).all()):
            raise ValueError("a valid direction contains non-finite values")
        dir_norm = dirs_valid.norm(dim=-1, keepdim=True)
        if bool((dir_norm <= 1e-7).any()):
            raise ValueError("a valid direction has zero length")
        dirs_valid = dirs_valid / dir_norm.clamp_min(1e-8)
        point_valid = (flat_valid // n_views).to(dtype=torch.long)

        low_raw = _lower_quantile_targets(obs, valid)
        positive_values = obs_valid.clamp_min(0.0)
        exposure_value = float(
            torch.quantile(positive_values.reshape(-1).detach(), 0.50).item()
        )
        if not math.isfinite(exposure_value) or exposure_value < 1e-4:
            exposure_value = float(
                positive_values.mean().clamp_min(1e-4).detach().item()
            )
        exposure = float(min(max(exposure_value, 1e-4), 1e6))
        targets = (positive_values / exposure).clamp_min(0.0)
        low_norm = low_raw.to(device=device) / exposure
    else:
        obs_valid = obs.new_zeros((0, 3), dtype=torch.float32)
        dirs_valid = obs.new_zeros((0, 3), dtype=torch.float32)
        point_valid = torch.zeros(0, dtype=torch.long, device=device)
        exposure = 1.0
        targets = obs_valid
        low_norm = torch.full((n_points, 3), _BODY_EPS, dtype=torch.float32, device=device)

    cells, num_cells = _make_cells(xyz.to(dtype=torch.float32), part_index)
    body_init = low_norm.clamp_min(_BODY_EPS + 1e-5)

    # Isolated global RNG state makes initialization reproducible and lets
    # minibatches use a dedicated device generator afterwards.
    with torch.random.fork_rng():
        torch.manual_seed(seed)
        model = FactorModel(
            normals_f.detach(),
            part_index,
            cells,
            num_cells,
            low_norm.detach(),
            body_init.detach(),
            exposure,
        ).to(device)
    model._rough_init = model.rough_init
    model._f0_init = model.f0_init
    model._spec_init = model.spec_init

    generator = torch.Generator(device=device)
    generator.manual_seed(seed)

    trace: dict[str, object] = {
        "schema": "factor.v1",
        "seed": seed,
        "steps": steps,
        "steps_completed": 0,
        "points": n_points,
        "views": n_views,
        "valid_observations": num_valid,
        "min_valid_views": int(counts.min().item()) if n_points else 0,
        "max_valid_views": int(counts.max().item()) if n_points else 0,
        "surface_cells": num_cells,
        "exposure_scale": float(exposure),
        "environment_mean": _ENV_MEAN,
        "history": [],
        "final_loss": None,
        "summary": None,
        "limitations": [
            "Fitted from photographic observations only; no held-out check is performed.",
            "Specular transport uses one mirror direction and an isotropic scalar roughness lobe.",
            "The shared environment is low-capacity and fixed to a 0.18 sphere mean; illumination outside observed reflections is extrapolated.",
            "Paint and glass share one environment shape and differ only by part scalar response parameters.",
        ],
    }
    if steps == 0 or num_valid == 0:
        model.eval()
        trace["summary"] = _summary(
            model, targets, point_valid, dirs_valid, num_valid, generator, device
        )
        return model, trace

    optimizer = torch.optim.Adam(
        [
            {"params": [model.body_raw], "lr": 0.040},
            {"params": [model.rough_raw, model.f0_raw], "lr": 0.010},
            {"params": [model.spec_raw], "lr": 0.020},
            {
                "params": list(model.env.parameters()),
                "lr": 0.003,
                "weight_decay": 1e-5,
            },
        ],
        betas=(0.9, 0.99),
        eps=1e-8,
    )

    def lr_factor(step_index: int) -> float:
        progress = float(step_index) / float(max(steps - 1, 1))
        progress = min(max(progress, 0.0), 1.0)
        return 0.15 + 0.85 * 0.5 * (1.0 + math.cos(math.pi * progress))

    scheduler = torch.optim.lr_scheduler.LambdaLR(optimizer, lr_factor)
    log_every = max(1, steps // 30)
    use_all = num_valid <= _BATCH_OBS

    model.train()
    for step_index in range(steps):
        optimizer.zero_grad(set_to_none=True)
        if use_all:
            batch_points = point_valid
            batch_targets = targets
            batch_dirs = dirs_valid
        else:
            selected = torch.randint(
                0, num_valid, (_BATCH_OBS,), dtype=torch.long,
                device=device, generator=generator,
            )
            batch_points = point_valid[selected]
            batch_targets = targets[selected]
            batch_dirs = dirs_valid[selected]

        pred_body, pred_spec, _, _ = model._decompose_normalized(
            batch_points, batch_dirs
        )
        prediction = pred_body + pred_spec
        residual = prediction - batch_targets
        data_loss = (
            torch.sqrt(residual.square() + _ROBUST_EPS * _ROBUST_EPS) - _ROBUST_EPS
        ).mean()

        body_all = model._body_normalized()
        low = model.low_target
        hinge = F.relu(body_all - low - 0.005).square().mean()
        low_prior = (body_all - low).square().mean()
        cell_deviation, cell_anchor, part_anchor = _cell_regularizers(model, body_all)
        roughness, f0, spec_scale = model._signature()
        rough_reg = ((roughness - model.rough_init) / 0.35).square().mean()
        f0_reg = ((f0 - model.f0_init) / 0.10).square().mean()
        spec_reg = (
            torch.log(spec_scale.clamp_min(1e-6) / model.spec_init)
        ).square().mean()
        reg_loss = (
            _W_HINGE * hinge
            + _W_LOW * low_prior
            + _W_CELL_DEV * cell_deviation
            + _W_CELL_ANCHOR * cell_anchor
            + _W_PART_ANCHOR * part_anchor
            + _W_ROUGH * rough_reg
            + _W_F0 * f0_reg
            + _W_SPEC_SCALE * spec_reg
        )
        loss = data_loss + reg_loss
        if not bool(torch.isfinite(loss.detach())):
            raise FloatingPointError(f"non-finite loss at step {step_index}")

        if (
            step_index == 0
            or step_index == steps - 1
            or (step_index + 1) % log_every == 0
        ):
            record = {
                "step": int(step_index + 1),
                "loss": _json_float(loss),
                "data": _json_float(data_loss),
                "reg": _json_float(reg_loss),
                "body_hinge": _json_float(hinge),
                "cell_deviation": _json_float(cell_deviation),
                "cell_anchor": _json_float(cell_anchor),
                "part_anchor": _json_float(part_anchor),
                "roughness_paint": float(roughness[0].detach().cpu().item()),
                "roughness_glass": float(roughness[1].detach().cpu().item()),
                "fresnel_f0_paint": float(f0[0].detach().cpu().item()),
                "fresnel_f0_glass": float(f0[1].detach().cpu().item()),
                "specular_scale_paint": float(spec_scale[0].detach().cpu().item()),
                "specular_scale_glass": float(spec_scale[1].detach().cpu().item()),
                "learning_rate": float(optimizer.param_groups[0]["lr"]),
                "batch": int(batch_points.numel()),
            }
            trace["history"].append(record)
            trace["final_loss"] = record["loss"]

        loss.backward()
        torch.nn.utils.clip_grad_norm_(
            model.parameters(), max_norm=10.0, error_if_nonfinite=True
        )
        optimizer.step()
        scheduler.step()
        trace["steps_completed"] = int(step_index + 1)

    optimizer.zero_grad(set_to_none=True)
    model.eval()
    with torch.no_grad():
        roughness, f0, spec_scale = model._signature()
        history = trace["history"]
        trace["final"] = {
            "loss": float(history[-1]["loss"]) if history else None,
            "roughness": {
                "paint": float(roughness[0].detach().cpu().item()),
                "glass": float(roughness[1].detach().cpu().item()),
            },
            "fresnel_f0": {
                "paint": float(f0[0].detach().cpu().item()),
                "glass": float(f0[1].detach().cpu().item()),
            },
            "specular_scale": {
                "paint": float(spec_scale[0].detach().cpu().item()),
                "glass": float(spec_scale[1].detach().cpu().item()),
            },
            "body_rgb_mean": (body_all.detach() * exposure).mean(dim=0).cpu().tolist(),
            "valid_observation_fraction": float(num_valid) / float(n_points * n_views),
        }
        trace["summary"] = _summary(
            model, targets, point_valid, dirs_valid, num_valid, generator, device
        )
    return model, trace


__all__ = ["FactorModel", "fit"]
