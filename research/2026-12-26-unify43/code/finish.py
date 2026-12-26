#!/usr/bin/env python3
"""Finish the paint lookup from the previous round's learned BRDF checkpoints.

Usage:
    python finish.py PREV_CODE PREV_OUT OUTPUT.npz

PREV_CODE contains invert.py from the prior capture round.  PREV_OUT contains
verified-<material>/weights.pt for the four saved paint models.  Only the
primary paint's GGX parameters and neural log-gain residual are evaluated.
Recovered lamp/intensity factors and the separately refitted GGX-only ablation
are deliberately not applied.

The output is a diagnostic material lookup learned from those four earlier
models, not a measurement of the vehicle in this round's photographs:

    mu       float32 (96,)        cos(theta_o), linearly spaced 0.05 .. 1.0
    neural   float32 (4, 96, 3)   paint GGX * exp(neural residual), RGB
    physical float32 (4, 96, 3)   the same paint GGX with residual switched off

Material order is blue-metallic-paint, silver-metallic-paint, chrome-steel,
neoprene-rubber.

Integration is deterministic.  The specular lobe is integrated with a
stratified GGX half-vector quadrature: the half-vector CDF puts most samples
exactly where the narrow chrome lobe lives, while its solid-angle Jacobian is
used explicitly.  The smooth diffuse/residual contribution uses a uniform
cosine-weighted hemisphere grid.  Thus a fixed uniform grid in the outgoing
hemisphere cannot silently skip the chrome peak.  The returned value is

    rho(mu) = integral_{upper hemisphere} f(wi, wo(mu)) cos(theta_i) d omega_i

with wo in the x-z plane.  Since both learned models are isotropic and
reciprocal, the azimuth of wo is immaterial.
"""

from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import sys
import time
from pathlib import Path

import numpy as np
import torch


MATERIALS = (
    ("blue-metallic-paint", "blue"),
    ("silver-metallic-paint", "silver"),
    ("chrome-steel", "chrome"),
    ("neoprene-rubber", "rubber"),
)
N_MU = 96
MU_MIN = 0.05
MU_MAX = 1.0
FULL_GRID = 192
CHECK_GRID = 128
CHUNK = 32768


def _load_invert(prev_code: Path):
    """Load exactly the prior-round invert.py without importing other code."""
    path = Path(prev_code).resolve() / "invert.py"
    if not path.is_file():
        raise FileNotFoundError(f"missing prior-round module: {path}")
    spec = importlib.util.spec_from_file_location("capture37_invert_finish", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _verified_root(prev_out: Path) -> Path:
    """Accept either .../out or its parent as PREV_OUT."""
    root = Path(prev_out).expanduser()
    probe = root / f"verified-{MATERIALS[0][0]}" / "weights.pt"
    if probe.is_file():
        return root
    probe = root / "out" / f"verified-{MATERIALS[0][0]}" / "weights.pt"
    if probe.is_file():
        return root / "out"
    raise FileNotFoundError(
        f"no verified paint checkpoints below {root} or {root / 'out'}"
    )


def _load_one(prev_out: Path, material: str, invert):
    path = prev_out / f"verified-{material}" / "weights.pt"
    if not path.is_file():
        raise FileNotFoundError(f"missing checkpoint: {path}")
    state = torch.load(path, map_location="cpu", weights_only=True)
    if state.get("schema") != "capture37-neural-inverse-rendering-weights-v1":
        raise ValueError(f"unexpected weight schema in {path}")
    names = list(state.get("feature_names", []))
    if names != list(invert.FEATURE_NAMES):
        raise ValueError(f"feature order mismatch in {path}")

    branch = state["shared"]["primary_neural_model"]
    if branch.get("residual_state_dict") is None:
        raise ValueError(f"no primary neural residual in {path}")
    paint = invert.PaintGGX([0.1, 0.1, 0.1])
    paint.load_state_dict(branch["paint_state_dict"], strict=True)
    paint.eval()
    residual = invert.ResidualMLP(invert.N_FEATURES)
    residual.load_state_dict(branch["residual_state_dict"], strict=True)
    residual.eval()

    mean = state["feature_mean_train"].to(dtype=torch.float32).reshape(-1)
    std = state["feature_std_train"].to(dtype=torch.float32).reshape(-1)
    if mean.numel() != invert.N_FEATURES or std.numel() != invert.N_FEATURES:
        raise ValueError(f"feature normalizer shape mismatch in {path}")
    if not torch.isfinite(mean).all() or not torch.isfinite(std).all():
        raise ValueError(f"non-finite feature normalizer in {path}")
    if bool((std <= 0).any()):
        raise ValueError(f"non-positive feature std in {path}")

    with torch.no_grad():
        pars = {
            key: value.detach().clone()
            for key, value in paint.material_parameters().items()
        }
        alpha = pars["roughness"].square()
        a2 = alpha.square()
        base = pars["base_color_rgb"]
        metallic = pars["metallic"]
        f0 = metallic * base + (1.0 - metallic) * pars["dielectric_f0"]
        diffuse = (1.0 - metallic) * base

    return {
        "name": material,
        "path": path,
        "paint": paint,
        "residual": residual,
        "mean": mean,
        "std": std,
        "a2": float(a2.item()),
        "f0": f0.float(),
        "diffuse": diffuse.float(),
        "roughness": float(pars["roughness"].item()),
        "metallic": float(metallic.item()),
        "base": base.float(),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest()[:16],
    }


def _make_quadrature(a2: float, n: int):
    """Build deterministic GGX half-vector and cosine-hemisphere grids.

    The h grid is uniform in the GGX D(h) cos(theta_h) CDF, not uniform in
    solid angle.  This is the peak-aware numerical quadrature used for the
    directional-hemispherical integral; it avoids missing a narrow GGX lobe.
    """
    u = (torch.arange(n, dtype=torch.float32) + 0.5) / float(n)
    u1, u2 = torch.meshgrid(u, u, indexing="ij")
    u1 = u1.reshape(-1)
    u2 = u2.reshape(-1)

    # Inverse CDF of GGX D(h) cos(theta_h) for alpha = roughness^2.
    a2_t = torch.tensor(float(a2), dtype=torch.float32)
    ch = torch.sqrt((1.0 - u1) / (1.0 + (a2_t - 1.0) * u1))
    ch = ch.clamp(1e-12, 1.0)
    sh = torch.sqrt((1.0 - ch * ch).clamp_min(0.0))
    phi = 2.0 * math.pi * u2
    h = torch.stack((sh * torch.cos(phi), sh * torch.sin(phi), ch), dim=1)
    h = h / h.norm(dim=1, keepdim=True).clamp_min(1e-12)

    # Cosine-weighted hemisphere: cos(theta_i)^2 = u1, pdf = cos(theta_i)/pi.
    ci = torch.sqrt(u1.clamp(0.0, 1.0))
    si = torch.sqrt((1.0 - ci * ci).clamp_min(0.0))
    wi_cos = torch.stack((si * torch.cos(phi), si * torch.sin(phi), ci), dim=1)
    return h, ch.reshape(-1), wi_cos


def _log_gain(invert, model, wi, wo):
    wi_np = np.asarray(wi.detach().cpu(), dtype=np.float32)
    wo_np = np.asarray(wo.detach().cpu(), dtype=np.float32)
    features = torch.from_numpy(invert.reciprocal_features(wi_np, wo_np))
    return model["residual"]((features - model["mean"]) / model["std"])


def _directional_one(model, invert, h, ch, wi_cos, mu: float):
    """Return (neural, physical) RGB hemispherical reflectance for one mu."""
    n = h.shape[0]
    co = float(mu)
    so = math.sqrt(max(0.0, 1.0 - co * co))
    wo = torch.tensor([so, 0.0, co], dtype=torch.float32)
    wo = wo / wo.norm().clamp_min(1e-12)
    a2 = float(model["a2"])
    a2_t = torch.tensor(a2, dtype=torch.float32)

    with torch.no_grad():
        woh = h @ wo
        wi = 2.0 * woh[:, None] * h - wo[None, :]
        valid = (woh > 0.0) & (wi[:, 2] > 0.0)

        # GGX specular integral weight after cancelling D(h) against its
        # importance-sampling density D(h) cos(theta_h), including the
        # d omega_i / d omega_h Jacobian 4 (wo . h) and f_spec's 1/4.
        ci = wi[:, 2].clamp_min(0.0)
        gi = 2.0 / (
            ci + torch.sqrt(a2_t + (1.0 - a2_t) * ci.square()).clamp_min(1e-12)
        )
        go = 2.0 / (
            co + math.sqrt(a2 + (1.0 - a2) * co * co)
        )
        fresnel = model["f0"][None, :] + (
            1.0 - model["f0"][None, :]
        ) * (1.0 - woh.clamp(0.0, 1.0)).pow(5).unsqueeze(1)
        weight = (
            fresnel
            * (gi * go)[:, None]
            * ci[:, None]
            * woh[:, None]
            / ch[:, None]
        )
        weight = torch.where(valid[:, None], weight, torch.zeros_like(weight))
        phys_spec = weight.double().sum(dim=0) / float(n)

        neural_spec = torch.zeros(3, dtype=torch.float64)
        max_abs_log_gain = 0.0
        # Evaluate residual only at physically valid hemisphere directions.
        if bool(valid.any()):
            wi_v = wi[valid]
            wo_v = wo[None, :].expand(wi_v.shape[0], -1)
            lg_spec = _log_gain(invert, model, wi_v, wo_v)
            max_abs_log_gain = max(
                max_abs_log_gain, float(lg_spec.abs().max().item())
            )
            neural_spec = (
                weight[valid].double() * torch.exp(lg_spec.double())
            ).sum(dim=0) / float(n)

        # Cosine-weighted hemisphere integral of the diffuse part times the
        # same residual.  The cosine pdf cancels the geometry factor exactly.
        wo_cos = wo[None, :].expand(wi_cos.shape[0], -1)
        lg_cos = _log_gain(invert, model, wi_cos, wo_cos)
        max_abs_log_gain = max(
            max_abs_log_gain, float(lg_cos.abs().max().item())
        )
        diffuse_integral = model["diffuse"].double() * torch.exp(
            lg_cos.double()
        ).mean(dim=0)
        neural = neural_spec + diffuse_integral
        physical = phys_spec + model["diffuse"].double()
        return (
            neural.numpy(),
            physical.numpy(),
            max_abs_log_gain,
        )


def _table(model, invert, mu_np, n):
    h, ch, wi_cos = _make_quadrature(model["a2"], n)
    neural = np.empty((N_MU, 3), dtype=np.float64)
    physical = np.empty((N_MU, 3), dtype=np.float64)
    max_lg = 0.0
    for j, mu in enumerate(mu_np):
        neural[j], physical[j], lg = _directional_one(
            model, invert, h, ch, wi_cos, float(mu)
        )
        max_lg = max(max_lg, lg)
    return neural, physical, max_lg


def _fmt_rgb(values):
    return "[" + ", ".join(f"{float(v):.6f}" for v in values) + "]"


def _report(models, tables, mu_np, coarse, elapsed):
    print("\nDirectional-hemispherical reflectance LUT (linear RGB)")
    print(f"mu: {mu_np[0]:.3f} .. {mu_np[-1]:.3f}, {mu_np.size} points")
    print("neural = primary GGX * exp(learned log gain); physical = same GGX only")
    print("No recovered lamp multiplier and no refitted ablation is applied.")
    print("These are learned comparison materials from the previous round,")
    print("not measurements of the car in the current scene.\n")

    max_lg_all = 0.0
    converged_lg = 0.0
    warnings = []
    for model, (neural, physical, max_lg) in zip(models, tables):
        key = model["name"]
        max_lg_all = max(max_lg_all, max_lg)
        coarse_neural, coarse_physical, coarse_lg = coarse[key]
        converged_lg = max(converged_lg, coarse_lg)
        d_neural = float(np.max(np.abs(neural - coarse_neural)))
        d_physical = float(np.max(np.abs(physical - coarse_physical)))
        scale_n = float(np.max(np.abs(neural)))
        scale_p = float(np.max(np.abs(physical)))
        ratio = neural / physical
        over_one = int(np.count_nonzero(neural > 1.0))
        print(
            f"{key:28s} rough={model['roughness']:.5f} "
            f"metallic={model['metallic']:.5f} sha256={model['sha256']}"
        )
        print(
            "  physical range "
            f"[{physical.min():.6f}, {physical.max():.6f}]  "
            "neural range "
            f"[{neural.min():.6f}, {neural.max():.6f}]"
        )
        print(
            f"  neural/physical ratio [{ratio.min():.4f}, {ratio.max():.4f}]  "
            f"neural>1 entries={over_one}/{neural.size}  "
            f"max|log_gain|={max_lg:.5f}"
        )
        print(
            f"  grid {CHECK_GRID}^2 vs {FULL_GRID}^2: "
            f"max|d physical|={d_physical:.3e} "
            f"({d_physical / max(scale_p, 1e-12):.2e} of max), "
            f"max|d neural|={d_neural:.3e} "
            f"({d_neural / max(scale_n, 1e-12):.2e} of max)"
        )
        for probe in (0.05, 0.25, 0.50, 0.75, 1.0):
            idx = int(np.argmin(np.abs(mu_np - probe)))
            print(
                f"  mu={mu_np[idx]:.3f} physical={_fmt_rgb(physical[idx])} "
                f"neural={_fmt_rgb(neural[idx])}"
            )
        if over_one:
            warnings.append(f"{key}: {over_one} neural entries exceed 1")
        if max_lg > 1.98:
            warnings.append(f"{key}: residual near its log-gain bound")
        if d_neural / max(scale_n, 1e-12) > 1e-2:
            warnings.append(f"{key}: neural quadrature convergence > 1%")
    print(
        f"\nmax sampled |log gain|={max_lg_all:.5f} "
        f"(fine); {converged_lg:.5f} (coarse)"
    )
    if warnings:
        print("Diagnostic flags: " + "; ".join(warnings))
    else:
        print("Diagnostic flags: none (finite positive LUT; quadrature stable)")
    print(f"quadrature: GGX half-vector CDF + cosine hemisphere, "
          f"{FULL_GRID}^2 x 2 samples per mu/material")
    print(f"elapsed: {elapsed:.2f} s (torch CPU threads={torch.get_num_threads()})")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Recover paint hemispherical-directional reflectance LUT."
    )
    parser.add_argument("prev_code", type=Path)
    parser.add_argument("prev_out", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args(argv)

    started = time.perf_counter()
    torch.set_num_threads(1)
    try:
        torch.set_num_interop_threads(1)
    except RuntimeError:
        pass
    np.seterr(over="raise", invalid="raise", divide="raise")

    invert = _load_invert(args.prev_code)
    root = _verified_root(args.prev_out)
    models = [
        _load_one(root, material, invert)
        for material, _short in MATERIALS
    ]
    mu_np = np.linspace(MU_MIN, MU_MAX, N_MU, dtype=np.float64)

    fine = []
    coarse = {}
    for model, (_material, short) in zip(models, MATERIALS):
        neural, physical, max_lg = _table(model, invert, mu_np, FULL_GRID)
        fine.append((neural, physical, max_lg))
        cn, cp, clg = _table(model, invert, mu_np, CHECK_GRID)
        coarse[model["name"]] = (cn, cp, clg)
        print(
            f"integrated {short}: mu={N_MU}, grid={FULL_GRID} + check={CHECK_GRID}, "
            f"max|log_gain|={max_lg:.4f}",
            flush=True,
        )

    neural = np.stack([item[0] for item in fine]).astype(np.float32)
    physical = np.stack([item[1] for item in fine]).astype(np.float32)
    mu_out = mu_np.astype(np.float32)
    if mu_out.shape != (96,) or neural.shape != (4, 96, 3):
        raise AssertionError("unexpected LUT shape")
    if not np.isfinite(mu_out).all():
        raise AssertionError("non-finite mu")
    if not np.isfinite(neural).all() or not np.isfinite(physical).all():
        raise AssertionError("non-finite reflectance")
    if np.any(neural < 0.0) or np.any(physical < 0.0):
        raise AssertionError("negative reflectance")
    if not np.array_equal(mu_out, np.linspace(0.05, 1.0, 96, dtype=np.float32)):
        raise AssertionError("mu grid mismatch")

    args.output = Path(args.output)
    if args.output.parent:
        args.output.parent.mkdir(parents=True, exist_ok=True)
    np.savez_compressed(
        args.output,
        mu=mu_out,
        neural=neural,
        physical=physical,
    )
    elapsed = time.perf_counter() - started
    _report(models, [(a, b, c) for a, b, c in fine], mu_out, coarse, elapsed)
    print(f"wrote {args.output} ({args.output.stat().st_size} bytes)")
    print(json.dumps({
        "mu_shape": list(mu_out.shape),
        "neural_shape": list(neural.shape),
        "physical_shape": list(physical.shape),
    }))
    return 0


if __name__ == "__main__":
    sys.exit(main())
