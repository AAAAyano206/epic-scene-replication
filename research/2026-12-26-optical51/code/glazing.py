"""Plane-parallel glazing: two-interface refraction, Fresnel and absorption.

``slab`` traces N rays through a single flat glass slab with parallel faces.
The entry face passes through ``origin`` with normal ``normal``; all lengths
are metres.  For every ray the function returns

    origin     exit point of the directly transmitted ray (metres)
    direction  exit direction (unit vector, parallel to the incident ray)
    R          total RGB reflectance of the slab (all internal reflections)
    T          total RGB transmittance of the slab (all internal reflections)
    internal   unit ray direction inside the glass

Model
-----
* Entry and exit use Snell's law with the same refractive index ``ior``
  (air n = 1 on both sides); the emergent ray is parallel to the incident ray.
* Fresnel reflectance is evaluated for s and p polarisation separately and
  the slab response is averaged with equal weights (unpolarised light).
* Internal reflections are summed as a geometric series per polarisation;
  every leg inside the glass receives Beer-Lambert attenuation
  ``exp(-absorption * path_length)`` with absorption in inverse metres.
* ``origin``/``direction`` describe the directly transmitted (shortest)
  path.  The energy carried by later internal reflections is folded into
  R and T, not split into extra rays.

Arrays may also hold a single ray as a 3-vector; it is treated as N = 1.
``thickness``, ``ior`` and ``absorption`` may be scalars or per-ray arrays.
"""

from __future__ import annotations

import numpy as np

__all__ = ["slab"]

_EPS = 1e-12


def _rays(value, name: str) -> np.ndarray:
    """Return a finite float64 copy with shape (N, 3)."""
    arr = np.asarray(value, dtype=np.float64)
    if arr.ndim == 1:
        arr = arr[None, :]
    if arr.ndim != 2 or arr.shape[1] != 3:
        raise ValueError(f"{name} must have shape (N, 3)")
    if not np.isfinite(arr).all():
        raise ValueError(f"{name} must contain finite values")
    return arr.copy()


def _per_ray(value, n: int, name: str, *, lower: float | None = None) -> np.ndarray:
    """Broadcast a scalar or length-N parameter to shape (N,)."""
    arr = np.asarray(value, dtype=np.float64)
    if arr.ndim == 0:
        arr = np.full(n, float(arr))
    elif arr.ndim == 1 and arr.shape[0] == n:
        arr = arr.astype(np.float64, copy=True)
    else:
        raise ValueError(f"{name} must be a scalar or a length-{n} vector")
    if not np.isfinite(arr).all():
        raise ValueError(f"{name} must contain finite values")
    if lower is not None and not (arr >= lower).all():
        raise ValueError(f"{name} must be >= {lower}")
    return arr


def _absorption(value, n: int) -> np.ndarray:
    """Return absorption coefficients with shape (N, 3)."""
    arr = np.asarray(value, dtype=np.float64)
    if arr.ndim == 0:
        arr = np.full((1, 3), float(arr))
    elif arr.ndim == 1:
        if arr.shape[0] == 1:
            arr = np.repeat(arr, 3)[None, :]
        elif arr.shape[0] == 3:
            arr = arr[None, :]
        else:
            raise ValueError("absorption must be a scalar, a 3-vector or (N, 3)")
    elif arr.ndim == 2 and arr.shape[1] == 3 and arr.shape[0] in (1, n):
        arr = np.broadcast_to(arr, (n, 3)).copy()
    else:
        raise ValueError("absorption must be a scalar, a 3-vector or (N, 3)")
    arr = np.broadcast_to(arr, (n, 3)).astype(np.float64, copy=False)
    if not np.isfinite(arr).all():
        raise ValueError("absorption must contain finite values")
    if not (arr >= 0.0).all():
        raise ValueError("absorption must be non-negative")
    return arr


def _fresnel_unpolarised(cos_i: np.ndarray, cos_t: np.ndarray,
                         ior: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Fresnel power reflectance for s and p polarisation (air -> medium)."""
    rs = np.zeros_like(cos_i)
    rp = np.zeros_like(cos_i)
    glass = ior > 1.0
    if glass.any():
        ci = cos_i[glass]
        ct = cos_t[glass]
        n = ior[glass]
        # r_s = (n1 cos_i - n2 cos_t) / (n1 cos_i + n2 cos_t), n1 = 1
        a = (ci - n * ct) / (ci + n * ct)
        # r_p = (n2 cos_i - n1 cos_t) / (n2 cos_i + n1 cos_t), n1 = 1
        b = (n * ci - ct) / (n * ci + ct)
        rs[glass] = a * a
        rp[glass] = b * b
    return rs, rp


def _series(reflect: np.ndarray, atten: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Total R/T for one polarisation: incoherent sum of internal echoes.

    reflect: (N, 1) interface power reflectance
    atten:   (N, 3) single-pass Beer-Lambert transmittance
    """
    one_minus_r = 1.0 - reflect
    a2 = atten * atten
    g = reflect * reflect * a2
    inv = 1.0 / (1.0 - g)
    transmitted = one_minus_r * one_minus_r * atten * inv
    reflected = reflect + one_minus_r * one_minus_r * reflect * a2 * inv
    return reflected, transmitted


def slab(origin, direction, normal, thickness=0.005, ior=1.52,
         absorption=(16.0, 8.0, 11.0)):
    """Trace rays through a plane-parallel absorbing glass slab.

    Parameters
    ----------
    origin, direction, normal : array_like, shape (N, 3)
        Entry points (the entry face is the plane through ``origin`` with
        ``normal``), incident ray directions and face normals.  Lengths are
        in metres.  Directions need not be normalised; normals may point to
        either side and are flipped per ray to face the incident ray.
    thickness : float or (N,), default 0.005
        Slab thickness in metres.
    ior : float or (N,), default 1.52
        Refractive index of the slab relative to air (must be >= 1).
    absorption : float, (3,) or (N, 3), default (16., 8., 11.)
        RGB Beer-Lambert absorption coefficient in 1/m (natural exponent).

    Returns
    -------
    dict with arrays of shape (N, 3), dtype float64

    ``origin``
        exit point of the directly transmitted ray on the far face.
    ``direction``
        unit exit direction; equal to the unit incident direction because a
        parallel slab restores the external ray angle.
    ``R``, ``T``
        total RGB reflectance and transmittance including every order of
        internal reflection.  ``R + T <= 1``; equality holds without
        absorption.
    ``internal``
        unit direction of the refracted ray travelling inside the glass.
    """
    entry = _rays(origin, "origin")
    ray = _rays(direction, "direction")
    face = _rays(normal, "normal")
    n = entry.shape[0]

    ray_norm = np.linalg.norm(ray, axis=1)
    face_norm = np.linalg.norm(face, axis=1)
    if (ray_norm <= _EPS).any():
        raise ValueError("direction must have non-zero length")
    if (face_norm <= _EPS).any():
        raise ValueError("normal must have non-zero length")
    ray = ray / ray_norm[:, None]
    face = face / face_norm[:, None]

    thick = _per_ray(thickness, n, "thickness", lower=0.0)
    ior_arr = _per_ray(ior, n, "ior", lower=1.0)
    k = _absorption(absorption, n)

    # Flip each normal so that it faces the incident side: n . d < 0.
    facing = np.einsum("ij,ij->i", ray, face)
    face = np.where((facing > 0.0)[:, None], -face, face)
    cos_i = np.clip(-np.einsum("ij,ij->i", ray, face), 0.0, 1.0)

    # Snell's law at the first interface.  cos_t is the positive cosine of
    # the refracted angle in the denser medium; ior >= 1 avoids TIR here.
    eta = 1.0 / ior_arr
    sin2_i = np.maximum(1.0 - cos_i * cos_i, 0.0)
    cos_t = np.sqrt(np.maximum(1.0 - sin2_i * eta * eta, 0.0))

    internal = (eta[:, None] * ray
                + (eta * cos_i - cos_t)[:, None] * face)
    int_len = np.linalg.norm(internal, axis=1)
    good_int = int_len > _EPS
    internal[good_int] /= int_len[good_int, None]

    # A zero-thickness sheet is treated as absent; a ray grazing an ior == 1
    # sheet never enters it.  Both cases are identity paths.
    degenerate = ((thick <= 0.0) | (cos_t <= _EPS)
                  | ((cos_i <= _EPS) & (ior_arr <= 1.0)))
    identity = degenerate | ~good_int
    internal[identity] = ray[identity]

    path = np.where(identity, 0.0, thick / np.maximum(cos_t, _EPS))
    atten = np.exp(-k * path[:, None])

    rs, rp = _fresnel_unpolarised(cos_i, cos_t, ior_arr)
    rs = rs[:, None]
    rp = rp[:, None]

    r_s, t_s = _series(rs, atten)
    r_p, t_p = _series(rp, atten)
    reflectance = 0.5 * (r_s + r_p)
    transmittance = 0.5 * (t_s + t_p)

    # No interface for a zero-thickness sheet: fully transmit.
    reflectance = np.where(identity[:, None], 0.0, reflectance)
    transmittance = np.where(identity[:, None], 1.0, transmittance)

    exit_point = entry + internal * path[:, None]
    exit_dir = ray.copy()

    return {
        "origin": exit_point,
        "direction": exit_dir,
        "R": reflectance,
        "T": transmittance,
        "internal": internal,
    }


def _selftest() -> None:
    """Numerical checks: Snell, geometry, Fresnel series and energy."""
    rng = np.random.default_rng(51)
    n_rays = 256

    # Mixed oblique rays covering both normal orientations.
    direction = rng.normal(size=(n_rays, 3))
    direction /= np.linalg.norm(direction, axis=1, keepdims=True)
    normal = rng.normal(size=(n_rays, 3))
    normal /= np.linalg.norm(normal, axis=1, keepdims=True)
    # Keep away from the grazing singularity for well-conditioned checks.
    dot = np.abs(np.einsum("ij,ij->i", direction, normal))
    grazing = dot < 1e-3
    direction[grazing] = normal[grazing] * 0.5 + 0.3
    direction /= np.linalg.norm(direction, axis=1, keepdims=True)
    origin = rng.normal(size=(n_rays, 3))
    thickness = 0.005
    ior = 1.52
    absorption = (16.0, 8.0, 11.0)

    out = slab(origin, direction, normal, thickness, ior, absorption)
    assert set(out) == {"origin", "direction", "R", "T", "internal"}
    for key in ("origin", "direction", "R", "T", "internal"):
        assert out[key].shape == (n_rays, 3), key
        assert out[key].dtype == np.float64
        assert np.isfinite(out[key]).all(), key
    assert (out["R"] >= 0).all() and (out["R"] <= 1).all()
    assert (out["T"] >= 0).all() and (out["T"] <= 1).all()
    assert (out["R"] + out["T"] <= 1.0 + 1e-12).all()
    # Absorbing glass strictly loses energy for every ray.
    assert (out["R"] + out["T"] < 1.0).all()

    # Unit lengths.
    assert np.allclose(np.linalg.norm(out["direction"], axis=1), 1.0)
    assert np.allclose(np.linalg.norm(out["internal"], axis=1), 1.0)

    # A parallel slab restores the incident direction.
    assert np.allclose(out["direction"], direction, atol=1e-12)

    # Snell's law: sin(theta_inside) = sin(theta_air) / ior.
    face = np.where((np.einsum("ij,ij->i", direction, normal) > 0)[:, None],
                    -normal, normal)
    cos_i = -np.einsum("ij,ij->i", direction, face)
    sin_t = np.sqrt(np.maximum(1.0 - np.einsum("ij,ij->i", out["internal"], face) ** 2, 0.0))
    assert np.allclose(sin_t, np.sqrt(np.maximum(1.0 - cos_i * cos_i, 0.0)) / ior,
                       atol=1e-12)

    # Exit geometry: the shift equals internal * thickness / cos(theta_t).
    shift = out["origin"] - origin
    cos_t = -np.einsum("ij,ij->i", out["internal"], face)
    assert np.allclose(shift, out["internal"] * (thickness / cos_t)[:, None],
                       atol=1e-12)
    assert np.allclose(np.linalg.norm(shift, axis=1), thickness / cos_t, atol=1e-12)

    # Flipping all normals leaves the slab response unchanged.
    flipped = slab(origin, direction, -normal, thickness, ior, absorption)
    for key in out:
        assert np.allclose(out[key], flipped[key], atol=1e-12), key

    # Normal incidence closed form, energy conservation without absorption.
    d = np.array([[0.0, 0.0, -1.0]])
    nrm = np.array([[0.0, 0.0, 1.0]])
    o = np.zeros((1, 3))
    res = slab(o, d, nrm, thickness=0.005, ior=1.52, absorption=0.0)
    r0 = ((1.52 - 1.0) / (1.52 + 1.0)) ** 2
    t0 = 1.0 - r0
    t_expect = t0 * t0 / (1.0 - r0 * r0)
    r_expect = r0 + t0 * t0 * r0 / (1.0 - r0 * r0)
    assert np.allclose(res["T"], t_expect, atol=1e-14)
    assert np.allclose(res["R"], r_expect, atol=1e-14)
    assert np.allclose(res["R"] + res["T"], 1.0, atol=1e-14)
    assert np.allclose(res["origin"], [[0.0, 0.0, -0.005]], atol=1e-15)
    assert np.allclose(res["direction"], d, atol=0.0)
    assert np.allclose(res["internal"], d, atol=1e-15)

    # No-absorption test at oblique incidence: exact energy conservation.
    zero = slab(origin, direction, normal, thickness, ior, (0.0, 0.0, 0.0))
    assert np.allclose(zero["R"] + zero["T"], 1.0, atol=1e-13)
    assert np.allclose(zero["T"], 1.0 - zero["R"], atol=1e-13)
    assert (zero["R"] < 1.0).all() and (zero["T"] > 0.0).all()

    # Absorption follows Beer-Lambert and is channel-wise ordered.
    solid = slab(origin, direction, normal, thickness, ior, absorption)
    assert (solid["T"][:, 1] > solid["T"][:, 0]).all()
    assert (solid["T"][:, 1] > solid["T"][:, 2]).all()
    assert (solid["T"][:, 2] > solid["T"][:, 0]).all()
    assert (solid["T"] < zero["T"]).all()
    thick2 = slab(origin, direction, normal, 2 * thickness, ior, absorption)
    assert (thick2["T"] < solid["T"]).all()
    # A single pass at normal incidence: T = (1-R0)^2 A / (1 - R0^2 A^2).
    a = np.exp(-np.asarray(absorption, dtype=float) * 0.005)
    t_one = slab(o, d, nrm, 0.005, 1.52, absorption)["T"][0]
    assert np.allclose(t_one, t0 * t0 * a / (1.0 - (r0 * a) ** 2), atol=1e-14)

    # Zero thickness is an identity slab; a single ray is promoted to N = 1.
    thin = slab(o[0], d[0], nrm[0], thickness=0.0)
    for key in thin:
        assert thin[key].shape == (1, 3)
    assert np.allclose(thin["R"], 0.0) and np.allclose(thin["T"], 1.0)
    assert np.allclose(thin["origin"], o) and np.allclose(thin["direction"], d)
    assert np.allclose(thin["internal"], d)

    # Inputs are not modified.
    o2, d2, n2 = origin.copy(), direction.copy(), normal.copy()
    slab(o2, d2, n2)
    assert np.array_equal(o2, origin) and np.array_equal(d2, direction) and np.array_equal(n2, normal)

    print("glazing selftest: %d rays, all checks passed" % n_rays)
    print("R+T (absorption=0) range: %.12f .. %.12f"
          % ((zero["R"] + zero["T"]).min(), (zero["R"] + zero["T"]).max()))
    print("R+T (default absorption) range: %.6f .. %.6f"
          % ((solid["R"] + solid["T"]).min(), (solid["R"] + solid["T"]).max()))
    default = slab(o, d, nrm)
    print("normal incidence: R=%.6f T=%.6f"
          % (float(default["R"][0, 0]), float(default["T"][0, 0])))


if __name__ == "__main__":
    _selftest()
