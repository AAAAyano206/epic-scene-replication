"""Forward 3D Gaussian-splat rasterization (float32, CUDA, Triton).

The public entry point mirrors the usual splatting preprocess stage: ``uv``,
``conic`` and ``radius`` have already been projected/computed by the caller.
The rasterizer only bins and composites the supplied primitives.

Conventions
-----------
* Pixel (x, y) is evaluated at its centre (x + 0.5, y + 0.5).
* ``conic = (a, b, c)`` is the inverse 2D covariance and the Gaussian
  log-weight is ``-0.5 * (a*dx^2 + c*dy^2) - b*dx*dy``.
* Primitives are composited front-to-back in ascending camera-space z.
* The per-primitive alpha is ``min(0.99, opacity * exp(power))`` for
  ``power <= 0`` (zero otherwise), matching the usual 3DGS forward pass.
* A pixel stops receiving contributions once its transmittance is <= 1e-4.
* Outputs are float32 [H, W, C] premultiplied colour (black background) and
  float32 [H, W] coverage (1 - transmittance).

Tiling
------
All 16x16 tiles touched by a primitive's supplied pixel radius are enumerated
using vectorized torch operations.  Pairs are sorted by a single int64 key
``(tile_id << 32) | positive_float32_bits(z)``, so every tile's slice is in
ascending z order.  There is deliberately no fixed maximum number of
primitives per tile: overflow is never silently dropped.  The only hard limit
is the 32-bit sparse pair index; a larger pair count raises instead of
truncating.  A Triton program owns one 16x16 tile and walks that tile's sorted
slice, with a block-wide early-exit condition plus per-pixel transmittance
masking.  No gradients are built.

``raster`` requires CUDA float32 tensors.  ``raster_reference`` has the same
signature and formula, uses plain torch, and is intended only for small test
scenes; it is also usable on CPU float32 tensors.
"""

import torch
import triton
import triton.language as tl


__all__ = ["raster", "raster_reference", "raster_ref"]

_TILE = 16
_BLOCK = _TILE * _TILE
_T_EPS = 1.0e-4
_MAX_ALPHA = 0.99
_INT32_MAX = 0x7FFFFFFF


@triton.jit
def _raster_kernel(
    uv_ptr,
    conic_ptr,
    opacity_ptr,
    feat_ptr,
    sorted_ids_ptr,
    tile_starts_ptr,
    tile_counts_ptr,
    image_ptr,
    alpha_ptr,
    height,
    width,
    tiles_x,
    C: tl.constexpr,
    C_BLOCK: tl.constexpr,
):
    tile_id = tl.program_id(0)
    tile_x = tile_id % tiles_x
    tile_y = tile_id // tiles_x

    offs = tl.arange(0, 256)
    local_x = offs & 15
    local_y = offs >> 4
    x = tile_x * 16 + local_x
    y = tile_y * 16 + local_y
    pixel_mask = (x < width) & (y < height)

    px = x.to(tl.float32) + 0.5
    py = y.to(tl.float32) + 0.5

    # Invalid pixels have zero transmittance so the tile reduction ignores
    # them and a partial edge tile can still exit early.
    trans = pixel_mask.to(tl.float32)
    acc = tl.zeros((256, C_BLOCK), dtype=tl.float32)
    c_offs = tl.arange(0, C_BLOCK)
    c_mask = c_offs < C

    start = tl.load(tile_starts_ptr + tile_id)
    count = tl.load(tile_counts_ptr + tile_id)
    i = 0
    alive = tl.max(trans, axis=0) > 1.0e-4

    while (i < count) & alive:
        point_id = tl.load(sorted_ids_ptr + start + i)

        ux = tl.load(uv_ptr + point_id * 2)
        uy = tl.load(uv_ptr + point_id * 2 + 1)
        conic_a = tl.load(conic_ptr + point_id * 3)
        conic_b = tl.load(conic_ptr + point_id * 3 + 1)
        conic_c = tl.load(conic_ptr + point_id * 3 + 2)
        opacity = tl.load(opacity_ptr + point_id)

        dx = px - ux
        dy = py - uy
        power = -0.5 * (conic_a * dx * dx + conic_c * dy * dy) - conic_b * dx * dy

        # Evaluate exp at <= 0 to avoid overflow for non-PSD conics; those
        # pixels are explicitly zeroed by the power <= 0 predicate.
        alpha = opacity * tl.exp(tl.minimum(power, 0.0))
        alpha = tl.minimum(tl.maximum(alpha, 0.0), 0.99)
        alpha = tl.where((power <= 0.0) & (trans > 1.0e-4), alpha, 0.0)

        weight = trans * alpha
        feat = tl.load(
            feat_ptr + point_id * C + c_offs,
            mask=c_mask,
            other=0.0,
        )
        acc += weight[:, None] * feat[None, :]
        trans = trans * (1.0 - alpha)
        i += 1
        alive = tl.max(trans, axis=0) > 1.0e-4

    pix = y * width + x
    image_ptrs = image_ptr + pix[:, None] * C + c_offs[None, :]
    tl.store(
        image_ptrs,
        acc,
        mask=pixel_mask[:, None] & c_mask[None, :],
    )
    tl.store(alpha_ptr + pix, 1.0 - trans, mask=pixel_mask)


def _check_inputs(uv, z, conic, opacity, feat, radius, height, width, *, cuda):
    named = (
        ("uv", uv),
        ("z", z),
        ("conic", conic),
        ("opacity", opacity),
        ("feat", feat),
        ("radius", radius),
    )
    for name, tensor in named:
        if not isinstance(tensor, torch.Tensor):
            raise TypeError(f"{name} must be a torch.Tensor")
        if tensor.dtype != torch.float32:
            raise TypeError(f"{name} must have dtype torch.float32")
        if cuda and not tensor.is_cuda:
            raise ValueError(f"{name} must be a CUDA tensor")

    device = uv.device
    for name, tensor in named:
        if tensor.device != device:
            raise ValueError(f"{name} must be on {device}")

    if uv.ndim != 2 or uv.shape[1] != 2:
        raise ValueError("uv must have shape [N, 2]")
    n = uv.shape[0]
    if z.shape != (n,):
        raise ValueError("z must have shape [N]")
    if conic.shape != (n, 3):
        raise ValueError("conic must have shape [N, 3]")
    if opacity.shape != (n,):
        raise ValueError("opacity must have shape [N]")
    if radius.shape != (n,):
        raise ValueError("radius must have shape [N]")
    if feat.ndim != 2 or feat.shape[0] != n:
        raise ValueError("feat must have shape [N, C]")
    if not 3 <= feat.shape[1] <= 12:
        raise ValueError("feature channels C must be in [3, 12]")
    if not isinstance(height, int) or not isinstance(width, int):
        raise TypeError("height and width must be Python ints")
    if height <= 0 or width <= 0:
        raise ValueError("height and width must be positive")
    if not bool(torch.all(torch.isfinite(z) & (z > 0.0)).item()):
        raise ValueError("z must be finite and strictly positive")
    return n, int(feat.shape[1]), device


def _tile_ranges(uv, radius, height, width):
    tiles_x = (width + _TILE - 1) // _TILE
    tiles_y = (height + _TILE - 1) // _TILE
    inv_tile = 1.0 / float(_TILE)

    # The continuous tile span [16*t, 16*t+16) contains all pixel centres of
    # that tile, so this conservative range cannot miss a covered pixel even
    # at a pixel-centre boundary.
    x0 = torch.floor((uv[:, 0] - radius) * inv_tile).to(torch.int64)
    x1 = torch.floor((uv[:, 0] + radius) * inv_tile).to(torch.int64)
    y0 = torch.floor((uv[:, 1] - radius) * inv_tile).to(torch.int64)
    y1 = torch.floor((uv[:, 1] + radius) * inv_tile).to(torch.int64)

    x0 = x0.clamp(0, tiles_x)
    x1 = x1.clamp(-1, tiles_x - 1)
    y0 = y0.clamp(0, tiles_y)
    y1 = y1.clamp(-1, tiles_y - 1)
    return x0, x1, y0, y1, tiles_x, tiles_y


def _cutoff_features(feat):
    c = int(feat.shape[1])
    return 1 << (c - 1).bit_length()


@torch.no_grad()
def raster(uv, z, conic, opacity, feat, radius, height, width, capture=None):
    """Rasterize premultiplied Gaussian splats to [H, W, C] and alpha [H, W]."""
    n, c, device = _check_inputs(
        uv, z, conic, opacity, feat, radius, height, width, cuda=True
    )

    uv = uv.contiguous()
    z = z.contiguous()
    conic = conic.contiguous()
    opacity = opacity.contiguous()
    feat = feat.contiguous()
    radius = radius.contiguous()

    image = torch.zeros((height, width, c), dtype=torch.float32, device=device)
    alpha = torch.zeros((height, width), dtype=torch.float32, device=device)
    if n == 0:
        return image, alpha

    x0, x1, y0, y1, tiles_x, tiles_y = _tile_ranges(
        uv, radius, height, width
    )
    ntx = (x1 - x0 + 1).clamp(min=0)
    nty = (y1 - y0 + 1).clamp(min=0)
    valid = (
        (radius >= 0.0)
        & (opacity > 0.0)
        & (x0 <= x1)
        & (y0 <= y1)
    )
    counts = torch.where(valid, ntx * nty, torch.zeros_like(ntx))
    total = int(counts.sum().item())
    if total == 0:
        return image, alpha
    if total > _INT32_MAX:
        raise RuntimeError(
            f"tile-point pairs ({total}) exceed the int32 kernel index limit; "
            "refusing to truncate"
        )

    point_ids = torch.arange(n, device=device, dtype=torch.int64)
    pair_pid = torch.repeat_interleave(point_ids, counts)
    starts_per_point = torch.cumsum(counts, 0) - counts
    pair_base = torch.repeat_interleave(starts_per_point, counts)
    local = torch.arange(total, device=device, dtype=torch.int64) - pair_base

    pair_ntx = ntx[pair_pid]
    local_x = torch.remainder(local, pair_ntx)
    local_y = torch.div(local, pair_ntx, rounding_mode="floor")
    tile_id = (
        (y0[pair_pid] + local_y) * tiles_x
        + x0[pair_pid]
        + local_x
    )

    # z is validated strictly positive, so IEEE-754 float32 bit patterns sort
    # in the same order as z.  No float64 conversion is used.
    z_bits = z[pair_pid].contiguous().view(torch.int32).to(torch.int64) & 0xFFFFFFFF
    keys = (tile_id << 32) | z_bits
    order = torch.argsort(keys, stable=True)

    sorted_keys = keys[order]
    sorted_tile = sorted_keys >> 32
    sorted_pid = pair_pid[order].to(torch.int32).contiguous()

    tile_count = torch.bincount(sorted_tile, minlength=tiles_x * tiles_y)
    tile_start = torch.cumsum(tile_count, 0) - tile_count
    tile_count_i32 = tile_count.to(torch.int32).contiguous()
    tile_start_i32 = tile_start.to(torch.int32).contiguous()

    del point_ids, pair_base, local, local_x, local_y, pair_ntx
    del z_bits, keys, order, sorted_keys, sorted_tile, tile_count, tile_start

    if capture is not None:
        capture.extend([uv, conic, opacity, sorted_pid, tile_start_i32, tile_count_i32, height, width, tiles_x])
    c_block = _cutoff_features(feat)
    _raster_kernel[(tiles_x * tiles_y,)](
        uv,
        conic,
        opacity,
        feat,
        sorted_pid,
        tile_start_i32,
        tile_count_i32,
        image,
        alpha,
        height,
        width,
        tiles_x,
        C=c,
        C_BLOCK=c_block,
        num_warps=8,
    )
    return image, alpha


@torch.no_grad()
def raster_reference(uv, z, conic, opacity, feat, radius, height, width):
    """Plain torch reference for small scenes; same signature and formula as raster.

    This intentionally uses the same conservative tile rectangles as the CUDA
    path, rather than an unbounded Gaussian tail, so both paths evaluate the
    same pixels.  It is O(N * H * W) and is not intended for production scenes.
    """
    n, c, device = _check_inputs(
        uv, z, conic, opacity, feat, radius, height, width, cuda=False
    )

    image = torch.zeros((height, width, c), dtype=torch.float32, device=device)
    trans = torch.ones((height, width), dtype=torch.float32, device=device)
    if n == 0:
        return image, torch.zeros((height, width), dtype=torch.float32, device=device)

    x0, x1, y0, y1, tiles_x, tiles_y = _tile_ranges(
        uv, radius, height, width
    )
    valid = (
        (radius >= 0.0)
        & (opacity > 0.0)
        & (x0 <= x1)
        & (y0 <= y1)
    )

    xs = torch.arange(width, device=device, dtype=torch.float32) + 0.5
    ys = torch.arange(height, device=device, dtype=torch.float32) + 0.5
    order = torch.argsort(z, stable=True).tolist()
    valid_list = valid.tolist()
    x0_list = x0.tolist()
    x1_list = x1.tolist()
    y0_list = y0.tolist()
    y1_list = y1.tolist()

    for p in order:
        if not valid_list[p]:
            continue

        xl = x0_list[p] * _TILE
        xr = min(width, (x1_list[p] + 1) * _TILE)
        yl = y0_list[p] * _TILE
        yr = min(height, (y1_list[p] + 1) * _TILE)
        if xl >= xr or yl >= yr:
            continue

        dx = xs[xl:xr][None, :] - uv[p, 0]
        dy = ys[yl:yr][:, None] - uv[p, 1]
        conic_a = conic[p, 0]
        conic_b = conic[p, 1]
        conic_c = conic[p, 2]

        power = (
            -0.5 * (conic_a * dx * dx + conic_c * dy * dy)
            - conic_b * dx * dy
        )
        sub_trans = trans[yl:yr, xl:xr]
        point_alpha = opacity[p] * torch.exp(power.clamp(max=0.0))
        point_alpha = torch.clamp(point_alpha, 0.0, _MAX_ALPHA)
        point_alpha = torch.where(
            (power <= 0.0) & (sub_trans > _T_EPS),
            point_alpha,
            torch.zeros_like(point_alpha),
        )

        weight = sub_trans * point_alpha
        image[yl:yr, xl:xr] = (
            image[yl:yr, xl:xr] + weight[..., None] * feat[p]
        )
        trans[yl:yr, xl:xr] = sub_trans * (1.0 - point_alpha)

        if not bool(torch.any(trans > _T_EPS).item()):
            break

    alpha = (1.0 - trans).clamp(0.0, 1.0)
    return image, alpha


raster_ref = raster_reference
