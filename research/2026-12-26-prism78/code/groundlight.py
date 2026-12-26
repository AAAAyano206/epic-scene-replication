"""Ground illumination from a sparse vehicle model and a measured street.

The only writable products of this module are a linear ground-light ratio and
an exposure / white-balance target.  The street image is measured, never
edited or used as a shadow texture.  Geometry is expressed in metres with Y
up.  Road receivers are reconstructed with ``road_depth`` rather than assumed
to lie on a screen-aligned plane.

The shadow field is a short, layered Gaussian-centre proxy for vehicular
occlusion.  Low tyre/underbody geometry makes the sharp contact component;
higher body geometry makes the broad, low-contrast component as the sky
hemisphere is integrated.  This is a radiance-transfer estimate, not a
surface reconstruction or a fitted appearance model.
"""

from __future__ import annotations

import numpy as np
import cv2


_MODEL = "groundlight/r78-sky-layers-v1"
_W = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)
_MIN_OPACITY = 0.004
_AMBIENT_FLOOR = 0.06
_EXTINCTION = 2.6
_LAYER_CAP = 3.5
_SKY_DIRECTIONS = 48
_SKY_MIN_MU = 0.18
_MAX_GRID = 288
_TARGET_LINEAR_GREY = 0.18


def _srgb_linear(x):
    """Convert display-referred sRGB values in [0, 1] to linear RGB."""
    x = np.clip(np.asarray(x, dtype=np.float64), 0.0, 1.0)
    return np.where(x <= 0.04045, x / 12.92,
                    np.power((x + 0.055) / 1.055, 2.4))


def _finite_float(x, shape, name):
    a = np.asarray(x, dtype=np.float32)
    if a.shape != shape:
        raise ValueError("%s must have shape %s" % (name, (shape,)))
    return a


def _camera_geometry(V, K, road_depth):
    """Return camera centre, unit-z world rays, and ground-space roads."""
    V = np.asarray(V, dtype=np.float64).reshape(4, 4)
    K = np.asarray(K, dtype=np.float64).reshape(3, 3)
    R, t = V[:3, :3], V[:3, 3]
    Kinv = np.linalg.inv(K)
    centre = -R.T @ t
    h, w = road_depth.shape
    u, v = np.meshgrid(np.arange(w, dtype=np.float64) + 0.5,
                       np.arange(h, dtype=np.float64) + 0.5)
    pix = np.stack((u, v, np.ones_like(u)), axis=-1)
    cam_rays = pix @ Kinv.T
    # Rows are world directions: R.T @ (Kinv @ pixel).
    rays = cam_rays @ R
    depth = np.asarray(road_depth, dtype=np.float32)
    good = (np.isfinite(depth) & (depth > 0.0)
            & np.isfinite(rays).all(axis=2) & (rays[..., 1] < -1.0e-5))
    safe = np.where(good, depth, 0.0)
    x = centre[0] + safe * rays[..., 0]
    y = centre[1] + safe * rays[..., 1]
    z = centre[2] + safe * rays[..., 2]
    return centre, rays, x, y, z, good


def _fit_plane(x, y, z, good):
    """Robustly fit y = a*(x-x0) + b*(z-z0) + c to measured road points."""
    flat = np.flatnonzero(good.reshape(-1))
    if flat.size < 64:
        return None
    if flat.size > 60000:
        flat = flat[::max(1, flat.size // 60000)]
    xs = x.reshape(-1)[flat].astype(np.float64)
    ys = y.reshape(-1)[flat].astype(np.float64)
    zs = z.reshape(-1)[flat].astype(np.float64)
    if not (np.isfinite(xs).all() and np.isfinite(ys).all()
            and np.isfinite(zs).all()):
        return None
    x0, z0 = float(np.median(xs)), float(np.median(zs))
    design = np.column_stack((xs - x0, zs - z0, np.ones_like(xs)))
    keep = np.ones(xs.size, dtype=bool)
    coef = np.zeros(3, dtype=np.float64)
    for _ in range(4):
        if np.count_nonzero(keep) < 32:
            break
        coef, *_ = np.linalg.lstsq(design[keep], ys[keep], rcond=None)
        residual = ys - design @ coef
        centre = float(np.median(residual[keep]))
        mad = float(np.median(np.abs(residual[keep] - centre)))
        limit = max(0.025, 3.0 * 1.4826 * mad)
        new_keep = np.abs(residual - centre) <= limit
        if np.count_nonzero(new_keep) < 32:
            break
        keep = new_keep
    if not np.isfinite(coef).all():
        return None
    return (float(coef[0]), float(coef[1]), float(coef[2]),
            x0, z0)


def _plane_y(plane, x, z):
    a, b, c, x0, z0 = plane
    return a * (x - x0) + b * (z - z0) + c


def _measure_gain(bg, road_mask, car_mask):
    """Measure road exposure and a luminance-normalised grey-world balance.

    The returned gain maps the measured neutral road midtone to linear 0.18.
    Its chromatic component has unit luminance before exposure is applied.
    Low-gradient road pixels are preferred so lane paint and signs do not
    become the illuminant estimate.
    """
    h, w = car_mask.shape
    lin = _srgb_linear(bg)
    y = lin @ _W
    eligible = (~car_mask) & np.isfinite(y) & (y > 2.0e-5)
    road = road_mask & eligible
    if np.count_nonzero(road) < max(64, int(0.002 * h * w)):
        road = eligible
    if np.count_nonzero(road) < 16:
        return (np.ones(3, np.float32), np.ones(3, np.float32), 1.0,
                np.zeros(3, np.float64), "no_usable_background")

    display_y = np.asarray(bg, dtype=np.float32) @ _W.astype(np.float32)
    gx = cv2.Sobel(display_y, cv2.CV_32F, 1, 0, ksize=3)
    gy = cv2.Sobel(display_y, cv2.CV_32F, 0, 1, ksize=3)
    gradient = cv2.magnitude(gx, gy)
    smooth = road & (gradient <= np.percentile(gradient[road], 55.0))
    if np.count_nonzero(smooth) >= max(64, int(0.0005 * h * w)):
        candidate = smooth
    else:
        candidate = road

    values = y[candidate]
    lo, hi = np.percentile(values, [12.0, 88.0])
    middle = (values >= lo) & (values <= hi) & (values > 0.0)
    if np.count_nonzero(middle) < 16:
        middle = values > 0.0
    rgb = np.median(lin[candidate][middle], axis=0)
    rgb = np.maximum(rgb, 1.0e-6)
    luminance = float(rgb @ _W)

    exposure = float(np.clip(_TARGET_LINEAR_GREY / max(luminance, 1.0e-6),
                             0.2, 5.0))
    balance = (luminance / rgb).astype(np.float64)
    balance /= max(float(balance @ _W), 1.0e-6)
    gain = np.clip(exposure * balance, 0.15, 8.0).astype(np.float32)
    return gain, balance.astype(np.float32), exposure, rgb, "measured"


def _deposit(fx, fz, mass, gh, gw):
    """Deposit masses bilinearly; coordinates are in cell units."""
    ix = np.floor(fx).astype(np.int32)
    iz = np.floor(fz).astype(np.int32)
    ix = np.clip(ix, 0, gw - 2)
    iz = np.clip(iz, 0, gh - 2)
    tx = np.clip(fx - ix, 0.0, 1.0).astype(np.float32)
    tz = np.clip(fz - iz, 0.0, 1.0).astype(np.float32)
    base = iz * gw + ix
    out = np.zeros(gh * gw, dtype=np.float32)
    out += np.bincount(base, weights=mass * (1.0 - tx) * (1.0 - tz),
                       minlength=gh * gw).astype(np.float32)
    out += np.bincount(base + 1, weights=mass * tx * (1.0 - tz),
                       minlength=gh * gw).astype(np.float32)
    out += np.bincount(base + gw, weights=mass * (1.0 - tx) * tz,
                       minlength=gh * gw).astype(np.float32)
    out += np.bincount(base + gw + 1, weights=mass * tx * tz,
                       minlength=gh * gw).astype(np.float32)
    return out.reshape(gh, gw)


def _part_measurements(part, m, depth, rays, centre, plane):
    """Per-label median / low-quartile clearance from visible car depth."""
    valid = ((m > 0.5) & np.isfinite(depth) & (depth > 0.0)
             & (rays[..., 1] < -1.0e-4))
    if np.count_nonzero(valid) < 32:
        return {}, np.zeros(6, np.int64), 0
    z = depth[valid].astype(np.float32)
    px = centre[0] + z * rays[..., 0][valid]
    py = centre[1] + z * rays[..., 1][valid]
    pz = centre[2] + z * rays[..., 2][valid]
    clearance = (py - _plane_y(plane, px, pz)).astype(np.float32)
    labels = np.rint(part[valid]).astype(np.int32)
    counts = np.zeros(6, np.int64)
    result = {}
    for label in range(6):
        sel = labels == label
        counts[label] = int(sel.sum())
        if counts[label] == 0:
            continue
        vals = clearance[sel]
        result[label] = {
            "pixels": int(counts[label]),
            "clearance_p10_m": float(np.percentile(vals, 10.0)),
            "clearance_median_m": float(np.median(vals)),
        }
    return result, counts, int(valid.sum())


def _empty_stats(h, w, status):
    return {
        "model": _MODEL,
        "status": status,
        "size": [int(h), int(w)],
        "ambient_floor": float(_AMBIENT_FLOOR),
        "target_linear_grey": float(_TARGET_LINEAR_GREY),
    }


def solve(xyz, opacity, V, K, bg, m, part, depth, road_depth):
    """Estimate ground illumination and a street colour target.

    Parameters
    ----------
    xyz : (N, 3) array_like
        Vehicle Gaussian centres, metres, world frame, Y up.
    opacity : (N,) array_like
        Gaussian opacities.  They are an occlusion proxy, not calibrated
        extinction coefficients.
    V, K : (4, 4), (3, 3) array_like
        World-to-camera transform and pinhole intrinsics.
    bg : (H, W, 3) array_like
        Display-referred street sRGB.  It is measured but never modified.
    m : (H, W) array_like
        Vehicle alpha.  Positive body pixels are protected from light loss.
    part : (H, W) array_like
        Vehicle part labels 0..5.  Visible depth per label is used to find the
        low tyre/chassis group and its clearance band.
    depth : (H, W) array_like
        Scene depth in metres.  Pixels occupied by a nearer non-vehicle object
        do not receive a shadow.
    road_depth : (H, W) array_like
        Road-surface depth in metres.  It reconstructs the actual road
        receiver in world space and the local plane used for clearance.

    Returns
    -------
    visibility : (H, W) float32
        Linear ground illumination ratio.  It is one on the car, sky, nearer
        foreground objects and outside the vehicle's shadow field.
    gain : (3,) float32
        Linear exposure and illuminant-normalisation target.  Applying it to
        a neutral linear car radiance moves the road's measured midtone to
        linear 0.18 while preserving luminance.
    stats : dict
        Small JSON-safe measurements of the estimate and its fallbacks.
    """
    bg = np.asarray(bg, dtype=np.float32)
    if bg.ndim != 3 or bg.shape[2] != 3:
        raise ValueError("bg must have shape (H, W, 3)")
    bg = np.clip(np.nan_to_num(bg, nan=0.0, posinf=1.0, neginf=0.0),
                 0.0, 1.0)
    h, w = bg.shape[:2]
    m = _finite_float(m, (h, w), "m")
    part = _finite_float(part, (h, w), "part")
    depth = _finite_float(depth, (h, w), "depth")
    road_depth = _finite_float(road_depth, (h, w), "road_depth")
    m = np.clip(np.nan_to_num(m, nan=0.0, posinf=1.0, neginf=0.0), 0.0, 1.0)
    car_mask = m > 1.0e-4
    gain, balance, exposure, road_rgb, gain_mode = _measure_gain(
        bg, np.zeros((h, w), dtype=bool), car_mask)

    stats = _empty_stats(h, w, "ok")
    stats["gain_mode"] = gain_mode
    stats["exposure_gain"] = float(exposure)
    stats["white_balance"] = [float(x) for x in balance]
    stats["road_reference_linear_rgb"] = [float(x) for x in road_rgb]
    stats["gain"] = [float(x) for x in gain]
    stats["car_pixels_protected"] = int(car_mask.sum())

    try:
        centre, rays, road_x, road_y, road_z, road_ok = _camera_geometry(
            V, K, road_depth)
    except (ValueError, np.linalg.LinAlgError):
        stats["status"] = "invalid_camera"
        return np.ones((h, w), np.float32), gain, stats
    if not (np.isfinite(centre).all() and np.isfinite(rays).all()
            and np.count_nonzero(road_ok) >= 64):
        stats["status"] = "invalid_road_geometry"
        return np.ones((h, w), np.float32), gain, stats

    # A nearer span, pedestrian or facade is not a receiver.  Tiny depth
    # differences are tolerated because the two depth fields may be sampled
    # by different rasterisers.
    tol = np.maximum(0.035, 0.006 * np.abs(road_depth))
    foreground = (np.isfinite(depth) & (depth > 0.0)
                  & (depth + tol < road_depth))
    visible_road = road_ok & ~foreground & ~car_mask
    gain, balance, exposure, road_rgb, gain_mode = _measure_gain(
        bg, visible_road, car_mask)
    stats["gain_mode"] = gain_mode
    stats["exposure_gain"] = float(exposure)
    stats["white_balance"] = [float(x) for x in balance]
    stats["road_reference_linear_rgb"] = [float(x) for x in road_rgb]
    stats["gain"] = [float(x) for x in gain]
    stats["road_pixels"] = int(road_ok.sum())
    stats["visible_road_pixels"] = int(visible_road.sum())
    stats["foreground_blocked_pixels"] = int((road_ok & foreground).sum())

    plane = _fit_plane(road_x, road_y, road_z, road_ok)
    if plane is None:
        stats["status"] = "road_plane_fit_failed"
        return np.ones((h, w), np.float32), gain, stats
    stats["road_plane"] = {
        "slope_x": float(plane[0]), "slope_z": float(plane[1]),
        "height_m": float(plane[2]), "origins_xz_m": [plane[3], plane[4]],
    }
    camera_height = float(centre[1] - _plane_y(
        plane, np.array(centre[0]), np.array(centre[2])))
    stats["camera_height_m"] = camera_height
    if not np.isfinite(camera_height) or camera_height <= 0.05:
        stats["status"] = "camera_not_confirmed_above_road"
        return np.ones((h, w), np.float32), gain, stats

    p_all = np.asarray(xyz, dtype=np.float32)
    a_all = np.asarray(opacity, dtype=np.float32).reshape(-1)
    if p_all.ndim != 2 or p_all.shape[1] != 3:
        raise ValueError("xyz must have shape (N, 3)")
    if a_all.size != p_all.shape[0]:
        raise ValueError("opacity must have one value per xyz row")
    stats["input_points"] = int(p_all.shape[0])
    good = (np.isfinite(p_all).all(axis=1) & np.isfinite(a_all)
            & (a_all > _MIN_OPACITY))
    stats["effective_points"] = int(good.sum())
    if np.count_nonzero(good) < 16:
        stats["status"] = "insufficient_vehicle_geometry"
        return np.ones((h, w), np.float32), gain, stats

    p = p_all[good].astype(np.float32, copy=False)
    opacity_good = np.clip(a_all[good], 0.0, 1.0).astype(np.float32)
    clearance_all = p[:, 1] - _plane_y(plane, p[:, 0], p[:, 2])
    # Remove isolated reconstructions, but keep a little compressed-tyre
    # penetration below the fitted road plane.
    spatial = ((clearance_all > -0.10) & (clearance_all < 6.0))
    if np.count_nonzero(spatial) < 16:
        stats["status"] = "no_vehicle_above_road"
        return np.ones((h, w), np.float32), gain, stats
    p, opacity_good = p[spatial], opacity_good[spatial]
    clearance_all = clearance_all[spatial]
    if p.shape[0] >= 128:
        xlo, xhi = np.percentile(p[:, 0], [0.2, 99.8])
        zlo, zhi = np.percentile(p[:, 2], [0.2, 99.8])
        keep = ((p[:, 0] >= xlo) & (p[:, 0] <= xhi)
                & (p[:, 2] >= zlo) & (p[:, 2] <= zhi))
        if np.count_nonzero(keep) >= 16:
            p, opacity_good = p[keep], opacity_good[keep]
            clearance_all = clearance_all[keep]

    height_cap = float(np.clip(
        np.percentile(clearance_all, 99.5), 0.45, 4.0))
    height_ok = (clearance_all <= height_cap)
    p, opacity_good = p[height_ok], opacity_good[height_ok]
    clearance_all = clearance_all[height_ok]
    n_geom = int(p.shape[0])
    if n_geom < 16:
        stats["status"] = "insufficient_vehicle_geometry"
        return np.ones((h, w), np.float32), gain, stats
    clearance = np.maximum(clearance_all, 0.0).astype(np.float32)
    stats["vehicle_height_cap_m"] = float(height_cap)
    stats["vehicle_points_used"] = n_geom

    # Part-aware clearance: only labels with geometry very close to the road
    # form the contact group.  A fallback uses the lowest general geometry.
    part_info, part_counts, depth_pixels = _part_measurements(
        part, m, depth, rays, centre, plane)
    stats["part_depth_pixels"] = int(depth_pixels)
    stats["part_counts"] = {str(i): int(part_counts[i]) for i in range(6)}
    stats["part_clearance"] = {
        str(k): {kk: vv for kk, vv in v.items()}
        for k, v in part_info.items()
    }
    contact_labels = [
        k for k, v in part_info.items()
        if v["clearance_p10_m"] <= max(0.065, 0.08 * height_cap)
    ]
    contact_gap = float(np.clip(
        1.25 * float(np.percentile(clearance, 18.0)) + 0.012, 0.045, 0.30))
    if contact_labels:
        # The low-clearance labels determine the *upper* extent of contact
        # geometry.  Stay in the lower quartile of the whole vehicle so a
        # door or wheel-arch label cannot turn the entire body into a slab.
        low_values = clearance_all[
            clearance_all <= np.percentile(clearance_all, 25.0)]
        contact_gap = float(np.clip(
            (1.35 * float(np.percentile(low_values, 85.0)) + 0.015)
            if low_values.size else contact_gap, 0.045, 0.30))
        stats["contact_source"] = "visible_part_depth"
    else:
        stats["contact_source"] = "low_geometry_quantile"
    stats["contact_labels"] = [int(x) for x in contact_labels]
    stats["contact_gap_m"] = float(contact_gap)

    # Assign a part label to each splat by its projection.  It is only a
    # low-contrast tie-breaker in the contact layers, never a texture source.
    R = np.asarray(V, dtype=np.float32)[:3, :3]
    tvec = np.asarray(V, dtype=np.float32)[:3, 3]
    pc = p @ R.T + tvec
    uv = pc @ np.asarray(K, dtype=np.float32).T
    pz = np.maximum(pc[:, 2], 1.0e-4)
    uu = np.floor(uv[:, 0] / pz).astype(np.int32)
    vv = np.floor(uv[:, 1] / pz).astype(np.int32)
    inside = ((pc[:, 2] > 0.05) & (uu >= 0) & (uu < w)
              & (vv >= 0) & (vv < h))
    point_labels = np.full(n_geom, -1, dtype=np.int32)
    if np.any(inside):
        point_labels[inside] = np.rint(
            part[vv[inside], uu[inside]]).astype(np.int32)
    near_label = np.isin(point_labels, np.asarray(contact_labels, np.int32))
    stats["contact_label_points"] = int(near_label.sum())

    # Build a world-space x/z field around the vehicle.  The plane fit is the
    # clearance datum for splats; receivers still use each measured road_depth
    # pixel and its world x/z below.
    xmin, xmax = float(p[:, 0].min()), float(p[:, 0].max())
    zmin, zmax = float(p[:, 2].min()), float(p[:, 2].max())
    margin = float(np.clip(0.55 + 0.65 * height_cap, 0.75, 3.0))
    gx0, gz0 = xmin - margin, zmin - margin
    ex, ez = (xmax - xmin) + 2.0 * margin, (zmax - zmin) + 2.0 * margin
    cell = max(0.020, max(ex, ez) / float(_MAX_GRID - 2))
    gw = int(np.ceil(ex / cell)) + 1
    gh = int(np.ceil(ez / cell)) + 1
    if gw < 4 or gh < 4:
        stats["status"] = "degenerate_shadow_grid"
        return np.ones((h, w), np.float32), gain, stats
    stats["grid"] = [int(gh), int(gw)]
    stats["grid_origin_m"] = [float(gx0), float(gz0)]
    stats["cell_m"] = float(cell)
    stats["soft_margin_m"] = float(margin)

    # The first three small layers are the hard-contact layer stack.  Higher
    # layers become wider in the hemisphere lookup automatically because a
    # ray at height y has horizontal travel y*tan(elevation).
    edges = np.array([0.0, contact_gap / 3.0, 2.0 * contact_gap / 3.0,
                      contact_gap], dtype=np.float32)
    if height_cap > contact_gap + 1.0e-3:
        n_upper = 7
        edges = np.concatenate((
            edges,
            np.linspace(contact_gap, height_cap, n_upper + 1,
                        dtype=np.float32)[1:]))
    edges = np.unique(np.maximum(edges, 0.0))
    heights = (0.5 * (edges[:-1] + edges[1:])).astype(np.float32)
    n_layers = int(heights.size)
    layer = np.searchsorted(edges, clearance, side="right") - 1
    layer = np.clip(layer, 0, n_layers - 1)
    below_contact = heights < contact_gap + 1.0e-6
    stats["layers"] = int(n_layers)
    stats["contact_layers"] = int(below_contact.sum())
    stats["layer_centres_m"] = [float(x) for x in heights]

    fx = (p[:, 0] - gx0) / cell
    fz = (p[:, 2] - gz0) / cell
    footprint = max(float((xmax - xmin) * (zmax - zmin)), 0.25)
    patch_area = footprint / float(n_geom)
    stats["footprint_area_m2"] = float(footprint)

    taus = np.zeros((n_layers, gh, gw), dtype=np.float32)
    for li in range(n_layers):
        sel = layer == li
        if np.count_nonzero(sel) < 4:
            continue
        weight = opacity_good[sel].copy()
        if below_contact[li] and np.any(near_label[sel]):
            # A small, bounded priority for the tyre/chassis label group;
            # the 3-D clearance, not the label id, is the primary cue.
            weight[near_label[sel]] *= 1.20
        mass = _deposit(fx[sel], fz[sel], weight, gh, gw)
        sigma_m = 0.013 + 0.006 * float(heights[li])
        sigma_px = max(0.55, sigma_m / cell)
        blurred = cv2.GaussianBlur(mass, (0, 0), sigma_px,
                                   borderType=cv2.BORDER_REPLICATE)
        raw_tau = (blurred / float(cell * cell)) * float(patch_area) * _EXTINCTION
        tau = _LAYER_CAP * (1.0 - np.exp(
            -np.maximum(raw_tau, 0.0) / _LAYER_CAP))
        taus[li] = tau.astype(np.float32)
    stats["max_vertical_tau"] = float(np.max(taus.sum(axis=0)))

    # Cosine-weighted, stratified sky hemisphere.  mu is clipped only at the
    # nearly horizontal rim; the weight is uniform for cosine samples, so the
    # plain mean is irradiance transmittance.
    n_dir = int(_SKY_DIRECTIONS)
    ii = np.arange(1, n_dir + 1, dtype=np.float64)
    mu = np.sqrt(1.0 - (ii - 0.5) / float(n_dir))
    mu = np.maximum(mu, _SKY_MIN_MU)
    phi = (0.83 + ii * 2.399963229728653) % (2.0 * np.pi)
    sin_phi, cos_phi = np.sin(phi), np.cos(phi)
    tan_e = np.sqrt(np.maximum(0.0, 1.0 - mu * mu)) / mu
    sec_e = 1.0 / mu
    xx, zz = np.meshgrid(np.arange(gw, dtype=np.float32),
                         np.arange(gh, dtype=np.float32))
    accum = np.zeros((gh, gw), dtype=np.float32)
    for k in range(n_dir):
        tau = np.zeros((gh, gw), dtype=np.float32)
        for li in range(n_layers):
            dx = float(tan_e[k] * cos_phi[k] * heights[li] / cell)
            dz = float(tan_e[k] * sin_phi[k] * heights[li] / cell)
            tau += cv2.remap(
                taus[li], (xx + dx).astype(np.float32),
                (zz + dz).astype(np.float32), cv2.INTER_LINEAR,
                borderMode=cv2.BORDER_CONSTANT, borderValue=0.0) * float(
                    sec_e[k])
        accum += np.exp(-np.minimum(tau, 80.0))
    sky_visibility = accum / float(n_dir)
    field = (_AMBIENT_FLOOR + (1.0 - _AMBIENT_FLOOR) * sky_visibility)
    field = np.clip(field, _AMBIENT_FLOOR, 1.0).astype(np.float32)
    stats["sky_directions"] = n_dir
    stats["sky_mu_floor"] = float(_SKY_MIN_MU)
    stats["field_min"] = float(field.min())

    mapx = ((road_x - gx0) / cell).astype(np.float32)
    mapy = ((road_z - gz0) / cell).astype(np.float32)
    mapx = np.where(visible_road, mapx, -4.0).astype(np.float32)
    mapy = np.where(visible_road, mapy, -4.0).astype(np.float32)
    sampled = cv2.remap(field, mapx, mapy, cv2.INTER_LINEAR,
                        borderMode=cv2.BORDER_CONSTANT, borderValue=1.0)
    visibility = np.ones((h, w), dtype=np.float32)
    visibility[visible_road] = sampled[visible_road]
    # Never alter the car body, including its antialiased boundary.
    visibility[car_mask] = 1.0
    visibility = np.clip(np.nan_to_num(
        visibility, nan=1.0, posinf=1.0, neginf=_AMBIENT_FLOOR),
        _AMBIENT_FLOOR, 1.0).astype(np.float32)

    shadowed = visible_road & (visibility < 0.995)
    stats["shadowed_road_pixels"] = int(shadowed.sum())
    stats["min_visibility"] = float(visibility[visible_road].min()) if (
        np.any(visible_road)) else 1.0
    stats["mean_shadowed_visibility"] = (
        float(visibility[shadowed].mean()) if np.any(shadowed) else 1.0)
    return visibility, gain.astype(np.float32), stats
