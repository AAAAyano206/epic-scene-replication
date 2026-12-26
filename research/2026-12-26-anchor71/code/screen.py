"""Measured static entity snapshots for the WorldMax scheduler.

The module turns a fixed set of measured vehicle-surface points into the
``views / entities`` JSON shape consumed by the original WorldMax
``schedule.measure`` and ``schedule.overlap`` path.  It is a single static
sample per camera and it does not render a proxy world or run a language
model.

Public API
----------
``measured(xyz, part, opacity, views) -> (meta, labels)``

``xyz``      float [N, 3] world-space surface points in metres.
``part``     integer-like [N] part ids in 0..5.
``opacity``  float [N] per-point opacity (0..1).
``views``    six dicts with ``V`` [4, 4] world-to-camera, ``K`` [3, 3]
             intrinsics, synthetic ``depth`` [H, W] and ``alpha`` [H, W].
             The expected buffers are 600 x 800; the implementation reads
             the actual 2-D shape so smaller test buffers are also accepted.

Visibility is measured in camera Z, not along the viewing ray.  A point is
visible in a view when its camera-axis depth is positive, its projection is
inside the frame, the nearest pixel has alpha above 0.60, the rendered
depth differs from the point's camera Z by at most 0.038 m, and the point's
own opacity is above the measured-capture floor of 0.13.

Stable blocks are ``(part, floor(xyz / 0.22 m))`` integer voxels.  Block
labels are 1-based int32 values in lexicographic (part, x, y, z) order;
the matching WorldMax entity name is ``"p" + str(label)``.  Labels depend
only on the geometry and the part vector, never on row order, visibility,
or view order.

``meta`` is a plain JSON-serialisable dict.  Its ``views`` member is the
exact WorldMax input.  The remaining sections expose the checks the caller
needs: per-block/per-view point coverage, per-view area coverage, same-block
point visibility overlap between every pair of views, and the pairwise
WorldMax prominence-weighted Jaccard scores with the resulting predicted
boundary modes (parallel / anchor / serial).  Entity ``area`` is the
fraction of the frame covered by pixels owned by that block after a
depth-ordered splat of its visible points, so it is an approximate pixel
share rather than a point-count share.
"""

from __future__ import annotations

import json
import math

import cv2
import numpy as np

SCHEMA = "worldmax-p1-screen-entities/v1"
N_VIEWS = 6
VIEW_IDS = ("v01", "v02", "v03", "v04", "v05", "v06")

# Blocking and visibility thresholds kept from the measured capture filter.
VOXEL_EDGE_M = 0.22
DEPTH_TOLERANCE_M = 0.038
ALPHA_MIN = 0.60
# Same per-point Gaussian opacity floor used by the preceding measured capture.
OPACITY_MIN = 0.13
MIN_CAMERA_Z_M = 0.10
ENTITY_KIND = "prop"

# Original WorldMax scheduler constants (schedule.py).
KIND_WEIGHT = {"character": 3.0, "prop": 2.0, "location": 0.5, "structure": 1.0}
PROMINENCE_SCALE = 20.0
TAU_PARALLEL = 0.20
TAU_SERIAL = 0.60

# Number of decimal places used for the JSON-facing diagnostics.
AREAS_DIGITS = 10
FRACTION_DIGITS = 6


def _round(value, digits):
    """Round a Python/NumPy scalar for JSON while normalising negative zero."""
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("non-finite numeric value cannot be serialised")
    out = round(number, digits)
    return 0.0 if out == 0.0 else out


def _jsonable(value):
    """Recursively convert NumPy containers/scalars to strict JSON values."""
    if isinstance(value, dict):
        return {str(key): _jsonable(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_jsonable(item) for item in value]
    if isinstance(value, np.ndarray):
        return _jsonable(value.tolist())
    if isinstance(value, np.generic):
        return _jsonable(value.item())
    if isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError("non-finite numeric value cannot be serialised")
        return value
    if value is None or isinstance(value, (str, int, bool)):
        return value
    raise TypeError(f"unsupported JSON value type: {type(value).__name__}")


def _as_xyz(xyz):
    array = np.asarray(xyz, dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 3:
        raise ValueError("xyz must have shape [N, 3]")
    if not np.isfinite(array).all():
        raise ValueError("xyz must contain only finite values")
    return array.copy()


def _as_part(part, n):
    array = np.asarray(part)
    if array.shape != (n,):
        raise ValueError("part must have shape [N]")
    if array.dtype == np.bool_:
        raise ValueError("part must be an integer-valued vector, not bool")
    try:
        values = array.astype(np.float64)
    except (TypeError, ValueError) as exc:
        raise ValueError("part must be an integer-valued vector") from exc
    if not np.isfinite(values).all() or np.any(values != np.floor(values)):
        raise ValueError("part must contain only integers")
    values = values.astype(np.int64)
    if values.size and (values.min() < 0 or values.max() > 5):
        raise ValueError("part ids must lie in 0..5")
    return values


def _as_opacity(opacity, n):
    array = np.asarray(opacity, dtype=np.float64)
    if array.shape != (n,):
        raise ValueError("opacity must have shape [N]")
    if not np.isfinite(array).all():
        raise ValueError("opacity must contain only finite values")
    return array


def _read_views(views):
    """Validate the six camera records and return float buffers."""
    if isinstance(views, dict):
        raise TypeError("views must be a sequence of six dicts, not a dict")
    try:
        rows = list(views)
    except TypeError as exc:
        raise TypeError("views must be a sequence of six dicts") from exc
    if len(rows) != N_VIEWS:
        raise ValueError("views must have length 6")

    parsed = []
    shape = None
    for index, item in enumerate(rows):
        if not isinstance(item, dict):
            raise TypeError(f"views[{index}] must be a dict")
        missing = [key for key in ("V", "K", "depth", "alpha") if key not in item]
        if missing:
            raise KeyError(f"views[{index}] is missing {', '.join(missing)}")
        V = np.asarray(item["V"], dtype=np.float64)
        K = np.asarray(item["K"], dtype=np.float64)
        depth = np.asarray(item["depth"], dtype=np.float64)
        alpha = np.asarray(item["alpha"], dtype=np.float64)
        if V.shape != (4, 4):
            raise ValueError(f"views[{index}].V must have shape [4, 4]")
        if K.shape != (3, 3):
            raise ValueError(f"views[{index}].K must have shape [3, 3]")
        if depth.ndim != 2 or depth.shape[0] < 1 or depth.shape[1] < 1:
            raise ValueError(f"views[{index}].depth must be a non-empty 2-D map")
        if alpha.shape != depth.shape:
            raise ValueError(f"views[{index}].alpha must match depth shape")
        if not np.isfinite(V).all() or not np.isfinite(K).all():
            raise ValueError(f"views[{index}] camera matrices must be finite")
        det2 = float(K[0, 0] * K[1, 1] - K[0, 1] * K[1, 0])
        if not math.isfinite(det2) or abs(det2) <= 1e-12:
            raise ValueError(f"views[{index}].K upper-left 2x2 must be invertible")
        if shape is None:
            shape = depth.shape
        elif depth.shape != shape:
            raise ValueError("all views must share one depth/alpha shape")
        parsed.append((V, K, depth, alpha))
    return parsed, shape


def _block_labels(xyz, part):
    """Return canonical voxel labels and the block description table."""
    n = xyz.shape[0]
    if n == 0:
        return (np.zeros(0, dtype=np.int32),
                np.zeros((0,), dtype=np.int64),
                np.zeros((0, 3), dtype=np.int64),
                np.zeros((0,), dtype=np.int64))
    voxel = np.floor(xyz / VOXEL_EDGE_M).astype(np.int64)
    key = np.column_stack((part.astype(np.int64), voxel))
    unique, inverse = np.unique(key, axis=0, return_inverse=True)
    inverse = np.asarray(inverse, dtype=np.int64).reshape(-1)
    # np.unique(axis=0) sorts rows lexicographically, so block b is also the
    # canonical stable identity independent of the input row order.
    labels = (inverse + 1).astype(np.int32)
    counts = np.bincount(inverse, minlength=unique.shape[0]).astype(np.int64)
    return labels, unique[:, 0].copy(), unique[:, 1:].copy(), counts


def _project_visible(xyz, view, opacity):
    """Apply the camera and sample depth/alpha for one view.

    Returns visibility plus the projected coordinates and the measured depth
    residual.  Projection uses the homogeneous intrinsics so a skew term, if
    present, is handled.  The visibility depth test itself always uses the
    camera-axis Z coordinate.
    """
    V, K, depth, alpha = view
    rotation = V[:3, :3]
    translation = V[:3, 3]
    cam = xyz @ rotation.T + translation
    z = cam[:, 2]

    projected = cam @ K.T
    denom = projected[:, 2]
    good_denom = np.abs(denom) > 1e-12
    with np.errstate(invalid="ignore", divide="ignore"):
        u = np.where(good_denom, projected[:, 0] / denom, np.nan)
        v = np.where(good_denom, projected[:, 1] / denom, np.nan)

    finite_uv = np.isfinite(u) & np.isfinite(v)
    safe_u = np.where(finite_uv, u, -1.0)
    safe_v = np.where(finite_uv, v, -1.0)
    iu = np.floor(safe_u + 0.5).astype(np.int64)
    iv = np.floor(safe_v + 0.5).astype(np.int64)
    h, w = depth.shape
    in_frame = finite_uv & (iu >= 0) & (iu < w) & (iv >= 0) & (iv < h)

    front = np.isfinite(z) & (z > MIN_CAMERA_Z_M) & good_denom
    safe_iu = np.clip(iu, 0, w - 1)
    safe_iv = np.clip(iv, 0, h - 1)
    sampled_depth = depth[safe_iv, safe_iu]
    sampled_alpha = alpha[safe_iv, safe_iu]

    depth_error = np.abs(sampled_depth - z)
    alpha_pass = np.isfinite(sampled_alpha) & (sampled_alpha > ALPHA_MIN)
    depth_pass = np.isfinite(sampled_depth) & (depth_error <= DEPTH_TOLERANCE_M)
    opacity_pass = np.isfinite(opacity) & (opacity > OPACITY_MIN)

    candidate = front & in_frame
    visible = candidate & alpha_pass & depth_pass & opacity_pass
    return {
        "visible": visible,
        "candidate": candidate,
        "alpha_pass": candidate & alpha_pass,
        "depth_pass": candidate & alpha_pass & depth_pass,
        "front_in_frame": candidate,
        "z": z,
        "u": u,
        "v": v,
        "depth_error": depth_error,
        "alpha": alpha,
        "depth": depth,
    }


def _screen_areas(labels, n_blocks, z, u, v, focal, visible, alpha):
    """Depth-ordered voxel-footprint splats -> per-block screen fractions.

    Each visible point paints a square whose side is the projected voxel
    edge ``focal * 0.22 / camera_z``.  Painting far to near lets a nearer
    surface overwrite a farther one (a small object-less z-buffer), and the
    painted image is restricted to pixels whose supplied alpha is above the
    visibility threshold.  The resulting pixel share is the entity area
    used by WorldMax's prominence weight.
    """
    h, w = alpha.shape
    area = np.zeros(n_blocks, dtype=np.float64)
    index = np.flatnonzero(visible)
    if index.size == 0 or n_blocks == 0:
        return area

    z_vis = z[index]
    u_vis = u[index]
    v_vis = v[index]
    label_vis = labels[index].astype(np.int64)
    order = np.lexsort((label_vis, -z_vis))
    owner = np.zeros((h, w), dtype=np.int32)
    center_u = np.floor(u_vis + 0.5).astype(np.int64)
    center_v = np.floor(v_vis + 0.5).astype(np.int64)
    max_side = 2 * max(h, w)

    for position in order:
        point_z = float(z_vis[position])
        side = int(round(focal * VOXEL_EDGE_M / point_z))
        side = 1 if side < 1 else (max_side if side > max_side else side)
        x0 = int(center_u[position]) - side // 2
        y0 = int(center_v[position]) - side // 2
        cv2.rectangle(owner, (x0, y0), (x0 + side - 1, y0 + side - 1),
                      int(label_vis[position]), thickness=-1)

    alpha_ok = np.isfinite(alpha) & (alpha > ALPHA_MIN)
    owner[~alpha_ok] = 0
    counts = np.bincount(owner.reshape(-1), minlength=n_blocks + 1)
    area[:] = counts[1:n_blocks + 1].astype(np.float64) / float(h * w)
    return area


def _entity_rows(block_visible, block_area, n_blocks, pixel_count):
    """Build one WorldMax view's visible entities, ordered by stable label."""
    rows = []
    for block in np.flatnonzero(block_visible > 0):
        block_index = int(block)
        entity_area = float(block_area[block_index])
        if entity_area <= 0.0:
            # A deeply occluded but depth-validated block can lose a splat
            # entirely in the painter pass.  Keep it visible with one pixel.
            entity_area = 1.0 / float(pixel_count)
        rows.append({
            "name": f"p{block_index + 1}",
            "area": _round(entity_area, AREAS_DIGITS),
            "visible": True,
            "kind": ENTITY_KIND,
        })
    return rows


def _weight(area):
    return KIND_WEIGHT.get(ENTITY_KIND, 1.0) * (
        1.0 + math.log1p(max(0.0, float(area)) * PROMINENCE_SCALE)
    )


def _pair_overlap(before, after):
    """Mirror worldmax.agents.video_producer.schedule.overlap for one pair."""
    before_map = {row["name"]: row for row in before}
    after_map = {row["name"]: row for row in after}
    shared = sorted(set(before_map) & set(after_map))
    only_before = sorted(set(before_map) - set(after_map))
    only_after = sorted(set(after_map) - set(before_map))

    def weight(name):
        area = max(float(before_map.get(name, {}).get("area", 0.0)),
                   float(after_map.get(name, {}).get("area", 0.0)))
        return _weight(area)

    numerator = sum(weight(name) for name in shared)
    denominator = sum(weight(name) for name in
                      (set(before_map) | set(after_map))) or 1.0
    return {
        "score": _round(numerator / denominator, 4),
        "shared": shared,
        "only_before": only_before,
        "only_after": only_after,
    }


def _mode(score):
    if score >= TAU_SERIAL:
        return "serial"
    if score <= TAU_PARALLEL:
        return "parallel"
    return "anchor"


def _role(mode):
    if mode == "serial":
        return "align"
    if mode == "anchor":
        return "reference"
    return None


def measured(xyz, part, opacity, views):
    """Measure WorldMax static entity visibility from a vehicle point set.

    Returns ``(meta, labels)`` where ``labels`` is an int32 [N] array whose
    values match the numeric suffix of the corresponding entity name, and
    ``meta["views"]`` is a list of six ``{"id": "vNN", "entities": [...]}``
    objects suitable for the original WorldMax scheduler.  Only blocks with
    at least one visible point are listed in a view.
    """
    points = _as_xyz(xyz)
    n = points.shape[0]
    part_ids = _as_part(part, n)
    opacity_values = _as_opacity(opacity, n)
    camera_views, image_shape = _read_views(views)
    h, w = image_shape

    labels, block_part, block_voxel, block_counts = _block_labels(points, part_ids)
    n_blocks = block_counts.shape[0]

    visible_matrix = np.zeros((N_VIEWS, n), dtype=bool)
    visible_counts = np.zeros((n_blocks, N_VIEWS), dtype=np.int64)
    area_matrix = np.zeros((n_blocks, N_VIEWS), dtype=np.float64)
    view_stats = []

    for view_index, view in enumerate(camera_views):
        result = _project_visible(points, view, opacity_values)
        visible = result["visible"]
        visible_matrix[view_index] = visible
        V, K, depth, alpha = view
        focal = math.sqrt(abs(float(K[0, 0] * K[1, 1] - K[0, 1] * K[1, 0])))
        focal = focal if focal > 1e-9 else float(max(K[0, 0], K[1, 1], 1.0))
        areas = _screen_areas(labels, n_blocks, result["z"], result["u"],
                              result["v"], focal, visible, alpha)

        if visible.any():
            counts = np.bincount(labels[visible] - 1,
                                 minlength=n_blocks).astype(np.int64)
        else:
            counts = np.zeros(n_blocks, dtype=np.int64)
        visible_counts[:, view_index] = counts
        area_matrix[:, view_index] = areas

        errors = result["depth_error"][visible]
        error_stats = {
            "mean": (_round(errors.mean(), 6) if errors.size else None),
            "max": (_round(errors.max(), 6) if errors.size else None),
            "tolerance_m": DEPTH_TOLERANCE_M,
        }
        alpha_foreground = (np.isfinite(alpha) & (alpha > ALPHA_MIN)).mean()
        blocks_visible = int(np.count_nonzero(counts > 0))
        stats = {
            "id": VIEW_IDS[view_index],
            "points": int(n),
            "in_frustum_points": int(result["front_in_frame"].sum()),
            "alpha_pass_points": int(result["alpha_pass"].sum()),
            "depth_pass_points": int(result["depth_pass"].sum()),
            "visible_points": int(visible.sum()),
            "visible_point_fraction": _round(visible.sum() / n if n else 0.0,
                                             FRACTION_DIGITS),
            "visible_blocks": blocks_visible,
            "visible_block_fraction": _round(blocks_visible / n_blocks
                                             if n_blocks else 0.0,
                                             FRACTION_DIGITS),
            "alpha_foreground_fraction": _round(alpha_foreground, FRACTION_DIGITS),
            "entity_screen_area_sum": _round(areas.sum(), FRACTION_DIGITS),
            "depth_error_m": error_stats,
            "opacity_rejected_points": int(
                (result["depth_pass"] & ~result["visible"]).sum()
            ),
        }
        view_stats.append(stats)

    block_visible_fraction = np.divide(
        visible_counts.astype(np.float64),
        block_counts[:, None].astype(np.float64),
        out=np.zeros((n_blocks, N_VIEWS), dtype=np.float64),
        where=block_counts[:, None] > 0,
    )

    entities_by_view = []
    for view_index in range(N_VIEWS):
        rows = _entity_rows(visible_counts[:, view_index],
                            area_matrix[:, view_index], n_blocks, h * w)
        view_stats[view_index]["entity_screen_area_sum"] = _round(
            sum(row["area"] for row in rows), FRACTION_DIGITS
        )
        entities_by_view.append(rows)

    views_payload = [
        {"id": VIEW_IDS[index], "entities": entities_by_view[index]}
        for index in range(N_VIEWS)
    ]

    # Same-block point visibility overlap (pooled point identity).
    visible_int = visible_matrix.astype(np.int64)
    intersection = visible_int @ visible_int.T
    per_view_counts = visible_int.sum(axis=1)
    union = (per_view_counts[:, None] + per_view_counts[None, :]
             - intersection)
    point_jaccard = np.zeros_like(intersection, dtype=np.float64)
    nonzero = union > 0
    point_jaccard[nonzero] = (intersection[nonzero] / union[nonzero])

    # Per-block overlap for the caller's same-block surface check.  A block
    # contributes its point Jaccard only when at least one of the pair sees
    # part of that block.
    block_order = np.argsort(labels, kind="stable")
    block_offsets = np.concatenate(([0], np.cumsum(block_counts)))
    block_jaccard_sum = np.zeros((N_VIEWS, N_VIEWS), dtype=np.float64)
    block_jaccard_n = np.zeros((N_VIEWS, N_VIEWS), dtype=np.int64)
    for block_index in range(n_blocks):
        rows = block_order[block_offsets[block_index]:block_offsets[block_index + 1]]
        block_vis = visible_int[:, rows]
        block_inter = block_vis @ block_vis.T
        block_count = block_vis.sum(axis=1)
        block_union = (block_count[:, None] + block_count[None, :]
                       - block_inter)
        valid = block_union > 0
        block_jaccard_sum[valid] += (block_inter[valid] /
                                     block_union[valid].astype(np.float64))
        block_jaccard_n[valid] += 1
    mean_block_jaccard = np.zeros_like(block_jaccard_sum)
    has_block = block_jaccard_n > 0
    mean_block_jaccard[has_block] = (block_jaccard_sum[has_block] /
                                     block_jaccard_n[has_block])

    pair_shared_blocks = np.zeros((N_VIEWS, N_VIEWS), dtype=np.int64)
    for i in range(N_VIEWS):
        for j in range(N_VIEWS):
            pair_shared_blocks[i, j] = int(np.count_nonzero(
                visible_counts[:, i] * visible_counts[:, j] > 0))
    pair_iou_blocks = np.zeros((N_VIEWS, N_VIEWS), dtype=np.float64)
    for i in range(N_VIEWS):
        for j in range(N_VIEWS):
            union_blocks = ((visible_counts[:, i] > 0) |
                            (visible_counts[:, j] > 0))
            denominator = int(union_blocks.sum())
            pair_iou_blocks[i, j] = (
                pair_shared_blocks[i, j] / denominator if denominator else 0.0
            )

    # WorldMax predicted dependencies.  Consecutive views are the ordered
    # boundaries used by schedule.plan; all 15 view pairs are also reported.
    ordered = []
    for index in range(N_VIEWS - 1):
        overlap = _pair_overlap(entities_by_view[index],
                                entities_by_view[index + 1])
        mode = _mode(overlap["score"])
        ordered.append({
            "before": VIEW_IDS[index],
            "after": VIEW_IDS[index + 1],
            "before_index": index,
            "after_index": index + 1,
            "score": overlap["score"],
            "mode": mode,
            "role": _role(mode),
            "shared": overlap["shared"],
            "only_before": overlap["only_before"],
            "only_after": overlap["only_after"],
        })
    all_pairs = []
    pair_scores = np.zeros((N_VIEWS, N_VIEWS), dtype=np.float64)
    pair_mode_matrix = [[None] * N_VIEWS for _ in range(N_VIEWS)]
    for i in range(N_VIEWS):
        pair_scores[i, i] = 1.0
        pair_mode_matrix[i][i] = "self"
        for j in range(i + 1, N_VIEWS):
            overlap = _pair_overlap(entities_by_view[i], entities_by_view[j])
            mode = _mode(overlap["score"])
            pair_scores[i, j] = overlap["score"]
            pair_scores[j, i] = overlap["score"]
            pair_mode_matrix[i][j] = mode
            pair_mode_matrix[j][i] = mode
            all_pairs.append({
                "views": [VIEW_IDS[i], VIEW_IDS[j]],
                "view_indices": [i, j],
                "score": overlap["score"],
                "mode": mode,
                "shared_count": len(overlap["shared"]),
                "shared": overlap["shared"],
                "only_first": overlap["only_before"],
                "only_second": overlap["only_after"],
            })
    boundary_modes = [row["mode"] for row in ordered]
    ordered_counts = {
        "parallel": boundary_modes.count("parallel"),
        "anchor": boundary_modes.count("anchor"),
        "serial": boundary_modes.count("serial"),
    }
    pair_modes = [row["mode"] for row in all_pairs]
    pairwise_counts = {
        "parallel": pair_modes.count("parallel"),
        "anchor": pair_modes.count("anchor"),
        "serial": pair_modes.count("serial"),
    }
    anchor_edges = [
        {"before": row["before"], "after": row["after"],
         "boundary_index": index, "score": row["score"]}
        for index, row in enumerate(ordered)
        if row["mode"] == "anchor"
    ]

    warnings = []
    if n == 0:
        warnings.append("empty point set: no entities can be measured")
    elif n_blocks <= 1:
        warnings.append("only one spatial block: blocking may be too coarse")
    elif n_blocks == n:
        warnings.append("every point is its own block: blocking may be too fine")
    if n_blocks and (block_counts == 1).any():
        singleton = int(np.count_nonzero(block_counts == 1))
        warnings.append("%d block(s) contain a single point" % singleton)

    blocks_payload = {
        "label": list(range(1, n_blocks + 1)),
        "name": [f"p{index}" for index in range(1, n_blocks + 1)],
        "part": [int(x) for x in block_part],
        "voxel": [[int(c) for c in row] for row in block_voxel],
        "n_points": [int(x) for x in block_counts],
        "visible_points": visible_counts.tolist(),
        "visible_fraction": block_visible_fraction.round(FRACTION_DIGITS).tolist(),
        "screen_area": area_matrix.round(AREAS_DIGITS).tolist(),
        "visible_in_views": [int(row) for row in (visible_counts > 0).sum(1)],
    }

    same_block_visibility = {
        "definition": (
            "per-block, per-view point visibility: visible_points[b][v] / "
            "n_points[b]; the pair matrices count the same physical points "
            "that are visible in both views (pooled Jaccard) and average "
            "per-block Jaccard over blocks seen by at least one view of "
            "the pair"
        ),
        "visible_points_by_view": [int(x) for x in per_view_counts],
        "point_intersection": intersection.astype(int).tolist(),
        "point_union": union.astype(int).tolist(),
        "point_jaccard": point_jaccard.round(FRACTION_DIGITS).tolist(),
        "block_jaccard_mean": mean_block_jaccard.round(FRACTION_DIGITS).tolist(),
        "block_jaccard_blocks": block_jaccard_n.astype(int).tolist(),
        "shared_block_count": pair_shared_blocks.astype(int).tolist(),
        "block_set_jaccard": pair_iou_blocks.round(FRACTION_DIGITS).tolist(),
        "note": (
            "point union includes points belonging to blocks that only one "
            "view sees, so a low value means the block's visible surface is "
            "not shared even when the block entity is shared"
        ),
    }

    coverage = {
        "per_view": view_stats,
        "per_block_visible_fraction": block_visible_fraction.round(
            FRACTION_DIGITS).tolist(),
        "per_block_screen_area": area_matrix.round(AREAS_DIGITS).tolist(),
        "entity_screen_area_sum": [s["entity_screen_area_sum"] for s in view_stats],
        "alpha_foreground_fraction": [s["alpha_foreground_fraction"]
                                       for s in view_stats],
        "definition": (
            "visible_fraction is visible points of the block divided by all "
            "points in that block for that view; screen_area is entity pixel "
            "share; entity_screen_area_sum / alpha_foreground_fraction is a "
            "independent check that the block areas track the supplied masks"
        ),
    }

    predicted_dependencies = {
        "constants": {
            "kind_weight": KIND_WEIGHT[ENTITY_KIND],
            "prominence_scale": PROMINENCE_SCALE,
            "weight": "kind_weight * (1 + log1p(20 * max(area_a, area_b)))",
            "tau_parallel": TAU_PARALLEL,
            "tau_serial": TAU_SERIAL,
            "mode_rule": ("parallel <= 0.20, anchor (0.20, 0.60), "
                          "serial >= 0.60"),
            "presence": ("one static sample per view, so a visible entity "
                         "is present with fraction 1.0"),
        },
        "ordered": ordered,
        "ordered_counts": ordered_counts,
        "anchor_edges": anchor_edges,
        "anchor_edge_count": len(anchor_edges),
        "all_pairs": all_pairs,
        "pair_scores": pair_scores.round(4).tolist(),
        "pair_mode_matrix": pair_mode_matrix,
        "pairwise_counts": pairwise_counts,
        "note": (
            "predicted only: original schedule.plan evaluates adjacent "
            "views through its real sample_entities path; anchor and serial "
            "boundaries both advance a wave and both request a reference"
        ),
    }

    meta = {
        "schema": SCHEMA,
        "views": views_payload,
        "counts": {
            "points": int(n),
            "blocks": int(n_blocks),
            "views": N_VIEWS,
            "visible_point_view_pairs": int(visible_matrix.sum()),
            "visible_blocks_somewhere": int(
                np.count_nonzero(visible_counts.sum(axis=1) > 0)
            ),
            "singleton_blocks": int(np.count_nonzero(block_counts == 1))
            if n_blocks else 0,
            "max_block_points": int(block_counts.max()) if n_blocks else 0,
            "mean_points_per_block": (
                _round(n / n_blocks, 4) if n_blocks else 0.0
            ),
        },
        "blocking": {
            "voxel_edge_m": VOXEL_EDGE_M,
            "rule": ("label = 1 + lexicographic rank of unique integer "
                     "(part, floor(xyz / voxel_edge_m)) triples"),
            "name_rule": "entity name = 'p' + str(int32 label)",
            "label_dtype": "int32",
            "bounds": "floor; axis-aligned metre voxels in the shared world frame",
        },
        "visibility": {
         "rule": ("camera-axis Z > 0.10 m, rounded projection inside the "
                     "image, sampled alpha > 0.60, |rendered depth - camera "
                     "Z| <= 0.038 m, per-point opacity > 0.13"),
            "depth_tolerance_m": DEPTH_TOLERANCE_M,
            "alpha_min": ALPHA_MIN,
            "opacity_min": OPACITY_MIN,
            "min_camera_z_m": MIN_CAMERA_Z_M,
            "depth_axis": "camera-axis Z (planar depth, not ray length)",
            "pixel_index": "floor(projected coordinate + 0.5), then bounds check",
            "image_height": int(h),
            "image_width": int(w),
            "uses_real_V_K": True,
        },
        "area": {
            "definition": ("per-block pixel share: depth-ordered square "
                           "splats of voxel edge projected at each visible "
                           "point, limited to alpha > 0.60 pixels, divided "
                           "by H*W"),
            "voxel_footprint_pixels": "round(focal * 0.22 / camera_z)",
            "entity_area_type": "fraction of frame in [0, 1]",
        },
        "entity_kind": ENTITY_KIND,
        "view_stats": view_stats,
        "blocks": blocks_payload,
        "coverage": coverage,
        "same_block_visibility": same_block_visibility,
        "predicted_dependencies": predicted_dependencies,
        "predicted_anchor_edges": len(anchor_edges),
        "warnings": warnings,
    }
    meta = _jsonable(meta)
    # Fail here rather than at a caller's JSON write if anything non-JSON crept in.
    json.dumps(meta, allow_nan=False)
    return meta, labels
