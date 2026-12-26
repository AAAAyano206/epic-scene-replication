"""Render the fitted sky-mode 3DGS and export a coarse per-frame radiance map.

Usage:
    python radiance.py ARC FITTED_MODEL.npz DST --frames 2 8 14 20 26 32

Only ARC/scene.npz (T, K, train), ARC/train/*.jpg and the supplied fitted
model are read.  No held-out image is read or used.  The output for frame N
is DST/NN.npz with:

  rgb      float32 (600, 800, 3) [0,1]  sky-composited same-camera render
  alpha    float32 (600, 800)    [0,1]  rasterized accumulated coverage
  depth    float32 (600, 800)     m     expected camera-z depth (0 if alpha=0)
  env      float32 (EH, EW, 3)   [0,1]  coarse lat-long environment map
  observed bool    (EH, EW)              true only where env came from a
                                          valid RGB-D point >=2.8 m from center
  K        float32 (3, 3)               original camera intrinsics
  T        float32 (4, 4)               fitted world-to-camera pose for N

env coordinates are the frame's camera axes, origin at the target car center
(camera-space [0, 0.65, 7.6] m): +X right, -Y up, +Z forward (x right, y down,
z forward).  Longitude runs -pi..+pi in column direction; latitude runs
+pi/2..-pi/2 from top row to bottom row.  Bin centres satisfy
    yaw = -pi + 2*pi*(u+0.5)/EW
    elev = pi/2 - pi*(v+0.5)/EH
    direction = (sin(yaw)*cos(elev), -sin(elev), cos(yaw)*cos(elev)).
"""

from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

try:  # keep the pure-numpy geometry usable for local checks without CUDA torch
    import torch as t
    from torch.nn import functional as F
    import gsplat
    _IMPORT_ERROR = None
except ImportError as _exc:  # pragma: no cover - depends on the runner image
    t = None
    F = None
    gsplat = None
    _IMPORT_ERROR = _exc

WIDTH, HEIGHT = 800, 600
CAR_CENTER_CAM = (0.0, 0.65, 7.6)
NEAR_PLANE, FAR_PLANE = 0.35, 120.0
ENV_HEIGHT, ENV_WIDTH = 64, 128
ENV_ALPHA_MIN = 0.5
MIN_RADIUS = 2.8


# ----------------------------------------------------------------------------
# sky-mode background (ported from capture37/code/sky.py; train frames only)
# ----------------------------------------------------------------------------
@t.no_grad() if t is not None else (lambda f: f)
def _sky_lookup(images, K, T):
    """Return a function frame_index -> (600,800,3) train-sky background."""
    device = K.device
    y, x = t.meshgrid(
        t.arange(HEIGHT, device=device), t.arange(WIDTH, device=device), indexing="ij"
    )
    local = t.stack(
        [(x - K[0, 2]) / K[0, 0], (y - K[1, 2]) / K[1, 1], t.ones_like(y)], -1
    )

    def rays(i):
        a = local @ T[i, :3, :3]
        yaw = t.atan2(a[..., 0], a[..., 2])
        pitch = t.asin(F.normalize(a, dim=-1)[..., 1].clamp(-1.0, 1.0))
        return t.stack([yaw / 1.8, pitch / 0.83], -1)

    size = (896, 2048)
    atlas = t.zeros((*size, 4), device=device)
    masks = {}
    for i, im in images.items():
        r, g, b = im.unbind(-1)
        # High blue or nearly white pixels connected locally to sky.
        m = (
            (y < 350)
            & (b > 0.56)
            & (g > 0.43)
            & (b + 0.005 > g)
            & (((b - r) > 0.095) | ((r > 0.77) & (b > 0.85)))
        )
        cloud = (
            F.avg_pool2d(
                m.float()[None, None], 9, 1, 4, count_include_pad=False
            )[0, 0]
            > 0.90
        )
        keep = m & cloud
        masks[i] = keep
        c = (rays(i)[keep] + 1) * im.new_tensor([size[1] - 1, size[0] - 1]) * 0.5
        ix, iy = c.round().long().unbind(-1)
        atlas.view(-1, 4).index_add_(
            0,
            iy.clamp(0, size[0] - 1) * size[1] + ix.clamp(0, size[1] - 1),
            F.pad(im[keep], (0, 1), value=1.0),
        )
    source = atlas.permute(2, 0, 1)[None]
    if int(source[:, 3].sum()) <= 500:
        raise RuntimeError("insufficient train-only sky observation")
    mean = source[:, :3].sum((2, 3), keepdim=True) / source[:, 3:].sum()
    pano = mean.expand(-1, -1, *size).clone()
    for k in (64, 16, 4, 1):
        tile = F.avg_pool2d(source, k, k)
        tile = F.avg_pool2d(tile, 3, 1, 1, count_include_pad=False)
        tile = F.interpolate(tile, size=size, mode="bilinear", align_corners=False)
        pano = t.where(
            tile[:, 3:] > 1e-4, tile[:, :3] / tile[:, 3:].clamp_min(1e-4), pano
        )
    avg = t.stack([im[:75].mean((0, 1)) for im in images.values()]).mean(0)

    def lookup(i):
        grid = rays(i)
        sky = F.grid_sample(
            pano, grid[None], align_corners=True, padding_mode="border"
        )[0].permute(1, 2, 0)
        blend = ((360 - y) / 40.0).clamp(0.0, 1.0)[..., None]
        return t.lerp(avg.expand_as(sky), sky, blend)

    return lookup


# ----------------------------------------------------------------------------
# fitted pose interpolation (identical to block.py's test-image rule)
# ----------------------------------------------------------------------------
def _refined_pose(i, T, delta, train, train_set):
    if i == 0:
        return T[i]
    if i in train_set:
        q = delta[i]
    else:
        left = max(k for k in train if k < i)
        right = min(k for k in train if k > i)
        q = t.lerp(delta[left], delta[right], (i - left) / (right - left))
    r, p, yaw = q[:3].unbind()
    z = r * 0
    skew = t.stack([z, -yaw, p, yaw, z, -r, -p, r, z]).reshape(3, 3)
    R = t.eye(3, device=q.device, dtype=q.dtype) + skew + 0.5 * (skew @ skew)
    out = T[i].clone()
    out[:3, :3] = R @ T[i, :3, :3]
    out[:3, 3] = R @ T[i, :3, 3] + q[3:]
    return out


# ----------------------------------------------------------------------------
# pure-numpy coarse environment accumulation
# ----------------------------------------------------------------------------
def _neighbor_sum(a):
    """Sum 3x3 neighbours of a HxW (or HxWxC), periodic longitude only."""
    h = a.shape[0]
    p = np.pad(a, ((1, 1), (0, 0)) + ((0, 0),) * (a.ndim - 2), mode="constant")
    out = np.zeros_like(a)
    for dy in range(3):
        row = p[dy:dy + h]
        for dx in (-1, 0, 1):
            out += np.roll(row, dx, axis=1)
    return out


def _fill_unobserved(env, observed, iterations=192):
    """Diffuse observed boundary colours into holes; never changes observed."""
    if not np.any(observed):
        raise RuntimeError("no valid environment observations")
    fill = env.astype(np.float32, copy=True)
    known = np.asarray(observed, dtype=bool).copy()
    mean = fill[known].mean(0).astype(np.float32)
    fill[~known] = mean
    for _ in range(iterations):
        kf = known.astype(np.float32)
        cnt = _neighbor_sum(kf)
        sm = _neighbor_sum(fill * kf[..., None])
        add = (~known) & (cnt > 0)
        if not np.any(add):
            break
        fill[add] = sm[add] / cnt[add, None]
        known |= add
    fill = np.clip(fill, 0.0, 1.0).astype(np.float32)
    return fill


def _build_env(rgb, alpha, depth, K, Tpose, center=CAR_CENTER_CAM):
    """Accumulate valid reconstructed RGB-D into the car-centred env map.

    `rgb` (H,W,3), `alpha` (H,W), `depth` (H,W, camera-z metres) are the
    sky-composited render.  Geometry closer than MIN_RADIUS to the car centre
    (own car/floaters/near ground) is rejected and NOT marked observed.
    """
    h, w = alpha.shape
    fx, fy = float(K[0, 0]), float(K[1, 1])
    cx, cy = float(K[0, 2]), float(K[1, 2])
    cc = np.asarray(center, dtype=np.float64)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float64)
    rays = np.stack([(xx - cx) / fx, (yy - cy) / fy, np.ones_like(xx)], -1)
    pcam = rays * np.asarray(depth, dtype=np.float64)[..., None]
    dir_cam = pcam - cc
    dist = np.linalg.norm(dir_cam, axis=-1)
    valid = (
        np.isfinite(depth)
        & np.isfinite(alpha)
        & (depth > 0.0)
        & (alpha >= ENV_ALPHA_MIN)
        & (dist >= MIN_RADIUS)
    )
    if not np.any(valid):
        raise RuntimeError("no valid far RGB-D samples for environment")

    dx, dy, dz = dir_cam[valid].T
    dnorm = np.maximum(np.sqrt(dx * dx + dy * dy + dz * dz), 1e-12)
    yaw = np.arctan2(dx, dz)
    # camera +Y points down, so up is -Y
    elev = np.arcsin(np.clip(-dy / dnorm, -1.0, 1.0))
    ix = np.floor((yaw + np.pi) / (2.0 * np.pi) * ENV_WIDTH).astype(np.int64)
    iy = np.floor((np.pi / 2.0 - elev) / np.pi * ENV_HEIGHT).astype(np.int64)
    ix = np.clip(ix, 0, ENV_WIDTH - 1)
    iy = np.clip(iy, 0, ENV_HEIGHT - 1)
    flat = iy * ENV_WIDTH + ix
    weights = np.asarray(alpha, dtype=np.float64)[valid]
    cols = np.asarray(rgb, dtype=np.float64)[valid]
    wsum = np.bincount(flat, weights=weights, minlength=ENV_HEIGHT * ENV_WIDTH)
    sums = np.stack(
        [
            np.bincount(
                flat, weights=weights * cols[:, c], minlength=ENV_HEIGHT * ENV_WIDTH
            )
            for c in range(3)
        ],
        -1,
    )
    wsum = wsum.reshape(ENV_HEIGHT, ENV_WIDTH)
    sums = sums.reshape(ENV_HEIGHT, ENV_WIDTH, 3)
    observed = wsum > 0.0
    env = np.zeros((ENV_HEIGHT, ENV_WIDTH, 3), dtype=np.float32)
    env[observed] = (sums[observed] / wsum[observed, None]).astype(np.float32)
    env = _fill_unobserved(env, observed)
    return env, observed


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("arc", type=Path)
    ap.add_argument("model", type=Path)
    ap.add_argument("dst", type=Path)
    ap.add_argument("--frames", type=int, nargs="+", required=True)
    args = ap.parse_args(argv)
    if t is None or gsplat is None:
        raise RuntimeError(f"torch/gsplat unavailable: {_IMPORT_ERROR}")
    if not t.cuda.is_available():
        raise RuntimeError("CUDA GPU is required")
    if not args.model.is_file():
        raise FileNotFoundError(args.model)

    from PIL import Image

    scene = np.load(args.arc / "scene.npz", allow_pickle=False)
    T_np = np.asarray(scene["T"], dtype=np.float32)
    K_np = np.asarray(scene["K"], dtype=np.float32)
    train = [int(x) for x in scene["train"].tolist()]
    train_set = set(train)
    # deliberately never access scene['test'] / arc/test
    K = t.as_tensor(K_np, device="cuda")
    T = t.as_tensor(T_np, device="cuda")

    images = {}
    for i in train:
        with Image.open(args.arc / "train" / f"{i:02d}.jpg") as im:
            arr = np.asarray(im.convert("RGB"), dtype=np.float32)
        images[i] = t.as_tensor(arr, device="cuda") / 255.0
    sky_lookup = _sky_lookup(images, K, T)

    m = np.load(args.model, allow_pickle=False)
    xyz = t.as_tensor(np.asarray(m["xyz"], dtype=np.float32), device="cuda")
    scale = t.as_tensor(np.asarray(m["scale"], dtype=np.float32), device="cuda")
    if scale.ndim == 1:
        scale = scale[:, None].expand(-1, 3).contiguous()
    quat = t.as_tensor(np.asarray(m["rotation"], dtype=np.float32), device="cuda")
    color = t.as_tensor(np.asarray(m["color"], dtype=np.float32), device="cuda")
    opacity = t.as_tensor(np.asarray(m["opacity"], dtype=np.float32), device="cuda")
    delta = t.as_tensor(np.asarray(m["delta"], dtype=np.float32), device="cuda")
    quat = quat / quat.norm(dim=-1, keepdim=True).clamp_min(1e-12)

    args.dst.mkdir(parents=True, exist_ok=True)
    for frame in dict.fromkeys(args.frames):
        with t.no_grad():
            pose = _refined_pose(int(frame), T, delta, train, train_set)
            view = pose[None].contiguous()
            kb = K[None].contiguous()
            rgb_t, alpha_t, _ = gsplat.rasterization(
                xyz,
                quat,
                scale,
                opacity,
                color,
                view,
                kb,
                width=WIDTH,
                height=HEIGHT,
                packed=False,
                near_plane=NEAR_PLANE,
                far_plane=FAR_PLANE,
                rasterize_mode="antialiased",
                backgrounds=None,
            )
            rgb_t = rgb_t + (1.0 - alpha_t) * sky_lookup(int(frame))[None]
            ed_t, ed_alpha_t, _ = gsplat.rasterization(
                xyz,
                quat,
                scale,
                opacity,
                color,
                view,
                kb,
                width=WIDTH,
                height=HEIGHT,
                packed=False,
                near_plane=NEAR_PLANE,
                far_plane=FAR_PLANE,
                rasterize_mode="antialiased",
                backgrounds=None,
                render_mode="ED",
            )
            depth_t = ed_t[0, :, :, 0]
            depth_t = t.where(alpha_t[0, :, :, 0] > 0.0, depth_t, t.zeros_like(depth_t))
            depth_t = t.nan_to_num(depth_t, nan=0.0, posinf=0.0, neginf=0.0)
            rgb_np = rgb_t[0].clamp(0.0, 1.0).float().cpu().numpy()
            alpha_np = alpha_t[0, :, :, 0].clamp(0.0, 1.0).float().cpu().numpy()
            depth_np = depth_t.float().cpu().numpy()
            pose_np = pose.detach().float().cpu().numpy()
        env, observed = _build_env(rgb_np, alpha_np, depth_np, K_np, pose_np)
        out = args.dst / f"{int(frame):02d}.npz"
        np.savez_compressed(
            out,
            env=env.astype(np.float32),
            observed=np.asarray(observed, dtype=bool),
            rgb=rgb_np.astype(np.float32),
            alpha=alpha_np.astype(np.float32),
            depth=depth_np.astype(np.float32),
            K=K_np.astype(np.float32),
            T=pose_np.astype(np.float32),
        )
        print(
            f"frame {int(frame):02d}: rgb={rgb_np.shape} depth={depth_np.shape} "
            f"env={env.shape} observed={float(observed.mean()):.4f} "
            f"far_alpha={float((alpha_np >= ENV_ALPHA_MIN).mean()):.4f} -> {out}",
            flush=True,
        )


if __name__ == "__main__":
    main()
