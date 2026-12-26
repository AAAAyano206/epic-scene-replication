"""Static six-view world state and visibility dependency graph for one vehicle.

Reference method
----------------
WorldMax: Agentic Long Video Generation from a Code World,
arXiv:2612.25832v1, Section 3.3 and Appendix B.  WorldMax samples, near
adjacent-shot boundaries, unoccluded entity visibility and projected bounding
box screen coverage.  It builds a prominence-weighted Jaccard overlap with
category weights, classifies each cut as parallel / anchor / serial at
thresholds 0.20 / 0.60, and schedules the shot chain in execution waves.
Anchor and serial cuts also receive a generated last-frame reference.

Static P1 adaptation
--------------------
This module has one static sample per camera.  A part_id group is an entity,
and the supplied per-point visible flag is its visibility (no raycast is
performed here).  "Coverage" is the fraction of a part's points visible in a
view, while "area share" is the part's share of all points visible in that
view; the latter is the point-count stand-in for projected screen coverage.
Parts have no semantic category labels, so every category weight is 1.0.  A
part is present when at least one of its points is visible in the single
static sample.  Pairwise overlap is the WorldMax-style weighted Jaccard over
present parts, with weight

    1.0 + ln(1 + 20 * max(area_share_i, area_share_j)).

The threshold modes match the paper.  Because six camera views need not be a
film sequence, all 15 pairs are reported as an undirected overlap relation.
The dependency graph orients those edges from lower to higher view index only
as a canonical static convention; its waves are longest-path levels.  A
separate worldmax_chain section applies the paper's linear, adjacent-cut wave
rule (Eq. 8) to view order 0,1,2,3,4,5.  No temporal sampling, frame
references, rendering, proxy video, prompt, or video generation is produced.

Stable identity
---------------
Points are matched by a SHA-256 token derived from uid, part_id, world-space
coordinates rounded to 1e-6 m, and a duplicate occurrence index.  Image-space
position, visibility pattern, and input row index are not part of the token.
Rows are put in a canonical content order, so row permutations leave point
tokens, per-view identity digests, and all aggregate overlaps unchanged.
The 4x4 cameras are used for camera-centre, forward-axis, rotation, and
camera-depth diagnostics only; they never rewrite the supplied visibility.

Only numpy and the Python standard library are used.  build() returns plain
Python objects (dict/list/int/float/bool/None) that json.dumps can serialize.
"""

from __future__ import annotations

import hashlib
import json

import numpy as np


SCHEMA = "worldmax-p1-static-six-view/v1"
N_VIEWS = 6
TAU_PARALLEL = 0.20
TAU_SERIAL = 0.60
PROMINENCE_SCALE = 20.0
CATEGORY_WEIGHT = 1.0
IDENTITY_DECIMALS = 6
IDENTITY_QUANT_M = 10.0 ** (-IDENTITY_DECIMALS)
TOKEN_HEX = 16
MAX_TOP_SHARED_PARTS = 8


def _round(value, digits=12):
    """Return a JSON-safe Python float, normalising negative zero."""
    value = round(float(value), digits)
    return 0.0 if value == 0.0 else value


def _float_matrix(matrix):
    return [[_round(x) for x in row] for row in np.asarray(matrix)]


def _int_matrix(matrix):
    return [[int(x) for x in row] for row in np.asarray(matrix)]


def _as_xyz(xyz):
    array = np.asarray(xyz, dtype=np.float64)
    if array.ndim != 2 or array.shape[1] != 3:
        raise ValueError("xyz must have shape [N, 3]")
    if not np.isfinite(array).all():
        raise ValueError("xyz must contain only finite values")
    array = array.copy()
    # +0.0 and -0.0 are the same world point for identity purposes.
    array[array == 0.0] = 0.0
    return array


def _as_visible(visible, n):
    array = np.asarray(visible)
    if array.shape != (N_VIEWS, n):
        raise ValueError("visible must have shape [6, N]")
    if array.dtype == np.bool_:
        return array.copy()
    if not np.issubdtype(array.dtype, np.number):
        raise ValueError("visible must be bool (or numeric 0/1)")
    if not np.isfinite(array).all() or np.any((array != 0) & (array != 1)):
        raise ValueError("visible must be bool or contain only 0/1")
    return array.astype(bool)


def _as_part_id(part_id, n):
    array = np.asarray(part_id)
    if array.ndim != 1 or array.shape[0] != n:
        raise ValueError("part_id must have shape [N]")
    if array.dtype == np.bool_:
        raise ValueError("part_id must contain integers, not bool")
    info = np.iinfo(np.int64)
    if np.issubdtype(array.dtype, np.integer):
        if array.size:
            if int(array.min()) < info.min or int(array.max()) > info.max:
                raise ValueError("part_id values must fit signed int64")
        return array.astype(np.int64)
    if np.issubdtype(array.dtype, np.floating):
        if not np.isfinite(array).all():
            raise ValueError("part_id must contain only finite integers")
        if array.size and (np.any(array != np.floor(array))
                           or float(array.min()) < info.min
                           or float(array.max()) > info.max):
            raise ValueError("part_id must contain signed int64 integers")
        return array.astype(np.int64)
    raise ValueError("part_id must be an integer numpy array")


def _as_cameras(cameras):
    array = np.asarray(cameras, dtype=np.float64)
    if array.shape != (N_VIEWS, 4, 4):
        raise ValueError("cameras must have shape [6, 4, 4]")
    if not np.isfinite(array).all():
        raise ValueError("cameras must contain only finite values")
    return array.copy()


def _mode(overlap):
    if overlap <= TAU_PARALLEL:
        return "parallel"
    if overlap < TAU_SERIAL:
        return "anchor"
    return "serial"


def _sha256_hex(*chunks):
    digest = hashlib.sha256()
    for chunk in chunks:
        digest.update(chunk)
    return digest.hexdigest()


def _canonical_points(xyz, visible, part_index):
    """Canonicalise row order and return content-derived point digests."""
    n = len(xyz)
    rounded = np.round(xyz, decimals=IDENTITY_DECIMALS)
    rounded[rounded == 0.0] = 0.0

    vis_code = np.zeros(n, dtype=np.uint8)
    for view in range(N_VIEWS):
        vis_code |= visible[view].astype(np.uint8) << np.uint8(view)

    if n:
        # Last key is primary.  Rounded coordinates define the shared identity
        # cell; exact coordinates and the visibility mask only break ties.
        order = np.lexsort((
            vis_code,
            xyz[:, 2], xyz[:, 1], xyz[:, 0],
            rounded[:, 2], rounded[:, 1], rounded[:, 0],
            part_index,
        ))
    else:
        order = np.empty(0, dtype=np.int64)

    part_sorted = part_index[order].astype(np.int64)
    rounded_sorted = rounded[order].astype(np.float64)
    xyz_sorted = xyz[order]
    visible_sorted = visible[:, order]
    vis_code_sorted = vis_code[order]

    if n:
        new_group = np.empty(n, dtype=bool)
        new_group[0] = True
        if n > 1:
            new_group[1:] = (
                (part_sorted[1:] != part_sorted[:-1])
                | np.any(rounded_sorted[1:] != rounded_sorted[:-1], axis=1)
            )
        group_start = np.maximum.accumulate(
            np.where(new_group, np.arange(n, dtype=np.int64), 0))
        occurrence = np.arange(n, dtype=np.int64) - group_start
    else:
        occurrence = np.empty(0, dtype=np.int64)

    return {
        "order": order,
        "part": part_sorted,
        "rounded": rounded_sorted,
        "xyz": xyz_sorted,
        "visible": visible_sorted,
        "vis_code": vis_code_sorted,
        "occurrence": occurrence,
    }


def _point_identity(uid, canonical):
    """Build per-point tokens and both set-level SHA-256 digests."""
    n = len(canonical["part"])
    part_little = canonical["part"].astype("<i8").tobytes()
    xyz_little = canonical["rounded"].astype("<f8").tobytes()
    occurrence_little = canonical["occurrence"].astype("<i8").tobytes()
    prefix = uid.encode("utf-8") + b"\x00"

    full_digests = []
    tokens = []
    for i in range(n):
        digest = hashlib.sha256(prefix)
        digest.update(part_little[8 * i:8 * i + 8])
        digest.update(xyz_little[24 * i:24 * i + 24])
        digest.update(occurrence_little[8 * i:8 * i + 8])
        raw = digest.digest()
        full_digests.append(raw)
        tokens.append(raw.hex()[:TOKEN_HEX])

    overall = hashlib.sha256()
    for raw in sorted(full_digests):
        overall.update(raw)

    view_digests = []
    for view in range(N_VIEWS):
        selected = np.flatnonzero(canonical["visible"][view])
        selected_raw = sorted(full_digests[i] for i in selected)
        view_digest = hashlib.sha256()
        for raw in selected_raw:
            view_digest.update(raw)
        view_digests.append(view_digest.hexdigest())

    return {
        "point_token_algorithm": (
            "sha256(uid + NUL + part_id<little int64> + "
            "round(xyz, 6)<little float64 x3> + duplicate_occurrence<little int64>); "
            "hex prefix " + str(TOKEN_HEX) + " chars"
        ),
        "identity_quantization_m": IDENTITY_QUANT_M,
        "uid_sha256": _sha256_hex(uid.encode("utf-8")),
        "point_identity_sha256": overall.hexdigest(),
        "view_visible_identity_sha256": view_digests,
        "point_tokens_canonical_order": tokens,
        "canonical_input_index": [int(i) for i in canonical["order"]],
        "visible_bitmask_canonical_order": [
            int(x) for x in canonical["vis_code"]
        ],
        "canonical_order": (
            "part_id, rounded world xyz, exact world xyz, visibility bitmask; "
            "duplicate points with the same part_id and rounded xyz receive "
            "successive occurrence indices"
        ),
        "row_order_invariant": True,
    }


def build(uid, xyz, visible, part_id, cameras):
    """Build a JSON-serializable static world state and dependency graph.

    Parameters
    ----------
    uid : str
        Identifier for the single vehicle.  It is part of every point token.
    xyz : array-like [N, 3]
        True shared surface points in one world coordinate frame (metres).
    visible : array-like [6, N] bool
        Per-view point visibility supplied by the caller.  Each view is one
        static sample; world.py does not cast occlusion rays.
    part_id : array-like [N] int
        Part label for each point.  Labels need not be consecutive or positive.
    cameras : array-like [6, 4, 4]
        World-to-camera matrices, with p_camera = R @ p_world + t.  They are
        used for camera diagnostics, not to replace ``visible``.

    Returns
    -------
    dict
        Plain Python data suitable for json.dumps(..., allow_nan=False).
        Part-order matrices are indexed by :attr:`part_coverage.part_ids`;
        all six-by-six matrices are indexed by view number 0..5.
    """
    if not isinstance(uid, str) or uid == "":
        raise ValueError("uid must be a non-empty string")

    xyz_array = _as_xyz(xyz)
    n = len(xyz_array)
    visible_array = _as_visible(visible, n)
    part_array = _as_part_id(part_id, n)
    camera_array = _as_cameras(cameras)

    part_ids = np.unique(part_array)
    n_parts = len(part_ids)
    part_index = (np.searchsorted(part_ids, part_array).astype(np.int64)
                  if n else np.empty(0, dtype=np.int64))

    canonical = _canonical_points(xyz_array, visible_array, part_index)
    identity = _point_identity(uid, canonical)

    points = canonical["xyz"]
    visible = canonical["visible"]
    part_index = canonical["part"]
    part_ids = np.sort(part_ids).astype(np.int64)

    part_counts = np.bincount(part_index, minlength=n_parts).astype(np.int64)
    visible_counts = np.zeros((N_VIEWS, n_parts), dtype=np.int64)
    for view in range(N_VIEWS):
        visible_counts[view] = np.bincount(
            part_index[visible[view]], minlength=n_parts
        ).astype(np.int64)
    visible_totals = visible_counts.sum(axis=1)
    visible_totals_safe = np.maximum(visible_totals, 1)

    coverage = np.zeros((N_VIEWS, n_parts), dtype=np.float64)
    area_share = np.zeros((N_VIEWS, n_parts), dtype=np.float64)
    if n_parts:
        coverage = visible_counts / np.maximum(part_counts[None, :], 1)
        area_share = visible_counts / visible_totals_safe[:, None]
    present = visible_counts > 0

    # Same-point overlap uses the actual shared row identities after the
    # canonical content sort, never a per-camera rank or image coordinate.
    visible_int = visible.astype(np.int64)
    intersections = visible_int @ visible_int.T
    unions = visible_totals[:, None] + visible_totals[None, :] - intersections
    point_jaccard = np.zeros((N_VIEWS, N_VIEWS), dtype=np.float64)
    np.divide(intersections, unions, out=point_jaccard, where=unions > 0)
    np.fill_diagonal(point_jaccard,
                     np.where(visible_totals > 0, 1.0, 0.0))

    # Pairwise prominence-weighted part overlap (static counterpart of the
    # WorldMax main-paper Eq. 6).  All parts have category weight 1.0.
    weighted_overlap = np.zeros((N_VIEWS, N_VIEWS), dtype=np.float64)
    unweighted_overlap = np.zeros((N_VIEWS, N_VIEWS), dtype=np.float64)
    pair_modes = [["parallel"] * N_VIEWS for _ in range(N_VIEWS)]
    depends = np.zeros((N_VIEWS, N_VIEWS), dtype=bool)
    pairs = []

    for i in range(N_VIEWS):
        for j in range(i, N_VIEWS):
            union_mask = present[i] | present[j]
            inter_mask = present[i] & present[j]
            weight = CATEGORY_WEIGHT * (
                1.0 + np.log1p(
                    PROMINENCE_SCALE * np.maximum(area_share[i], area_share[j])
                )
            )
            denominator = float(weight[union_mask].sum())
            numerator = float(weight[inter_mask].sum())
            overlap = numerator / denominator if denominator > 0.0 else 0.0
            n_union = int(union_mask.sum())
            unweighted = (float(inter_mask.sum()) / n_union
                          if n_union else 0.0)
            weighted_overlap[i, j] = weighted_overlap[j, i] = overlap
            unweighted_overlap[i, j] = unweighted_overlap[j, i] = unweighted
            mode = _mode(overlap)
            pair_modes[i][j] = pair_modes[j][i] = mode

            if i == j:
                continue

            edge = overlap > TAU_PARALLEL
            depends[i, j] = depends[j, i] = edge
            shared_mask = present[i] & present[j]
            shared_indices = np.flatnonzero(shared_mask)
            part_intersection = np.bincount(
                part_index[visible[i] & visible[j]], minlength=n_parts
            ).astype(np.int64)
            part_union = (visible_counts[i] + visible_counts[j]
                          - part_intersection)
            top_parts = []
            if shared_indices.size:
                shared_weight = weight[shared_indices]
                top_order = np.argsort(-shared_weight, kind="stable")
                for local in top_order[:MAX_TOP_SHARED_PARTS]:
                    k = int(shared_indices[local])
                    top_parts.append({
                        "part_id": int(part_ids[k]),
                        "weight": _round(weight[k]),
                        "shared_visible_points": int(part_intersection[k]),
                        "point_jaccard_within_part": _round(
                            part_intersection[k] / part_union[k]
                        ) if part_union[k] else 0.0,
                    })

            pairs.append({
                "views": [int(i), int(j)],
                "same_point_intersection": int(intersections[i, j]),
                "same_point_union": int(unions[i, j]),
                "same_point_jaccard": _round(point_jaccard[i, j]),
                "part_presence_jaccard": _round(unweighted),
                "prominence_weighted_jaccard": _round(overlap),
                "weight_sum_intersection": _round(numerator),
                "weight_sum_union": _round(denominator),
                "n_present_parts_in_either_view": n_union,
                "n_shared_parts": int(shared_indices.size),
                "top_shared_parts": top_parts,
                "mode": mode,
                "depends": bool(edge),
            })

    edges = []
    for pair in pairs:
        if pair["depends"]:
            i, j = pair["views"]
            edges.append({
                "from": int(i),
                "to": int(j),
                "mode": pair["mode"],
                "prominence_weighted_jaccard":
                    pair["prominence_weighted_jaccard"],
            })

    # Static canonical DAG: only the pair overlap creates an edge and the
    # lower view index is the predecessor by convention, not by time.
    dag_waves = [0] * N_VIEWS
    for j in range(N_VIEWS):
        predecessors = [i for i in range(j) if depends[i, j]]
        if predecessors:
            dag_waves[j] = max(dag_waves[i] + 1 for i in predecessors)

    # Paper-faithful Eq. 8 applied to the ordered camera list.  Only adjacent
    # cuts participate, and a parallel cut resets the next wave to zero.
    chain_overlap = [float(weighted_overlap[k, k + 1])
                     for k in range(N_VIEWS - 1)]
    chain_modes = [pair_modes[k][k + 1] for k in range(N_VIEWS - 1)]
    chain_waves = [0] * N_VIEWS
    for k in range(1, N_VIEWS):
        chain_waves[k] = (chain_waves[k - 1] + 1
                          if chain_modes[k - 1] != "parallel" else 0)

    world_state = {
        "n_points": int(n),
        "n_parts": int(n_parts),
        "part_ids": [int(x) for x in part_ids],
        "part_point_counts": [int(x) for x in part_counts],
        "bounds_min_m": ([_round(x) for x in points.min(axis=0)]
                         if n else None),
        "bounds_max_m": ([_round(x) for x in points.max(axis=0)]
                         if n else None),
        "extent_m": ([_round(x) for x in (points.max(axis=0) - points.min(axis=0))]
                     if n else None),
        "centroid_m": ([_round(x) for x in points.mean(axis=0)]
                       if n else None),
        "coordinate_frame": "caller-supplied shared world frame",
        "static_frames": 1,
        "n_views": N_VIEWS,
        "empty": bool(n == 0),
    }

    bottom_target = np.array([0.0, 0.0, 0.0, 1.0])
    warnings = []
    views = []
    for view in range(N_VIEWS):
        camera = camera_array[view]
        rotation = camera[:3, :3]
        translation = camera[:3, 3]
        determinant = float(np.linalg.det(rotation))
        orthonormality_error = float(
            np.max(np.abs(rotation @ rotation.T - np.eye(3)))
        )
        bottom_error = float(np.max(np.abs(camera[3] - bottom_target)))
        if abs(determinant) > 1e-12:
            try:
                centre = np.linalg.solve(rotation, -translation)
            except np.linalg.LinAlgError:
                centre = None
        else:
            centre = None
        forward_norm = float(np.linalg.norm(rotation[2]))
        forward = (rotation[2] / forward_norm
                   if forward_norm > 1e-12 else None)

        depth = points @ rotation[2] + translation[2]
        visible_depth = depth[visible[view]]
        nonpositive = int(np.count_nonzero(visible_depth <= 1e-9))
        if nonpositive:
            warnings.append(
                "view %d: %d visible point(s) are at non-positive camera depth; "
                "input visibility was kept unchanged" % (view, nonpositive)
            )
        if bottom_error > 1e-5:
            warnings.append(
                "view %d: camera bottom row differs from [0, 0, 0, 1]" % view
            )
        if orthonormality_error > 1e-5:
            warnings.append(
                "view %d: camera rotation is not orthonormal (max abs error %.3g)"
                % (view, orthonormality_error)
            )
        if abs(determinant) > 1e-12 and abs(determinant - 1.0) > 1e-5:
            warnings.append(
                "view %d: camera rotation determinant is %.9g, expected 1"
                % (view, determinant)
            )
        if visible_totals[view] == 0:
            warnings.append("view %d: no visible points in the static sample"
                            % view)

        views.append({
            "view": int(view),
            "visible_points": int(visible_totals[view]),
            "visible_fraction": _round(
                visible_totals[view] / n if n else 0.0
            ),
            "camera_center_world_m": ([_round(x) for x in centre]
                                      if centre is not None else None),
            "camera_forward_world": ([_round(x) for x in forward]
                                     if forward is not None else None),
            "camera_rotation_det": _round(determinant),
            "camera_rotation_orthonormality_error": _round(
                orthonormality_error
            ),
            "camera_bottom_row_error": _round(bottom_error),
            "visible_depth_min_m": (
                _round(visible_depth.min()) if visible_depth.size else None
            ),
            "visible_depth_median_m": (
                _round(np.median(visible_depth)) if visible_depth.size else None
            ),
            "visible_depth_max_m": (
                _round(visible_depth.max()) if visible_depth.size else None
            ),
            "visible_nonpositive_depth_count": nonpositive,
            "view_visible_identity_sha256":
                identity["view_visible_identity_sha256"][view],
        })

    pair_modes_output = [
        [("self" if i == j else pair_modes[i][j]) for j in range(N_VIEWS)]
        for i in range(N_VIEWS)
    ]
    mode_counts = {"parallel": 0, "anchor": 0, "serial": 0}
    for pair in pairs:
        mode_counts[pair["mode"]] += 1

    output = {
        "schema": SCHEMA,
        "uid": uid,
        "scope": {
            "p": "P1",
            "state": "static",
            "n_views": N_VIEWS,
            "samples_per_view": 1,
            "relation": "single vehicle, fixed shared surface points",
        },
        "method": {
            "reference": (
                "WorldMax: Agentic Long Video Generation from a Code World, "
                "arXiv:2612.25832v1, Section 3.3 and Appendix B"
            ),
            "original": (
                "WorldMax samples unoccluded visibility and projected "
                "bounding-box screen coverage in boundary time intervals of "
                "adjacent shots, builds a category-weighted prominence Jaccard "
                "over scene entities at thresholds 0.20/0.60, assigns linear "
                "shot waves, and supplies last-frame references on anchor and "
                "serial cuts."
            ),
            "static_adaptation": (
                "One static camera sample; part_id groups are entities; "
                "visibility is the supplied per-point flag; coverage is the "
                "visible fraction of a part and prominence is its share of "
                "points visible in the view; same physical points are matched "
                "by content hashes.  All 15 camera pairs form an undirected "
                "overlap relation and a canonical index-oriented dependency "
                "DAG.  A separate paper-style chain schedule over view order "
                "0..5 is also reported.  No rendering, anchor/serial frame, "
                "prompt, proxy video, or generation is performed."
            ),
            "differences_from_paper": [
                (
                    "Visibility: paper queries unoccluded entity visibility "
                    "and raycasts at boundary times; this static input "
                    "supplies per-point visibility directly."
                ),
                (
                    "Coverage: paper uses the projected entity bounding box's "
                    "screen-area fraction; here coverage is a point-count "
                    "fraction and area_share is the point-count prominence "
                    "stand-in because no intrinsics, image size, bounding "
                    "boxes, or occluding geometry are supplied."
                ),
                (
                    "Entities/categories: paper has chr/prop/str/loc entities "
                    "with category weights 3/2/1/0.5; here entities are part_id "
                    "groups with no semantic category, so every category "
                    "weight is 1.0."
                ),
                (
                    "Time/presence: paper uses M uniform boundary samples and "
                    "a 20% presence ratio; here there is one static sample and "
                    "a part is present with at least one visible point."
                ),
                (
                    "Dependency: paper only classifies adjacent temporal cuts "
                    "into a linear chain; here every camera pair is scored, "
                    "the canonical DAG is a static convention, and the chain "
                    "schedule is reported separately."
                ),
                (
                    "Output: paper drives last-frame references, prompts, and "
                    "conditional video generation; this module emits only "
                    "static world, coverage, overlap, identity, and dependency "
                    "metadata."
                ),
            ],
        },
        "constants": {
            "n_views": N_VIEWS,
            "tau_parallel": TAU_PARALLEL,
            "tau_serial": TAU_SERIAL,
            "category_weight": CATEGORY_WEIGHT,
            "prominence_scale": PROMINENCE_SCALE,
            "prominence_weight_formula": (
                "1.0 + ln(1 + 20 * max(area_share_i, area_share_j))"
            ),
            "presence_rule": "visible point count > 0 in the static sample",
            "overlap_rule": "weighted Jaccard over present part sets",
            "identity_round_decimals": IDENTITY_DECIMALS,
            "identity_quantization_m": IDENTITY_QUANT_M,
        },
        "world_state": world_state,
        "views": views,
        "part_coverage": {
            "view_ids": list(range(N_VIEWS)),
            "part_ids": [int(x) for x in part_ids],
            "part_point_counts": [int(x) for x in part_counts],
            "visible_counts": _int_matrix(visible_counts),
            "coverage_fraction": _float_matrix(coverage),
            "area_share": _float_matrix(area_share),
            "present_mask": [[bool(x) for x in row] for row in present],
            "coverage_definition": (
                "visible points of part / all points of part in the view"
            ),
            "area_share_definition": (
                "visible points of part / all visible points in the view"
            ),
        },
        "same_point_overlap": {
            "intersection": _int_matrix(intersections),
            "union": _int_matrix(unions),
            "jaccard": _float_matrix(point_jaccard),
            "definition": (
                "Jaccard of the same canonical point identities visible in "
                "each view; intersection/union counts are point counts"
            ),
        },
        "part_overlap": {
            "prominence_weighted_jaccard": _float_matrix(weighted_overlap),
            "presence_unweighted_jaccard": _float_matrix(unweighted_overlap),
            "present_mask": [[bool(x) for x in row] for row in present],
            "definition": (
                "prominence_weighted_jaccard uses present part sets and the "
                "per-pair weight in constants; presence_unweighted_jaccard "
                "uses the same sets with unit weights"
            ),
        },
        "dependencies": {
            "node_ids": list(range(N_VIEWS)),
            "thresholds": {
                "parallel_max_inclusive": TAU_PARALLEL,
                "serial_min_inclusive": TAU_SERIAL,
            },
            "mode_rule": (
                "parallel: overlap <= 0.20; anchor: 0.20 < overlap < 0.60; "
                "serial: overlap >= 0.60"
            ),
            "mode_matrix": pair_modes_output,
            "mode_counts": mode_counts,
            "pairs": pairs,
            "edges": edges,
            "edge_rule": "depends iff prominence_weighted_jaccard > 0.20",
            "orientation": (
                "canonical static convention: lower view index -> higher view "
                "index; it is not a claim of temporal order"
            ),
            "dag_waves": [int(x) for x in dag_waves],
            "dag_max_wave": int(max(dag_waves)) if dag_waves else 0,
            "dag_wave_rule": (
                "longest-path level after orienting every dependency edge from "
                "lower to higher view index"
            ),
            "worldmax_chain": {
                "order": list(range(N_VIEWS)),
                "boundary_overlap": [_round(x) for x in chain_overlap],
                "boundary_modes": chain_modes,
                "waves": [int(x) for x in chain_waves],
                "max_wave": int(max(chain_waves)) if chain_waves else 0,
                "rule": (
                    "WorldMax Eq. 8 on ordered views: next wave = previous + 1 "
                    "when the adjacent cut is anchor or serial, otherwise 0"
                ),
            },
        },
        "identity": identity,
        "warnings": warnings,
    }
    return output


def _look_at(center, target, up=(0.0, 1.0, 0.0)):
    """World-to-camera matrix with camera +Z looking toward target."""
    center = np.asarray(center, dtype=np.float64)
    target = np.asarray(target, dtype=np.float64)
    forward = target - center
    forward /= np.linalg.norm(forward)
    right = np.cross(forward, np.asarray(up, dtype=np.float64))
    right /= np.linalg.norm(right)
    down = np.cross(forward, right)
    rotation = np.stack((right, down, forward), axis=0)
    matrix = np.eye(4, dtype=np.float64)
    matrix[:3, :3] = rotation
    matrix[:3, 3] = -rotation @ center
    return matrix


def _self_test():
    """Synthetic static test: overlaps, modes, waves, hashes, permutations."""
    xyz = np.array([
        [-1.0, 0.0, 0.0], [-1.0, 1.0, 0.0], [1.0, 0.0, 0.0], [1.0, 1.0, 0.0],
        [-0.5, 2.0, 0.0], [0.5, 2.0, 0.0], [-1.0, 0.0, 1.0], [1.0, 0.0, 1.0],
    ], dtype=np.float64)
    part_id = np.array([0, 0, 0, 0, 1, 1, 2, 2], dtype=np.int64)
    visible = np.zeros((N_VIEWS, len(xyz)), dtype=bool)
    visible[0, [0, 1, 4, 6]] = True
    visible[1, [0, 1, 4, 6]] = True
    visible[2, [2, 3, 5, 7]] = True
    visible[3, [0, 1, 2, 3, 4, 5]] = True
    visible[4, [0, 1, 6]] = True
    # View 5 has no visible points.

    cameras = np.stack([
        _look_at((6.0 * np.cos(a), 3.0, 6.0 * np.sin(a)), (0.0, 1.0, 0.0))
        for a in np.arange(N_VIEWS) * (2.0 * np.pi / N_VIEWS)
    ])

    result = build("synthetic-car-01", xyz, visible, part_id, cameras)
    encoded = json.dumps(result, sort_keys=True, allow_nan=False)
    assert json.loads(encoded)["uid"] == "synthetic-car-01"
    assert result["identity"]["point_identity_sha256"] != \
        build("synthetic-car-02", xyz, visible, part_id, cameras)[
            "identity"]["point_identity_sha256"]
    assert result["world_state"]["n_points"] == 8
    assert result["world_state"]["n_parts"] == 3
    assert np.array_equal(
        np.asarray(result["part_coverage"]["coverage_fraction"][0]),
        np.array([0.5, 0.5, 0.5]),
    )
    assert np.array_equal(
        np.asarray(result["same_point_overlap"]["jaccard"])[0, 1], 1.0
    )
    assert np.array_equal(
        np.asarray(result["same_point_overlap"]["jaccard"])[0, 2], 0.0
    )

    by_pair = {tuple(p["views"]): p for p in result["dependencies"]["pairs"]}
    assert by_pair[(0, 1)]["mode"] == "serial"
    # These two views see different points of the same three parts.  Their
    # point overlap is zero, but entity-level (part) overlap is one: exactly
    # the static adaptation of WorldMax's shared-foreground-entity idea.
    assert by_pair[(1, 2)]["same_point_jaccard"] == 0.0
    assert by_pair[(1, 2)]["mode"] == "serial"
    assert by_pair[(0, 5)]["mode"] == "parallel"
    assert by_pair[(3, 4)]["mode"] == "anchor"
    assert abs(by_pair[(3, 4)]["prominence_weighted_jaccard"] - 0.3762) < 0.01
    assert result["dependencies"]["worldmax_chain"]["waves"] == [0, 1, 2, 3, 4, 0]
    assert result["dependencies"]["dag_waves"] == [0, 1, 2, 3, 4, 0]
    assert result["dependencies"]["dag_max_wave"] == 4

    # Row permutation must not move identities or change overlap values.
    permutation = np.array([5, 0, 7, 2, 4, 1, 6, 3])
    shuffled = build("synthetic-car-01", xyz[permutation],
                     visible[:, permutation], part_id[permutation], cameras)
    for key in ("point_identity_sha256", "view_visible_identity_sha256",
                "point_tokens_canonical_order"):
        assert shuffled["identity"][key] == result["identity"][key], key
    for key in ("jaccard", "intersection", "union"):
        assert shuffled["same_point_overlap"][key] == \
            result["same_point_overlap"][key], key
    assert shuffled["part_coverage"]["coverage_fraction"] == \
        result["part_coverage"]["coverage_fraction"]
    assert shuffled["part_overlap"]["prominence_weighted_jaccard"] == \
        result["part_overlap"]["prominence_weighted_jaccard"]
    assert [p["mode"] for p in shuffled["dependencies"]["pairs"]] == [
        p["mode"] for p in result["dependencies"]["pairs"]
    ]
    json.dumps(shuffled, allow_nan=False)

    # Reordering views together with their cameras must permute matrices and
    # keep each physical view's identity digest attached to that view.
    view_order = np.array([3, 0, 5, 2, 1, 4])
    reordered = build("synthetic-car-01", xyz, visible[view_order],
                      part_id, cameras[view_order])
    original_jaccard = np.asarray(result["same_point_overlap"]["jaccard"])
    assert np.allclose(
        np.asarray(reordered["same_point_overlap"]["jaccard"]),
        original_jaccard[np.ix_(view_order, view_order)],
    )
    assert reordered["identity"]["view_visible_identity_sha256"] == [
        result["identity"]["view_visible_identity_sha256"][i]
        for i in view_order
    ]
    assert reordered["identity"]["point_identity_sha256"] == \
        result["identity"]["point_identity_sha256"]
    assert reordered["identity"]["point_tokens_canonical_order"] == \
        result["identity"]["point_tokens_canonical_order"]

    # Empty clouds are valid and stay JSON-serializable with finite values.
    empty = build(
        "empty-car", np.empty((0, 3)), np.empty((N_VIEWS, 0), dtype=bool),
        np.empty((0,), dtype=np.int64), cameras,
    )
    json.dumps(empty, allow_nan=False)
    assert empty["world_state"]["empty"]
    assert empty["dependencies"]["dag_waves"] == [0] * N_VIEWS
    assert empty["dependencies"]["worldmax_chain"]["waves"] == [0] * N_VIEWS
    assert all(value == 0.0 for row in empty["part_overlap"][
        "prominence_weighted_jaccard"] for value in row)

    print("world.py self-test: ok")
    print("point_identity_sha256=%s" %
          result["identity"]["point_identity_sha256"])
    print("chain_modes=%s chain_waves=%s dag_waves=%s" % (
        result["dependencies"]["worldmax_chain"]["boundary_modes"],
        result["dependencies"]["worldmax_chain"]["waves"],
        result["dependencies"]["dag_waves"],
    ))


if __name__ == "__main__":
    _self_test()
