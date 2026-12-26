"""Polarimetric specular lookup for ``thetaphi`` full-Stokes environment maps.

Conventions
-----------
Coordinates are camera-space, with +x right, +y down, +z forward, so world up
is -y.  A direction ``d`` is mapped to the equal-angle lat-long map by::

    phi   = atan2(d_x, d_z)
    theta = acos(-d_y)                 # 0 at the top row (world up)
    u     = (phi / (2*pi) + 0.5) * W - 0.5
    v     = theta / pi * H - 0.5

Bilinear interpolation uses texel-center coordinates, wraps u periodically
(including across the phi = +/-pi seam), and clamps v to the first/last row.

At direction ``d`` the local tangent basis is
``e_theta`` (increasing theta) and ``e_phi`` (increasing phi), with
``e_theta x e_phi = -d = k``, where ``k`` is the propagation direction of the
incident light.  Linear polarization in the environment is defined as::

    S1 = I(e_theta) - I(e_phi)
    S2 = I((e_theta + e_phi)/sqrt(2)) - I((e_theta - e_phi)/sqrt(2))
    S3 = I_RCP - I_LCP

``S3`` is not used: for a non-absorbing single interface it changes only the
circularly polarized part after reflection, not the reflected intensity.

For a surface with normal ``n`` and pixel-to-camera direction ``view``, the
mirrored lookup direction is ``d = 2 (n . view) n - view``.  The local
s/p basis uses ``e_s = normalize(k x n)`` and ``e_p = k x e_s`` (right-handed
``e_s, e_p, k``).  Expressing the incoming linear Stokes in this basis gives
``S1_plane = (I_s - I_p) = S1 cos(2 psi) + S2 sin(2 psi)``, where ``cos psi``
and ``sin psi`` are the projections of ``e_s`` on ``e_theta`` and ``e_phi``.
The returned intensities are

    rgb_unpolarized = 0.5 (R_s + R_p) S0
    rgb_stokes      = 0.5 (R_s + R_p) S0 + 0.5 (R_s - R_p) S1_plane

with the standard Fresnel coefficients for relative index ``ior``.  Total
internal reflection (only possible for ior < 1) is handled as R_s = R_p = 1.

Normal and view are assumed to be unit vectors but are re-normalized for
numerical safety.  Near normal incidence the incidence plane is undefined;
``e_s`` is then taken from a deterministic perpendicular fallback, which is
harmless because R_s - R_p vanishes there.  Normals facing away from the view
are flipped for the reflection/Fresnel calculation.

The polarization environment data is unrelated to the main vehicle; it is
used for method validation only.
"""

from __future__ import annotations

import math

import torch
import torch.nn.functional as F

__all__ = ["reflect_map"]

_EPS = 1e-12
_NORMAL_EPS = 1e-7


def _sample_thetaphi(env: torch.Tensor, direction: torch.Tensor) -> torch.Tensor:
    """Bilinear lookup with periodic azimuth and clamped polar rows."""
    h, w = int(env.shape[0]), int(env.shape[1])
    dx, dy, dz = direction.unbind(dim=-1)

    phi = torch.atan2(dx, dz)
    # atan2(sin(theta), cos(theta)) stays accurate at the poles.
    theta = torch.atan2(torch.sqrt(dx * dx + dz * dz), -dy)
    u = (phi * (0.5 / math.pi) + 0.5) * w - 0.5
    v = theta * (1.0 / math.pi) * h - 0.5

    x0 = torch.floor(u)
    y0 = torch.floor(v)
    tx = (u - x0).unsqueeze(-1).unsqueeze(-1)
    ty = (v - y0).unsqueeze(-1).unsqueeze(-1)

    x0i = torch.remainder(x0.to(torch.long), w)
    x1i = torch.remainder(x0.to(torch.long) + 1, w)
    y0i = torch.clamp(y0.to(torch.long), 0, h - 1)
    y1i = torch.clamp(y0.to(torch.long) + 1, 0, h - 1)

    flat = env.reshape(h * w, env.shape[2], env.shape[3])
    c00 = flat[y0i * w + x0i]
    c01 = flat[y0i * w + x1i]
    c10 = flat[y1i * w + x0i]
    c11 = flat[y1i * w + x1i]

    top = c00 + tx * (c01 - c00)
    bottom = c10 + tx * (c11 - c10)
    return top + ty * (bottom - top)


def _fresnel_powers(cos_i: torch.Tensor, ior: float):
    """Return (R_s, R_p) Fresnel power reflectances."""
    eta = float(ior)
    if not math.isfinite(eta) or eta <= 0.0:
        raise ValueError("ior must be a positive finite number")

    sin2_i = torch.clamp(1.0 - cos_i * cos_i, min=0.0)
    sin2_t = sin2_i / (eta * eta)
    total_internal = sin2_t > 1.0
    cos_t = torch.sqrt(torch.clamp(1.0 - sin2_t, min=0.0))

    rs = (cos_i - eta * cos_t) / (cos_i + eta * cos_t).clamp_min(_EPS)
    rp = (eta * cos_i - cos_t) / (eta * cos_i + cos_t).clamp_min(_EPS)
    rs = torch.where(total_internal, torch.ones_like(rs), rs * rs)
    rp = torch.where(total_internal, torch.ones_like(rp), rp * rp)
    return rs, rp


def reflect_map(env, normal, view, ior=1.52):
    """Evaluate polarized and unpolarized mirror reflection from an env map.

    Args:
        env: float32 ``[H, W, 3, 4]`` linear full-Stokes RGB thetaphi map.
        normal: ``[N, 3]`` camera-space unit surface normals.
        view: ``[N, 3]`` camera-space unit directions from pixel to camera.
        ior: relative refractive index of the reflecting medium (default 1.52).

    Returns:
        ``(rgb_unpolarized, rgb_stokes)``, each ``[N, 3]`` linear RGB.
    """
    if env.ndim != 4 or env.shape[2] != 3 or env.shape[3] != 4:
        raise ValueError("env must have shape [H, W, 3, 4]")
    if normal.ndim != 2 or normal.shape[-1] != 3:
        raise ValueError("normal must have shape [N, 3]")
    if view.ndim != 2 or view.shape[-1] != 3:
        raise ValueError("view must have shape [N, 3]")
    if normal.shape[0] != view.shape[0]:
        raise ValueError("normal and view must have the same number of rows")

    n = F.normalize(normal.to(dtype=env.dtype), dim=-1, eps=_EPS)
    v = F.normalize(view.to(dtype=env.dtype), dim=-1, eps=_EPS)

    n_dot_v = (n * v).sum(dim=-1, keepdim=True)
    n = torch.where(n_dot_v < 0.0, -n, n)
    cos_i = torch.clamp((n * v).sum(dim=-1), 0.0, 1.0)

    # Mirror direction pointing from the surface back into the environment.
    d = 2.0 * cos_i.unsqueeze(-1) * n - v
    d = d / d.norm(dim=-1, keepdim=True).clamp_min(_EPS)

    stokes = _sample_thetaphi(env, d)
    s0 = stokes[..., 0]
    s1 = stokes[..., 1]
    s2 = stokes[..., 2]

    rs, rp = _fresnel_powers(cos_i, ior)
    r_avg = 0.5 * (rs + rp)
    rgb_unpolarized = r_avg.unsqueeze(-1) * s0

    # Incident propagation direction and the s-polarized transverse axis.
    k = -d
    c = torch.cross(k, n, dim=-1)
    c_norm = c.norm(dim=-1, keepdim=True)

    ones = torch.ones_like(k)
    zeros = torch.zeros_like(k)
    ref_x = torch.stack((ones[..., 0], zeros[..., 0], zeros[..., 0]), dim=-1)
    ref_y = torch.stack((zeros[..., 0], ones[..., 0], zeros[..., 0]), dim=-1)
    fb_x = torch.cross(k, ref_x, dim=-1)
    fb_y = torch.cross(k, ref_y, dim=-1)
    fb_norm_x = fb_x.norm(dim=-1, keepdim=True)
    fb_norm_y = fb_y.norm(dim=-1, keepdim=True)
    fb = torch.where(fb_norm_x >= fb_norm_y, fb_x, fb_y)
    fb = fb / fb.norm(dim=-1, keepdim=True).clamp_min(_EPS)

    e_s = torch.where(
        c_norm > _NORMAL_EPS,
        c / c_norm.clamp_min(_EPS),
        fb,
    )

    # Local thetaphi tangent frame of the sampled incoming direction d.
    phi = torch.atan2(d[..., 0], d[..., 2])
    sin_t = torch.sqrt(d[..., 0] * d[..., 0] + d[..., 2] * d[..., 2])
    cos_t = -d[..., 1]
    e_theta = torch.stack(
        (cos_t * torch.sin(phi), sin_t, cos_t * torch.cos(phi)), dim=-1
    )
    e_phi = torch.stack(
        (torch.cos(phi), torch.zeros_like(phi), -torch.sin(phi)), dim=-1
    )

    cos_psi = (e_s * e_theta).sum(dim=-1)
    sin_psi = (e_s * e_phi).sum(dim=-1)
    cos_2psi = (cos_psi * cos_psi - sin_psi * sin_psi).unsqueeze(-1)
    sin_2psi = (2.0 * cos_psi * sin_psi).unsqueeze(-1)
    s1_plane = s1 * cos_2psi + s2 * sin_2psi

    rgb_stokes = (
        r_avg.unsqueeze(-1) * s0
        + 0.5 * (rs - rp).unsqueeze(-1) * s1_plane
    )
    return rgb_unpolarized, rgb_stokes
