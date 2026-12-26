"""Six-view RGB-D probe for the car-centred reflection environment.

Colors are sRGB throughout: no gamma conversion is applied.  ``observed`` is
true only for cells supported by a far, valid RGB-D sample; unobserved cells
are filled from their neighbours with longitude wrapping around.
"""

from __future__ import annotations

import cv2
import numpy as np

EH, EW = 64, 128
ALPHA_MIN = 0.5
MIN_RADIUS = 2.8
MAX_DEPTH = 120.0
OPACITY_MIN = 0.02


def _uv(pc, K):
    p = pc @ K.T
    z = p[:, 2]
    return p[:, 0] / z, p[:, 1] / z, z


def _bins(dp):
    r = np.linalg.norm(dp, axis=1)
    yaw = np.arctan2(dp[:, 0], dp[:, 2])
    elev = np.arcsin(np.clip(-dp[:, 1] / np.maximum(r, 1e-12), -1, 1))
    ix = np.clip(np.floor((yaw + np.pi) / (2 * np.pi) * EW).astype(np.int64), 0, EW - 1)
    iy = np.clip(np.floor((np.pi / 2 - elev) / np.pi * EH).astype(np.int64), 0, EH - 1)
    return iy * EW + ix, r


def _dilate_min(a):
    """Minimum filter without wrapping; used to keep sparse cloud points solid."""
    h, w = a.shape
    p = np.pad(a, 1, constant_values=np.inf)
    out = np.full_like(a, np.inf)
    for dy in range(3):
        for dx in range(3):
            np.minimum(out, p[dy:dy + h, dx:dx + w], out=out)
    return out


def _fill(env, observed, seed):
    if not observed.any():
        raise RuntimeError("no valid far RGB-D samples for environment")
    if not seed.any():
        seed = observed
    out = env.astype(np.float32, copy=True)
    known = seed.copy()
    out[~known] = out[known].mean(0)
    for _ in range(256):
        if known.all():
            break
        k = known.astype(np.float32)
        p = np.pad(k, ((1, 1), (0, 0)), constant_values=0)
        cnt = np.zeros((EH, EW), np.float32)
        sm = np.zeros_like(out)
        for dy in range(3):
            for dx in (-1, 0, 1):
                hi = np.roll(p[dy:dy + EH], dx, axis=1)
                cnt += hi
                sm += np.roll(np.pad(out * k[..., None], ((1, 1), (0, 0), (0, 0)))[dy:dy + EH], dx, axis=1)
        add = (~known) & (cnt > 0)
        if not add.any():
            break
        out[add] = sm[add] / cnt[add, None]
        known |= add
    return np.clip(out, 0.0, 1.0).astype(np.float32)


def probe(model, frames, i, center):
    """Fuse six RGB-D reconstructions and the 3DGS point cloud.

    Returns ``(env, observed)`` with shapes (64,128,3) float32 and (64,128)
    bool.  Env coordinates, origin and latitude/longitude follow radiance.py.
    """
    center = np.asarray(center, dtype=np.float64).reshape(3)
    Fi = frames[i]
    Ti = np.asarray(Fi["T"], dtype=np.float64)
    Ri, ti = Ti[:3, :3], Ti[:3, 3]
    world_center = Ri.T @ (center - ti)

    mxyz = np.asarray(model["xyz"], dtype=np.float32).reshape(-1, 3)
    mop = np.asarray(model["opacity"], dtype=np.float32).reshape(-1)
    mcol = np.asarray(model["color"], dtype=np.float32).reshape(-1, 3)
    mgood = (
        np.isfinite(mxyz).all(1) & np.isfinite(mop) & (mop > OPACITY_MIN)
        & np.isfinite(mcol).all(1)
        & np.isfinite(mxyz - world_center).all(1)
    )
    mr = np.linalg.norm(mxyz - world_center, axis=1)
    mfar = mgood & (mr >= MIN_RADIUS) & (mr <= MAX_DEPTH)
    mxyz = mxyz[mfar]
    mop = np.clip(mop[mfar], 0, 1)
    mcol = np.clip(mcol[mfar], 0, 1)

    refs, geom = {}, {}
    for key, f in frames.items():
        T = np.asarray(f["T"], dtype=np.float64)
        R, t = T[:3, :3], T[:3, 3]
        K = np.asarray(f["K"], dtype=np.float64).reshape(3, 3)
        depth = np.asarray(f["depth"], dtype=np.float32)
        alpha = np.asarray(f["alpha"], dtype=np.float32)
        rgb = np.asarray(f["rgb"], dtype=np.float32)
        h, w = depth.shape
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        rays = np.stack(((xx - K[0, 2]) / K[0, 0],
                         (yy - K[1, 2]) / K[1, 1], np.ones_like(xx)), -1)
        z = depth
        valid = (np.isfinite(z) & (z > 0) & (z <= MAX_DEPTH)
                 & np.isfinite(alpha) & (alpha >= ALPHA_MIN))
        pc = rays * z[..., None]
        pw = (pc - t) @ R
        dcenter = np.linalg.norm(pw - world_center, axis=2)
        valid &= dcenter >= MIN_RADIUS
        raw = np.where(valid, z, np.inf).astype(np.float32)

        # The Gaussian centres are a second depth witness.  The same 2.8 m
        # exclusion applies as for RGB-D, so the target car cannot block the
        # street environment it is meant to observe.
        mz = np.full((h, w), np.inf, np.float32)
        if len(mxyz):
            mc = mxyz.astype(np.float64) @ R.T + t
            mu, mv, mzz = _uv(mc, K)
            ok = np.isfinite(mzz) & (mzz > 0.05) & (mzz <= MAX_DEPTH)
            mx = np.floor(mu).astype(np.int64)
            my = np.floor(mv).astype(np.int64)
            ok &= np.isfinite(mu) & np.isfinite(mv) & (mx >= 0) & (mx < w) & (my >= 0) & (my < h)
            np.minimum.at(mz, (my[ok], mx[ok]), mzz[ok].astype(np.float32))
            mz = _dilate_min(mz)
        refs[key] = np.minimum(raw, mz)
        geom[key] = (R, t, K, h, w, rays, depth, alpha, rgb, valid)

    ps, cs, ws, fs = [], [], [], []
    for key, (R, t, K, h, w, rays, depth, alpha, rgb, valid) in geom.items():
        good = valid & np.isfinite(rgb).all(-1)
        pw = ((rays * depth[..., None])[good] - t) @ R
        ps.append(pw)
        cs.append(rgb[good])
        ws.append(alpha[good])
        fs.append(np.full(int(good.sum()), key))
    if not ps:
        raise RuntimeError("no valid far RGB-D samples for environment")
    P = np.concatenate(ps)
    C = np.concatenate(cs).astype(np.float32)
    A = np.concatenate(ws).astype(np.float32)
    F = np.concatenate(fs)

    # In its own camera, a point cannot sit behind a nearer far surface in
    # either the reconstructed depth or the 3DGS cloud.  Other views are
    # deliberately not used as hard visibility tests: legitimate surfaces
    # are routinely occluded from some of them.  Their samples instead meet
    # in the same env bin below, where the nearer layer wins.
    keep = np.ones(len(P), bool)
    for key, (R, t, K, h, w, *_rest) in geom.items():
        ref = refs[key]
        idx = np.flatnonzero(F == key)
        for a0 in range(0, len(idx), 300000):
            ii = idx[a0:a0 + 300000]
            pc = P[ii] @ R.T + t
            u, v, z = _uv(pc, K)
            ok = (np.isfinite(z) & (z > 0.05) & (z <= MAX_DEPTH)
                  & np.isfinite(u) & np.isfinite(v))
            ix = np.floor(u).astype(np.int64)
            iy = np.floor(v).astype(np.int64)
            ok &= (ix >= 0) & (ix < w) & (iy >= 0) & (iy < h)
            d = np.full(len(z), np.inf, np.float32)
            d[ok] = ref[iy[ok], ix[ok]]
            margin = np.maximum(0.25, 0.035 * z)
            keep[ii] &= ~(ok & np.isfinite(d) & (d + margin < z))

    pc = P @ Ri.T + ti - center
    rgb_bins, dist = _bins(pc)
    good = keep & np.isfinite(pc).all(1) & np.isfinite(dist) & (dist >= MIN_RADIUS) & (dist <= MAX_DEPTH)
    B, D, CC, WW = rgb_bins[good], dist[good].astype(np.float32), C[good], A[good]
    B = B.astype(np.int64)

    # Add far 3DGS centres as color and depth candidates.  Normally their
    # centres agree with the RGB-D surface; they also keep sparse holes closed.
    mp = mxyz.astype(np.float64) @ Ri.T + ti - center
    mb, md = _bins(mp)
    mb = mb.astype(np.int64)
    allb = np.concatenate((B, mb))
    alld = np.concatenate((D, md.astype(np.float32)))
    allc = np.concatenate((CC, mcol.astype(np.float32)))
    allw = np.concatenate((WW, mop))
    is_rgbd = np.zeros(len(allb), bool)
    is_rgbd[:len(B)] = True
    allw = np.clip(allw, 0, 1).astype(np.float32)

    dmin = np.full(EH * EW, np.inf, np.float32)
    np.minimum.at(dmin, allb, alld)
    band = np.maximum(0.25, 0.04 * dmin[allb])
    near = allb < len(dmin)
    near &= alld <= dmin[allb] + band + 1e-6
    flat = allb[near]
    ww = allw[near]
    cc = allc[near]
    wsum = np.bincount(flat, weights=ww, minlength=EH * EW).astype(np.float32)
    sums = np.stack([np.bincount(flat, weights=ww * cc[:, c], minlength=EH * EW)
                     for c in range(3)], -1)
    seed = wsum > 0
    env = np.zeros((EH, EW, 3), np.float32)
    env.reshape(-1, 3)[seed] = (sums[seed] / wsum[seed, None]).astype(np.float32)
    observed = np.zeros(EH * EW, bool)
    observed[flat[is_rgbd[near]]] = True
    observed = observed.reshape(EH, EW)
    env = _fill(env.reshape(EH, EW, 3), observed, seed.reshape(EH, EW))
    return env, observed
