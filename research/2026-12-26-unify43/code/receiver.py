"""Ground-plane sky transmittance from a layered Gaussian-centre density.

``receiver(xyz, opacity, V, K, h, w)`` returns an ``h x w`` float32 map of
linear transmittance for diffuse sky irradiance on the plane Y = 0.
World coordinates are metres with Y up; ``V`` is world-to-camera and ``K`` is
the 3x3 pinhole matrix used by the renderer.

The receiver is built from the fitted Gaussian centres only:

* centres are split into ten uniform height slabs;
* each slab's opacity mass is bilinearly splatted and lightly smoothed into an
  areal density (Gaussian optical depth = density times 2*pi*sigma^2);
* 128 deterministic, cosine-weighted sky directions are integrated.  A slab
  seen in direction (mu, phi) is sampled at the horizontal displacement
  y * sqrt(1-mu^2) / mu, and its optical depth is divided by mu (capped at
  grazing incidence);
* transmittance is the mean of exp(-tau) over those sky directions.

The directional lookup is what separates a roof from a tyre contact: overhead
directions only meet a high slab, whereas the dense low slabs attenuate the
whole sky cone above a contact patch.  The result is not a screen-space stamp
and does not use image data.  No artificial black floor is applied: all values
come from the Beer-Lambert integral.
"""

import cv2
import numpy as np

_BANDS = 10
_DIRECTIONS = 128
_SIGMA_M = 0.020
_DEPTH_GAIN = 0.14
_MASS_REF = 126000.0
_MIN_MU = 0.08
_MAX_SECANT = 8.0


def _ground_transmittance(p, a):
    """Dense ground-guaranteed visibility grid and its world placement."""
    ycap = float(np.percentile(p[:, 1], 99.7))
    hmax = float(np.clip(ycap, 0.35, 3.5))
    keep = p[:, 1] <= max(hmax, 0.05)
    p, a = p[keep], a[keep]
    if p.shape[0] < 16:
        return None

    # A handful of very distant centres must not shrink the car to a few
    # cells.  The trim is in world x/z and only removes the outer 0.05% tails.
    if p.shape[0] >= 200:
        qlo = np.percentile(p[:, [0, 2]], 0.05, axis=0)
        qhi = np.percentile(p[:, [0, 2]], 99.95, axis=0)
        keep = ((p[:, 0] >= qlo[0]) & (p[:, 0] <= qhi[0])
                & (p[:, 2] >= qlo[1]) & (p[:, 2] <= qhi[1]))
        if np.count_nonzero(keep) >= 16:
            p, a = p[keep], a[keep]

    margin = 0.55 + 2.0 * _SIGMA_M + 0.12 * hmax
    xmin, zmin = p[:, 0].min(), p[:, 2].min()
    xmax, zmax = p[:, 0].max(), p[:, 2].max()
    ex = (xmax - xmin) + 2.0 * margin
    ez = (zmax - zmin) + 2.0 * margin
    cell = max(0.022, max(ex, ez) / 300.0)
    gx0, gz0 = xmin - margin, zmin - margin
    gw = int(np.ceil(ex / cell)) + 1
    gh = int(np.ceil(ez / cell)) + 1

    fx = (p[:, 0] - gx0) / cell
    fz = (p[:, 2] - gz0) / cell
    ix = np.clip(np.floor(fx).astype(np.int32), 0, gw - 2)
    iz = np.clip(np.floor(fz).astype(np.int32), 0, gh - 2)
    tx = (fx - ix).astype(np.float32)
    tz = (fz - iz).astype(np.float32)
    band = np.clip((np.maximum(p[:, 1], 0.0) / hmax * _BANDS)
                   .astype(np.int32), 0, _BANDS - 1)

    gain = _DEPTH_GAIN * _MASS_REF / max(float(a.sum()), 1.0)
    taus = np.zeros((_BANDS, gh, gw), np.float32)
    heights = np.zeros(_BANDS, np.float32)
    active = np.zeros(_BANDS, bool)
    two_pi_s2 = 2.0 * np.pi * _SIGMA_M * _SIGMA_M

    for layer in range(_BANDS):
        sel = band == layer
        if np.count_nonzero(sel) < 8:
            continue
        active[layer] = True
        heights[layer] = (layer + 0.5) * hmax / _BANDS
        wgt = a[sel]
        i0, j0 = ix[sel], iz[sel]
        u, v = tx[sel], tz[sel]
        mass = np.zeros((gh, gw), np.float32)
        np.add.at(mass, (j0, i0), wgt * (1.0 - u) * (1.0 - v))
        np.add.at(mass, (j0, i0 + 1), wgt * u * (1.0 - v))
        np.add.at(mass, (j0 + 1, i0), wgt * (1.0 - u) * v)
        np.add.at(mass, (j0 + 1, i0 + 1), wgt * u * v)
        smoothed = cv2.GaussianBlur(
            mass, (0, 0), _SIGMA_M / cell,
            borderType=cv2.BORDER_CONSTANT)
        # Column optical depth of the slab, measured vertically.  The mass is
        # converted from per-cell counts to per-square-metre density, then
        # multiplied by the effective Gaussian footprint area.
        taus[layer] = (smoothed / (cell * cell)) * two_pi_s2 * gain

    if not active.any():
        return None

    rng = np.random.default_rng(43)
    # Cosine-weighted hemisphere samples: p(mu, phi) = mu / (2*pi).  Because
    # the diffuse-sky irradiance kernel is also proportional to mu, every
    # sample carries the same weight in the mean below.
    mu = np.sqrt(rng.random(_DIRECTIONS))
    mu = np.clip(mu, _MIN_MU, 1.0).astype(np.float32)
    phi = (2.0 * np.pi * rng.random(_DIRECTIONS)).astype(np.float32)
    sin_phi, cos_phi = np.sin(phi), np.cos(phi)
    secant = np.minimum(1.0 / mu, _MAX_SECANT).astype(np.float32)
    hshift_mu = np.sqrt(np.maximum(0.0, 1.0 - mu * mu)) / mu
    uu, vv = np.meshgrid(np.arange(gw, dtype=np.float32),
                        np.arange(gh, dtype=np.float32))
    accumulated = np.zeros((gh, gw), np.float32)

    for k in range(_DIRECTIONS):
        hshift = heights * hshift_mu[k]
        sx = (hshift * sin_phi[k] / cell).astype(np.float32)
        sz = (hshift * cos_phi[k] / cell).astype(np.float32)
        tau = np.zeros((gh, gw), np.float32)
        for layer in range(_BANDS):
            if not active[layer]:
                continue
            map_x = (uu - sx[layer]).astype(np.float32, copy=False)
            map_y = (vv - sz[layer]).astype(np.float32, copy=False)
            tau += cv2.remap(taus[layer], map_x, map_y, cv2.INTER_LINEAR,
                             borderMode=cv2.BORDER_CONSTANT, borderValue=0)
        tau *= secant[k]
        accumulated += np.exp(-np.minimum(tau, 80.0))

    grid_t = accumulated / float(_DIRECTIONS)
    return (np.clip(grid_t, 0.0, 1.0).astype(np.float32),
            gx0, gz0, cell)


def receiver(xyz, opacity, V, K, h, w):
    """Return the h x w float32 linear sky transmittance on the ground.

    Parameters use the scene convention of ``occlusion.ground_visibility``:
    ``xyz`` is (N, 3) metres with Y up, ``opacity`` is (N,), and (V, K, h, w)
    describe the camera for which ground pixels are back-projected.
    Pixels whose rays miss the ground below the horizon stay at one.
    """
    h, w = int(h), int(w)
    out = np.ones((h, w), np.float32)
    try:
        p = np.asarray(xyz, np.float32).reshape(-1, 3)
        a = np.asarray(opacity, np.float32).reshape(-1)
    except Exception:
        return out
    if a.shape[0] == 1 and p.shape[0] > 1:
        a = np.full(p.shape[0], a[0], np.float32)
    if p.shape[0] == 0 or a.shape[0] != p.shape[0]:
        return out
    good = (np.isfinite(p).all(1) & np.isfinite(a) & (a > 0.003)
            & (p[:, 1] > -0.08) & (p[:, 1] < 4.5))
    p = p[good].astype(np.float32, copy=False)
    a = np.clip(a[good], 0.0, 1.0).astype(np.float32, copy=False)
    if p.shape[0] < 16:
        return out

    try:
        Vm = np.asarray(V, np.float32).reshape(4, 4)
        Km = np.asarray(K, np.float32).reshape(3, 3)
        R, t = Vm[:3, :3], Vm[:3, 3]
        Kinv = np.linalg.inv(Km)
        C = -R.T @ t
    except (ValueError, np.linalg.LinAlgError):
        return out
    if not np.isfinite(C).all() or C[1] <= 0.05:
        return out

    result = _ground_transmittance(p, a)
    if result is None:
        return out
    grid_t, gx0, gz0, cell = result
    gh, gw = grid_t.shape

    u = np.arange(w, dtype=np.float32) + 0.5
    v = np.arange(h, dtype=np.float32) + 0.5
    xx, yy = np.meshgrid(u, v)
    dc = np.stack((xx, yy, np.ones_like(xx)), axis=-1).reshape(-1, 3)
    dw = (dc @ Kinv.T) @ R
    dy = dw[:, 1]
    hit = dy < -1.0e-6
    if not hit.any():
        return out
    s = np.zeros(h * w, np.float32)
    s[hit] = -C[1] / dy[hit]
    hit &= np.isfinite(s) & (s > 0.0) & (s < 120.0)
    if not hit.any():
        return out

    xq = C[0] + s * dw[:, 0]
    zq = C[2] + s * dw[:, 2]
    map_x = np.full(h * w, -1.0, np.float32)
    map_y = np.full(h * w, -1.0, np.float32)
    map_x[hit] = (xq[hit] - gx0) / cell
    map_y[hit] = (zq[hit] - gz0) / cell
    sampled = cv2.remap(grid_t, map_x.reshape(h, w), map_y.reshape(h, w),
                        cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                        borderValue=1.0)
    flat = out.reshape(-1)
    flat[hit] = np.clip(sampled.reshape(-1)[hit], 0.0, 1.0)
    return out
