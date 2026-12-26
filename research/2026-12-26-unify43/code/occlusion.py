"""Sky-occlusion multiplier on the ground plane (P1 R43).

The vehicle is a set of trained Gaussian centres (metres, Y up, Z forward).
Each Gaussian contributes its opacity to a stack of height layers.  A layer is
projected down to Y=0 and splatted with a height-dependent width: low layers
stay crisp (contact), high layers spread (soft ambient occlusion).  The layers
are combined as Beer-Lambert optical depth, so visibility falls smoothly to 0
under the vehicle and rises to 1 away from it.  No image, light direction or
underside geometry is assumed: projecting every layer also fills the shadow
where the scanner missed the underside.  Only a scalar multiplier is returned.
"""
import cv2
import numpy as np


def ground_visibility(xyz, opacity, V, K, h, w):
    """Return the h x w float32 ground multiplier, 1 = unobstructed sky."""
    h, w = int(h), int(w)
    out = np.ones((h, w), np.float32)
    p = np.asarray(xyz, np.float32).reshape(-1, 3)
    a = np.asarray(opacity, np.float32).reshape(-1)
    if p.shape[0] == 0 or a.shape[0] != p.shape[0]:
        return out
    good = np.isfinite(p).all(1) & np.isfinite(a) & (a > 0.003)
    p, a = p[good], np.clip(a[good], 0.0, 1.0)
    good = (p[:, 1] > -0.15) & (p[:, 1] < 5.0)
    p, a = p[good], a[good]
    if p.shape[0] < 4:
        return out

    V = np.asarray(V, np.float32).reshape(4, 4)
    K = np.asarray(K, np.float32).reshape(3, 3)
    R, t = V[:3, :3], V[:3, 3]
    try:
        Kinv = np.linalg.inv(K)
        C = -R.T @ t  # camera centre in world metres
    except np.linalg.LinAlgError:
        return out
    if C[1] <= 0.05:
        return out

    # Pixel centre rays -> world directions; intersect the Y=0 ground plane.
    u, v = np.meshgrid(np.arange(w, dtype=np.float32) + 0.5,
                       np.arange(h, dtype=np.float32) + 0.5)
    dc = np.stack((u, v, np.ones_like(u)), -1).reshape(-1, 3) @ Kinv.T
    dw = dc @ R
    dy = dw[:, 1]
    hit = dy < -1e-5
    s = np.zeros(h * w, np.float32)
    s[hit] = -C[1] / dy[hit]
    hit &= s > 0.0
    xq = C[0] + s * dw[:, 0]
    zq = C[2] + s * dw[:, 2]
    hit &= np.isfinite(xq) & np.isfinite(zq) & (s < 80.0)

    # Ground grid around the car, with room for the soft halo.
    xmin, zmin = p[:, 0].min(), p[:, 2].min()
    xmax, zmax = p[:, 0].max(), p[:, 2].max()
    area = max((xmax - xmin) * (zmax - zmin), 0.05)
    spacing = np.sqrt(area / p.shape[0])
    s0 = float(np.clip(0.75 * spacing, 0.02, 0.065))
    hmax = float(np.clip(np.percentile(p[:, 1], 99.5), 0.35, 3.0))
    soft = float(np.clip(0.34 * hmax, 0.16, 0.55))     # top-layer widening
    margin = 0.45 + 3.0 * (s0 + soft)
    gx0, gz0 = xmin - margin, zmin - margin
    ex, ez = (xmax - xmin) + 2 * margin, (zmax - zmin) + 2 * margin
    cell = max(0.018, max(ex, ez) / 320.0, spacing / 2.5)
    gw, gh = int(np.ceil(ex / cell)) + 1, int(np.ceil(ez / cell)) + 1
    ix = np.clip(((p[:, 0] - gx0) / cell).astype(np.int32), 0, gw - 1)
    iz = np.clip(((p[:, 2] - gz0) / cell).astype(np.int32), 0, gh - 1)

    # Height layers: each Gaussian belongs to the layer containing its centre.
    L = 6
    hi = np.clip(((p[:, 1] / hmax) * L).astype(np.int32), 0, L - 1)
    tau = np.zeros((gh, gw), np.float32)
    caps = (2.2, 0.55, 0.42, 0.33, 0.26, 0.20)
    for l in range(L):
        sel = hi == l
        if not np.any(sel):
            continue
        cant = np.zeros((gh, gw), np.float32)
        np.add.at(cant, (iz[sel], ix[sel]), a[sel])
        yl = (l + 0.5) * hmax / L
        sigma = s0 + soft * (yl / hmax) ** 1.25
        sp = max(0.8, sigma / cell)
        # GaussianBlur is integral-normalised; multiply by 2*pi*sigma_px^2
        # to recover the optical depth sum(alpha * exp(-r^2/(2 sigma^2))).
        dens = cv2.GaussianBlur(cant, (0, 0), sp,
                                borderType=cv2.BORDER_CONSTANT)
        # A low layer hides nearly half the sky; a high roof hides a much
        # smaller solid angle.  This is what keeps the patch from going flat.
        wl = 0.22 + 0.78 * np.exp(-(yl / 0.5) ** 2)
        raw = dens * (2.0 * np.pi * sp * sp) * wl
        # Saturate each height slice before combining: a dense roof can never
        # harden its whole footprint into a flat black plate.
        tau += caps[l] * (1.0 - np.exp(-raw / caps[l]))
    # Beer-Lambert sky visibility; a touch of extinction keeps contact dark.
    vis = np.exp(-1.0 * tau).astype(np.float32)
    # Never return a fully black hole: tiny floor avoids clipped-looking values.
    vis = np.maximum(vis, 0.025)

    if not np.any(hit):
        return out
    mapx = np.full(h * w, -1.0, np.float32)
    mapy = np.full(h * w, -1.0, np.float32)
    mapx[hit] = (xq[hit] - gx0) / cell - 0.5
    mapy[hit] = (zq[hit] - gz0) / cell - 0.5
    sampled = cv2.remap(vis, mapx.reshape(h, w), mapy.reshape(h, w),
                        cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                        borderValue=1.0)
    out.reshape(-1)[hit] = np.clip(sampled.reshape(-1)[hit], 0.0, 1.0)
    return out
