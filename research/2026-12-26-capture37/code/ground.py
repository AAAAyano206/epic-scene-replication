#!/usr/bin/env python3
"""Training-only road-plane completion for capture-37.

Usage: python ground.py arc arc/ground.npz

Reads only <arc>/scene.npz and <arc>/train/*.jpg (no holdout RGB/depth).
Per training camera a robust ground plane is fitted with RANSAC to lower-half
stereo seed points in camera coordinates (Y down, so camera height h > 0 and
the unit normal has n_y near +1).  Rays of a sparse grid in the bottom 22% of
each training image are intersected with that plane.  A candidate survives
only if the adjacent training cameras agree geometrically (reprojection,
plane/depth agreement, neighbour stereo-depth support) and photometrically.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image

SEED = 3701
STEP = 7                      # sparse pixel-grid spacing in the bottom band
BOTTOM = 0.22                 # fraction of image height sampled
LOWER = 0.50                  # lower-half stereo points used for plane fitting
TRIALS = 600
RANSAC_INLIER_M = 0.05
REFINE_INLIER_M = 0.04
MIN_NORMAL_Y = 0.90           # direction check: ground normal points down (Y down)
MIN_HEIGHT_M, MAX_HEIGHT_M = 0.5, 3.0   # height check: plane below camera
MIN_INLIERS, MIN_INLIER_RATIO = 150, 0.10

NB_PLANE_M = 0.35             # neighbour geometric residual (absorbs pose drift)
NB_DEPTH_REL = 0.15           # |z_plane - z_point| / z_point in neighbour
NB_PHOTO = 25.0               # 3x3 patch mean absolute RGB difference (0..255)
NB_DEPTH_TOL = 0.25           # neighbour stereo seed depth window vs candidate


def _cam(points, T, i):
    """World points -> camera i coordinates (world = (cam - t) @ R)."""
    return points @ T[i, :3, :3].T + T[i, :3, 3]


def _world(cam, T, i):
    return (cam - T[i, :3, 3]) @ T[i, :3, :3]


def _plane3(p):
    n = np.cross(p[1] - p[0], p[2] - p[0])
    norm = np.linalg.norm(n)
    if not np.isfinite(norm) or norm < 1e-9:
        return None
    n = n / norm
    if n[1] < 0:
        n = -n
    return n, float(n @ p[0])


def fit_ground(q, rng, h_lo=MIN_HEIGHT_M, h_hi=MAX_HEIGHT_M):
    """Robust plane fit to lower-half camera-local points; None if checks fail."""
    if len(q) < 20:
        return None
    best_count, best_n, best_h = -1, None, None
    for _ in range(TRIALS):
        s = q[rng.choice(len(q), 3, replace=False)]
        plane = _plane3(s)
        if plane is None:
            continue
        n, h = plane
        if n[1] < MIN_NORMAL_Y or not (h_lo <= h <= h_hi):
            continue
        count = int(np.count_nonzero(np.abs(q @ n - h) <= RANSAC_INLIER_M))
        if count > best_count:
            best_count, best_n, best_h = count, n, h
    if best_n is None:
        return None
    n, h = best_n, best_h
    for _ in range(3):
        inl = np.abs(q @ n - h) <= REFINE_INLIER_M
        if int(inl.sum()) < 3:
            break
        cen = q[inl].mean(0)
        _, _, vt = np.linalg.svd(q[inl] - cen, full_matrices=False)
        n = vt[-1]
        if n[1] < 0:
            n = -n
        h = float(n @ cen)
    inl = np.abs(q @ n - h) <= REFINE_INLIER_M
    count = int(inl.sum())
    if n[1] < MIN_NORMAL_Y or not (h_lo <= h <= h_hi):
        return None
    if count < MIN_INLIERS or count < MIN_INLIER_RATIO * len(q):
        return None
    rms = float(np.sqrt(np.mean((q[inl] @ n - h) ** 2))) if count else float("nan")
    return {"n": n, "h": float(h), "inliers": count, "ratio": count / len(q), "rms": rms}


def _patch(im, u, v, r=1):
    """(N,3) mean colour of an integer 3x3 (2r+1) window around rounded (u,v)."""
    H, W = im.shape[:2]
    ui = np.clip(np.rint(u).astype(np.int64), r, W - 1 - r)
    vi = np.clip(np.rint(v).astype(np.int64), r, H - 1 - r)
    s = np.zeros((len(ui), 3), np.float32)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            s += im[vi + dy, ui + dx]
    return s / float((2 * r + 1) ** 2)


def _seed_depth_map(p, H, W, fx, fy, cx, cy):
    """Sparse neighbour stereo depth map (inf where no seed rounds to a pixel)."""
    z = p[:, 2]
    ui = np.rint(fx * p[:, 0] / np.where(z > 1e-9, z, 1.0) + cx).astype(np.int64)
    vi = np.rint(fy * p[:, 1] / np.where(z > 1e-9, z, 1.0) + cy).astype(np.int64)
    m = (z > 0.2) & (ui >= 0) & (ui < W) & (vi >= 0) & (vi < H)
    m &= np.isfinite(z)
    sm = np.full((H, W), np.inf, np.float32)
    np.minimum.at(sm, (vi[m], ui[m]), z[m].astype(np.float32))
    return sm


def _window_min(zmap, u, v, r=2):
    """Minimum sparse seed depth in a (2r+1)^2 window around rounded (u,v)."""
    H, W = zmap.shape
    ui = np.clip(np.rint(u).astype(np.int64), 0, W - 1)
    vi = np.clip(np.rint(v).astype(np.int64), 0, H - 1)
    out = np.full(len(ui), np.inf, np.float32)
    for dy in range(-r, r + 1):
        for dx in range(-r, r + 1):
            out = np.minimum(out, zmap[np.clip(vi + dy, 0, H - 1), np.clip(ui + dx, 0, W - 1)])
    return out


def run(arc, out):
    t0 = time.time()
    arc, out = Path(arc), Path(out)
    d = np.load(arc / "scene.npz", allow_pickle=False)
    T = d["T"].astype(np.float64)
    K = np.asarray(d["K"], dtype=np.float64)
    xyz = d["xyz"].astype(np.float64)
    seed_frame = d["frame"].astype(np.int64)
    train = np.sort(np.asarray(d["train"], dtype=np.int64))
    if "test" in d.files and np.intersect1d(train, d["test"]).size:
        raise ValueError("train/test overlap")
    if not np.all(np.isin(seed_frame, train)):
        raise ValueError("scene points contain a non-training frame")
    train_list = [int(i) for i in train]
    images = {}
    for i in train_list:
        with Image.open(arc / "train" / ("%02d.jpg" % i)) as im:
            images[i] = np.asarray(im.convert("RGB"), dtype=np.float32)
    H, W = images[train_list[0]].shape[:2]
    if any(im.shape[:2] != (H, W) for im in images.values()):
        raise ValueError("training images differ in size")
    fx, fy, cx, cy = K[0, 0], K[1, 1], K[0, 2], K[1, 2]

    # ---- per-camera lower-half ground plane fit (camera local, Y down) ----
    lower = {}
    fits = {}
    for i in train_list:
        p = _cam(xyz[seed_frame == i], T, i)
        z = p[:, 2]
        u = fx * p[:, 0] / np.where(z > 1e-9, z, 1.0) + cx
        v = fy * p[:, 1] / np.where(z > 1e-9, z, 1.0) + cy
        q = p[(z > 0.4) & (z < 85.0) & (v > LOWER * H) & (v < H + 1) & (u > -1) & (u < W + 1)]
        lower[i] = q
        rng = np.random.default_rng(SEED + 1009 * i)
        fits[i] = fit_ground(q, rng)

    hs = [fits[i]["h"] for i in train_list if fits[i] is not None]
    if len(hs) < 2:
        raise RuntimeError("too few valid ground planes")
    med_h = float(np.median(hs))
    bad = [i for i in train_list if fits[i] is None or abs(fits[i]["h"] - med_h) > 0.25]
    for i in bad:   # retry with a cross-frame height prior
        rng = np.random.default_rng(SEED + 1009 * i + 1)
        r = fit_ground(lower[i], rng, max(MIN_HEIGHT_M, med_h - 0.2), min(MAX_HEIGHT_M, med_h + 0.2))
        if r is not None and abs(r["h"] - med_h) <= 0.25:
            fits[i] = r
    valid = [i for i in train_list if fits[i] is not None]
    if len(valid) < 2:
        raise RuntimeError("ground plane fit failed")

    # ---- neighbour stereo depth maps ----
    seed_maps = {}
    for i in valid:
        seed_maps[i] = _seed_depth_map(_cam(xyz[seed_frame == i], T, i), H, W, fx, fy, cx, cy)

    # ---- bottom-22% pixel rays -> ground plane, neighbour consistency ----
    row0 = int(np.ceil((1.0 - BOTTOM) * H - 1e-9))
    out_xyz, out_col, out_scale, out_frame = [], [], [], []
    frame_candidates, frame_accepted = [], []
    reject = dict(neighbor_checks=0, out_of_view=0, plane_residual=0, depth_ratio=0,
                  photometric=0, depth_occlusion=0, depth_unsupported=0)
    for k, i in enumerate(valid):
        n, h = fits[i]["n"], fits[i]["h"]
        rows = np.arange(row0 + (i * 3) % STEP, H, STEP)
        cols = np.arange((i * 5 + 1) % STEP, W, STEP)
        if len(rows) == 0 or len(cols) == 0:
            frame_candidates.append(0); frame_accepted.append(0)
            continue
        U, V = np.meshgrid(cols, rows)
        U, V = U.ravel(), V.ravel()
        dirs = np.stack([(U - cx) / fx, (V - cy) / fy, np.ones(len(U))], 1)
        den = dirs @ n
        z = h / np.where(den > 1e-4, den, 1.0)
        good = (den > 1e-4) & (z > 0.4) & (z < 30.0)
        dirs, U, V, z = dirs[good], U[good], V[good], z[good]
        if len(z) == 0:
            frame_candidates.append(0); frame_accepted.append(0)
            continue
        cam = dirs * z[:, None]
        P = _world(cam, T, i)
        src_patch = _patch(images[i], U, V)
        keep = np.ones(len(z), bool)
        nbrs = [valid[j] for j in (k - 1, k + 1) if 0 <= j < len(valid)]
        for j in nbrs:
            njs, hj = fits[j]["n"], fits[j]["h"]
            pj = _cam(P, T, j)
            zj = pj[:, 2]
            uj = fx * pj[:, 0] / np.where(zj > 1e-9, zj, 1.0) + cx
            vj = fy * pj[:, 1] / np.where(zj > 1e-9, zj, 1.0) + cy
            inb = (zj > 0.3) & (uj >= 1) & (uj < W - 1) & (vj >= 1) & (vj < H - 1) & (vj > LOWER * H)
            reject["neighbor_checks"] += len(z)
            reject["out_of_view"] += int((~inb).sum())
            ok = inb
            r = np.abs(pj @ njs - hj)
            f = ok & (r > NB_PLANE_M); reject["plane_residual"] += int(f.sum()); ok &= ~f
            dj = np.stack([(uj - cx) / fx, (vj - cy) / fy, np.ones(len(uj))], 1)
            denj = dj @ njs
            zq = hj / np.where(denj > 1e-9, denj, 1.0)
            rel = np.abs(zq - zj) / np.where(zj > 1e-9, zj, 1.0)
            f = ok & ((denj <= 1e-4) | (rel > NB_DEPTH_REL)); reject["depth_ratio"] += int(f.sum()); ok &= ~f
            pd = np.abs(_patch(images[j], uj, vj) - src_patch).mean(1)
            f = ok & (pd > NB_PHOTO); reject["photometric"] += int(f.sum()); ok &= ~f
            mn = _window_min(seed_maps[j], uj, vj, 2)
            ratio = mn / np.where(zj > 1e-9, zj, 1.0)
            f = ok & (ratio < 1.0 - NB_DEPTH_TOL); reject["depth_occlusion"] += int(f.sum()); ok &= ~f
            f = ok & (ratio > 1.0 + NB_DEPTH_TOL); reject["depth_unsupported"] += int(f.sum()); ok &= ~f
            keep &= ok
        frame_candidates.append(len(z)); frame_accepted.append(int(keep.sum()))
        if keep.any():
            out_xyz.append(P[keep].astype(np.float32))
            out_col.append(images[i][V[keep], U[keep]].round().astype(np.uint8))
            out_scale.append((z[keep] * STEP / fx).astype(np.float32))
            out_frame.append(np.full(int(keep.sum()), i, np.int16))

    if not out_xyz:
        raise RuntimeError("no ground points accepted")
    xyz_out = np.concatenate(out_xyz).astype(np.float32)
    col_out = np.concatenate(out_col).astype(np.uint8)
    scale_out = np.concatenate(out_scale).astype(np.float32)
    frame_out = np.concatenate(out_frame).astype(np.int16)
    if not (20000 <= len(xyz_out) <= 60000):
        raise RuntimeError("accepted count %d outside 20000..60000" % len(xyz_out))
    if not np.isfinite(xyz_out).all() or not np.isfinite(scale_out).all():
        raise RuntimeError("non-finite output")

    # ---- diagnostics ----
    fdiag = []
    for i in valid:
        f = fits[i]
        fdiag.append(dict(frame=i, normal=[float(x) for x in f["n"]], height_m=float(f["h"]),
                          inliers=int(f["inliers"]), inlier_ratio=float(f["ratio"]),
                          rms_m=float(f["rms"])))
    diag = dict(method="per-frame RANSAC ground plane + bottom-band ray casting + neighbour geometric/photometric consistency",
                seed=SEED, sample_step=STEP, bottom_fraction=BOTTOM, lower_half=LOWER,
                image_size=[int(W), int(H)], train_frames=train_list,
                candidate_first_row=row0, thresholds=dict(ransac_inlier_m=RANSAC_INLIER_M,
                    refine_inlier_m=REFINE_INLIER_M, min_normal_y=MIN_NORMAL_Y,
                    height_m=[MIN_HEIGHT_M, MAX_HEIGHT_M], min_inliers=MIN_INLIERS,
                    min_inlier_ratio=MIN_INLIER_RATIO, neighbor_plane_m=NB_PLANE_M,
                    neighbor_depth_rel=NB_DEPTH_REL, neighbor_photo=NB_PHOTO,
                    neighbor_depth_tol=NB_DEPTH_TOL),
                planes=fdiag, candidate_total=int(sum(frame_candidates)),
                accepted_total=int(len(xyz_out)),
                per_frame=dict(zip(map(str, valid), zip(frame_candidates, frame_accepted))),
                neighbor_rejections=reject, seconds=round(time.time() - t0, 3))
    gf = np.asarray(valid, np.int32)
    np.savez_compressed(
        out,
        xyz=xyz_out, color=col_out, scale=scale_out, frame=frame_out,
        ground_frame=gf,
        ground_normal=np.asarray([fits[i]["n"] for i in valid], np.float32),
        ground_height=np.asarray([fits[i]["h"] for i in valid], np.float32),
        ground_inliers=np.asarray([fits[i]["inliers"] for i in valid], np.int32),
        ground_inlier_ratio=np.asarray([fits[i]["ratio"] for i in valid], np.float32),
        ground_rms=np.asarray([fits[i]["rms"] for i in valid], np.float32),
        frame_candidates=np.asarray(frame_candidates, np.int32),
        frame_accepted=np.asarray(frame_accepted, np.int32),
        diagnostics_json=np.array(json.dumps(diag, ensure_ascii=False)),
    )
    print("accepted %d / %d candidates, planes %d, %.2fs -> %s"
          % (len(xyz_out), sum(frame_candidates), len(valid), time.time() - t0, out))
    print("height m: %.3f..%.3f  normal_y: %.3f..%.3f"
          % (min(fits[i]["h"] for i in valid), max(fits[i]["h"] for i in valid),
             min(fits[i]["n"][1] for i in valid), max(fits[i]["n"][1] for i in valid)))
    print("neighbor rejections:", reject)
    return diag


if __name__ == "__main__":
    if len(sys.argv) != 3:
        raise SystemExit("usage: python ground.py arc arc/ground.npz")
    run(sys.argv[1], sys.argv[2])
