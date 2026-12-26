#!/usr/bin/env python3
"""Build a rectified stereo world-to-camera trajectory with tracked PnP.

The first exported frame is the world anchor.  Its camera-to-world pose is the
identity, hence its world-to-camera pose is also the identity.  Every later
pose is obtained from the most recent non-held-out camera: rectified SGBM
depth is sampled at tracked corners in that reference frame, and the resulting
3-D/2-D correspondences are solved with RANSAC and refined by Levenberg-
Marquardt.  A held-out frame is never installed as a reference frame.
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
from pathlib import Path
from typing import Any

import cv2
import numpy as np


WIDTH = 800
HEIGHT = 600
FX = 621.18428
FY = 621.18428
CX = 404.00760
CY = 309.05989
BASELINE_M = 0.119471

# SGBM operates on image intensities; filtering below only discards unsupported
# disparity, and never fills a missing depth with a synthetic value.
SGBM_MIN_DISPARITY = 0
SGBM_NUM_DISPARITIES = 128
SGBM_BLOCK_SIZE = 5
SGBM_P1 = 8 * 3 * SGBM_BLOCK_SIZE * SGBM_BLOCK_SIZE
SGBM_P2 = 32 * 3 * SGBM_BLOCK_SIZE * SGBM_BLOCK_SIZE
SGBM_DISP12_MAX_DIFF = 1
SGBM_PREFILTER_CAP = 63
SGBM_UNIQUENESS_RATIO = 10
SGBM_SPECKLE_WINDOW = 100
SGBM_SPECKLE_RANGE = 2
SGBM_SPECKLE_MAX_AREA = 200
MIN_DEPTH_M = 0.10
MAX_DEPTH_M = 250.0

# Keep the same reprojection quality for both feature configurations.  The
# second configuration only gathers more corners and allows a slower flow.
RANSAC_REPROJECTION_PX = 2.0
RANSAC_ITERATIONS = 2000
RANSAC_CONFIDENCE = 0.999
MIN_INLIERS = 24
MIN_INLIER_RATIO = 0.20
FEATURE_PIXEL_MARGIN = 2

FLOW_ATTEMPTS = (
    {
        "max_corners": 2000,
        "quality_level": 0.01,
        "min_distance": 7,
        "window": 31,
        "levels": 4,
        "max_forward_backward_px": 0.75,
        "corner_smooth_window": 5,
    },
    {
        "max_corners": 5000,
        "quality_level": 0.005,
        "min_distance": 4,
        "window": 41,
        "levels": 5,
        "max_forward_backward_px": 1.25,
        "corner_smooth_window": 5,
    },
)

HOLDOUT_PERIOD = 6
HOLDOUT_REMAINDER = 2
HOLDOUT_FIRST_POSITION = 2

K = np.array(
    [[FX, 0.0, CX], [0.0, FY, CY], [0.0, 0.0, 1.0]],
    dtype=np.float64,
)
ZERO_DISTORTION = np.zeros((5, 1), dtype=np.float64)
LM_CRITERIA = (
    cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT,
    50,
    1.0e-8,
)
SUBpixel_CRITERIA = (
    cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT,
    30,
    0.01,
)
FLOW_CRITERIA = (
    cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT,
    40,
    0.01,
)


class StereoError(RuntimeError):
    """A user-facing failure that must produce a non-zero exit status."""

    pass


class _PoseAttemptError(RuntimeError):
    """An unsuccessful PnP/flow configuration; no pose is fabricated."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


def _make_matcher() -> Any:
    return cv2.StereoSGBM_create(
        minDisparity=SGBM_MIN_DISPARITY,
        numDisparities=SGBM_NUM_DISPARITIES,
        blockSize=SGBM_BLOCK_SIZE,
        P1=SGBM_P1,
        P2=SGBM_P2,
        disp12MaxDiff=SGBM_DISP12_MAX_DIFF,
        preFilterCap=SGBM_PREFILTER_CAP,
        uniquenessRatio=SGBM_UNIQUENESS_RATIO,
        speckleWindowSize=SGBM_SPECKLE_WINDOW,
        speckleRange=SGBM_SPECKLE_RANGE,
        mode=cv2.STEREO_SGBM_MODE_SGBM_3WAY,
    )


def parse_pair_names(names: list[str]) -> list[tuple[str, str]]:
    """Return left/right names sorted by the full left image name."""

    name_set = set(names)
    left_names = sorted(name for name in names if name.endswith("left.jpg"))
    if not left_names:
        raise StereoError("PAIRS contains no *left.jpg files")

    pairs: list[tuple[str, str]] = []
    for left_name in left_names:
        right_name = left_name[: -len("left.jpg")] + "right.jpg"
        if right_name not in name_set:
            raise StereoError(
                f"missing right image for sorted left pair {len(pairs)}"
            )
        pairs.append((left_name, right_name))
    return pairs


def discover_pairs(pairs_dir: str | os.PathLike[str]) -> list[tuple[Path, Path]]:
    """List matching rectified jpg pairs without reading image contents."""

    root = Path(pairs_dir)
    if not root.is_dir():
        raise StereoError("PAIRS is not a directory")
    try:
        with os.scandir(root) as entries:
            names = [entry.name for entry in entries if entry.is_file()]
    except OSError:
        raise StereoError("cannot list PAIRS directory") from None

    named_pairs = parse_pair_names(names)
    return [(root / left_name, root / right_name) for left_name, right_name in named_pairs]


def select_pair_ids(
    pair_count: int, start: int, stop: int | None, step: int
) -> np.ndarray:
    """Select zero-based sorted-pair ids; stop is exclusive."""

    if start < 0:
        raise StereoError("--start must be non-negative")
    if step <= 0:
        raise StereoError("--step must be positive")
    effective_stop = pair_count if stop is None else stop
    if effective_stop > pair_count:
        raise StereoError("--stop exceeds the number of sorted pairs")
    if effective_stop <= start:
        raise StereoError("--stop must be greater than --start")
    selected = np.arange(start, effective_stop, step, dtype=np.int64)
    if selected.size == 0:
        raise StereoError("the selected pair range is empty")
    return selected


def holdout_positions(frame_count: int) -> np.ndarray:
    """Fixed positional holdout: 2, 8, 14, ... within this export."""

    if frame_count <= HOLDOUT_FIRST_POSITION:
        return np.empty((0,), dtype=np.int64)
    return np.arange(
        HOLDOUT_FIRST_POSITION, frame_count, HOLDOUT_PERIOD, dtype=np.int64
    )


def compute_stereo_depth(
    left_gray: np.ndarray, right_gray: np.ndarray, matcher: Any = None
) -> np.ndarray:
    """Compute metric SGBM depth; unsupported/low-quality depth is exactly 0."""

    if (
        left_gray.shape != (HEIGHT, WIDTH)
        or right_gray.shape != (HEIGHT, WIDTH)
        or left_gray.dtype != np.uint8
        or right_gray.dtype != np.uint8
    ):
        raise StereoError("stereo inputs are not two 8-bit 800x600 grayscale images")

    if matcher is None:
        matcher = _make_matcher()
    raw_disparity = matcher.compute(left_gray, right_gray)
    if raw_disparity is None or raw_disparity.shape != (HEIGHT, WIDTH):
        raise StereoError("StereoSGBM returned no usable disparity")
    raw_disparity = np.asarray(raw_disparity, dtype=np.int16).copy()

    # Both SGBM's internal speckle test and this connected-speckle pass remove
    # unsupported regions.  Their pixels are left as zero in the output.
    filtered = cv2.filterSpeckles(
        raw_disparity, 0, SGBM_SPECKLE_MAX_AREA, SGBM_SPECKLE_RANGE * 16
    )
    if isinstance(filtered, tuple):
        if filtered and filtered[0] is not None:
            raw_disparity = np.asarray(filtered[0], dtype=np.int16)
    elif filtered is not None:
        raw_disparity = np.asarray(filtered, dtype=np.int16)

    disparity = raw_disparity.astype(np.float32) / np.float32(16.0)
    supported = np.isfinite(disparity) & (disparity > 0.0)
    depth = np.zeros((HEIGHT, WIDTH), dtype=np.float32)
    np.divide(
        np.float32(FX * BASELINE_M),
        disparity,
        out=depth,
        where=supported,
    )
    supported &= np.isfinite(depth)
    supported &= depth >= np.float32(MIN_DEPTH_M)
    supported &= depth <= np.float32(MAX_DEPTH_M)
    depth[~supported] = np.float32(0.0)
    if not np.any(supported):
        raise StereoError("StereoSGBM produced no valid depth in the accepted range")
    return depth


def _load_pair(
    left_path: Path, right_path: Path
) -> tuple[np.ndarray, np.ndarray]:
    left_bgr = cv2.imread(str(left_path), cv2.IMREAD_COLOR)
    if left_bgr is None:
        raise StereoError("cannot decode a selected left image")
    right_bgr = cv2.imread(str(right_path), cv2.IMREAD_COLOR)
    if right_bgr is None:
        raise StereoError("cannot decode a selected right image")
    expected = (HEIGHT, WIDTH, 3)
    if left_bgr.shape != expected or right_bgr.shape != expected:
        raise StereoError("selected images are not rectified 800x600 color jpg")
    if left_bgr.dtype != np.uint8 or right_bgr.dtype != np.uint8:
        raise StereoError("selected images have an unexpected pixel type")
    return left_bgr, right_bgr


def _sample_valid_depth(
    depth: np.ndarray, points: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Bilinearly sample reference depth, rejecting holes and depth edges."""

    x = points[:, 0].astype(np.float64)
    y = points[:, 1].astype(np.float64)
    finite = np.isfinite(x) & np.isfinite(y)
    x = np.where(finite, x, -1.0)
    y = np.where(finite, y, -1.0)
    x0 = np.floor(x).astype(np.int64)
    y0 = np.floor(y).astype(np.int64)
    in_bounds = (
        finite
        & (x0 >= 0)
        & (y0 >= 0)
        & (x0 < WIDTH - 1)
        & (y0 < HEIGHT - 1)
        & (x >= 0.0)
        & (y >= 0.0)
    )
    x0_safe = np.clip(x0, 0, WIDTH - 2)
    y0_safe = np.clip(y0, 0, HEIGHT - 2)
    dx = np.clip(x - x0_safe.astype(np.float64), 0.0, 1.0)
    dy = np.clip(y - y0_safe.astype(np.float64), 0.0, 1.0)

    d00 = depth[y0_safe, x0_safe].astype(np.float64)
    d10 = depth[y0_safe, x0_safe + 1].astype(np.float64)
    d01 = depth[y0_safe + 1, x0_safe].astype(np.float64)
    d11 = depth[y0_safe + 1, x0_safe + 1].astype(np.float64)

    d_min = np.minimum(np.minimum(d00, d10), np.minimum(d01, d11))
    d_max = np.maximum(np.maximum(d00, d10), np.maximum(d01, d11))
    uniform = finite & (d_min > 0.0) & np.isfinite(d_max)
    # A 25% jump over one pixel is treated as a stereo depth discontinuity.
    uniform &= d_max <= d_min * 1.25

    z = (
        d00 * (1.0 - dx) * (1.0 - dy)
        + d10 * dx * (1.0 - dy)
        + d01 * (1.0 - dx) * dy
        + d11 * dx * dy
    )
    valid = (
        in_bounds
        & uniform
        & np.isfinite(z)
        & (z >= MIN_DEPTH_M)
        & (z <= MAX_DEPTH_M)
    )
    return z, valid


def _track_reference_features(
    reference_gray: np.ndarray,
    current_gray: np.ndarray,
    reference_depth: np.ndarray,
    config: dict[str, Any],
) -> tuple[np.ndarray, np.ndarray, int, int]:
    """Track corners from the non-held-out reference with forward-backward LK."""

    valid_depth = reference_depth > 0.0
    margin = FEATURE_PIXEL_MARGIN
    mask = np.zeros((HEIGHT, WIDTH), dtype=np.uint8)
    mask[margin : HEIGHT - margin, margin : WIDTH - margin] = (
        valid_depth[margin : HEIGHT - margin, margin : WIDTH - margin].astype(
            np.uint8
        )
        * 255
    )
    if np.count_nonzero(mask) < MIN_INLIERS:
        raise _PoseAttemptError("insufficient_valid_depth_for_features")

    try:
        corners = cv2.goodFeaturesToTrack(
            reference_gray,
            maxCorners=int(config["max_corners"]),
            qualityLevel=float(config["quality_level"]),
            minDistance=float(config["min_distance"]),
            mask=mask,
            blockSize=7,
            useHarrisDetector=False,
            k=0.04,
        )
    except cv2.error:
        raise _PoseAttemptError("feature_detection_failed") from None
    if corners is None:
        raise _PoseAttemptError("no_reference_features")
    corners = np.asarray(corners, dtype=np.float32).reshape(-1, 2)
    if corners.shape[0] < MIN_INLIERS:
        raise _PoseAttemptError("too_few_reference_features")
    candidate_count = int(corners.shape[0])

    try:
        corners = cv2.cornerSubPix(
            reference_gray,
            corners.copy(),
            (int(config["corner_smooth_window"]), int(config["corner_smooth_window"])),
            (-1, -1),
            SUBpixel_CRITERIA,
        )
    except cv2.error:
        raise _PoseAttemptError("corner_subpixel_failed") from None
    if corners is None:
        raise _PoseAttemptError("corner_subpixel_failed")
    corners = np.asarray(corners, dtype=np.float32).reshape(-1, 2)
    corners = np.ascontiguousarray(corners)

    win = int(config["window"])
    window = (win, win)
    levels = int(config["levels"])
    try:
        projected, forward_status, forward_error = cv2.calcOpticalFlowPyrLK(
            reference_gray,
            current_gray,
            corners,
            None,
            winSize=window,
            maxLevel=levels,
            criteria=FLOW_CRITERIA,
            flags=0,
            minEigThreshold=1.0e-4,
        )
        if projected is None or forward_status is None:
            raise _PoseAttemptError("forward_flow_failed")
        projected = np.asarray(projected, dtype=np.float32).reshape(-1, 2)
        forward_ok = np.asarray(forward_status).reshape(-1).astype(bool)
        backprojected, backward_status, backward_error = cv2.calcOpticalFlowPyrLK(
            current_gray,
            reference_gray,
            projected.copy(),
            None,
            winSize=window,
            maxLevel=levels,
            criteria=FLOW_CRITERIA,
            flags=0,
            minEigThreshold=1.0e-4,
        )
    except cv2.error:
        raise _PoseAttemptError("optical_flow_failed") from None
    if backprojected is None or backward_status is None:
        raise _PoseAttemptError("backward_flow_failed")
    backprojected = np.asarray(backprojected, dtype=np.float32).reshape(-1, 2)
    backward_ok = np.asarray(backward_status).reshape(-1).astype(bool)
    if projected.shape[0] != corners.shape[0] or backprojected.shape[0] != corners.shape[0]:
        raise _PoseAttemptError("optical_flow_shape_mismatch")

    finite_flow = np.isfinite(projected).all(axis=1) & np.isfinite(
        backprojected
    ).all(axis=1)
    within_current = (
        (projected[:, 0] > 0.0)
        & (projected[:, 0] < WIDTH - 1.0)
        & (projected[:, 1] > 0.0)
        & (projected[:, 1] < HEIGHT - 1.0)
    )
    forward_backward = np.linalg.norm(backprojected - corners, axis=1)
    # Unused per-point LK errors are deliberately not trusted on their own.
    _ = forward_error, backward_error
    tracked_mask = (
        forward_ok
        & backward_ok
        & finite_flow
        & within_current
        & np.isfinite(forward_backward)
        & (forward_backward <= float(config["max_forward_backward_px"]))
    )
    flow_matched_count = int(np.count_nonzero(tracked_mask))
    if flow_matched_count < MIN_INLIERS:
        raise _PoseAttemptError("too_few_tracked_features")

    reference_points = corners[tracked_mask].astype(np.float64)
    current_points = projected[tracked_mask].astype(np.float64)
    z, depth_ok = _sample_valid_depth(reference_depth, reference_points)
    reference_points = reference_points[depth_ok]
    current_points = current_points[depth_ok]
    z = z[depth_ok]
    tracked_count = int(reference_points.shape[0])
    if tracked_count < MIN_INLIERS:
        raise _PoseAttemptError("too_few_depth_tracked_features")

    x_normalized = (reference_points[:, 0] - CX) / FX
    y_normalized = (reference_points[:, 1] - CY) / FY
    object_points = np.column_stack(
        (x_normalized * z, y_normalized * z, z)
    ).astype(np.float64)
    image_points = np.ascontiguousarray(current_points.astype(np.float64))
    object_points = np.ascontiguousarray(object_points)
    if not np.isfinite(object_points).all() or not np.isfinite(image_points).all():
        raise _PoseAttemptError("nonfinite_correspondence")
    return object_points, image_points, candidate_count, flow_matched_count


def _lm_refine(
    object_points: np.ndarray,
    image_points: np.ndarray,
    rvec: np.ndarray,
    tvec: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    try:
        refined_rvec, refined_tvec = cv2.solvePnPRefineLM(
            object_points,
            image_points,
            K,
            ZERO_DISTORTION,
            rvec.reshape(3, 1).astype(np.float64, copy=True),
            tvec.reshape(3, 1).astype(np.float64, copy=True),
            LM_CRITERIA,
        )
    except cv2.error:
        raise _PoseAttemptError("lm_refinement_failed") from None
    if refined_rvec is None or refined_tvec is None:
        raise _PoseAttemptError("lm_returned_no_pose")
    refined_rvec = np.asarray(refined_rvec, dtype=np.float64).reshape(3, 1)
    refined_tvec = np.asarray(refined_tvec, dtype=np.float64).reshape(3, 1)
    if not np.isfinite(refined_rvec).all() or not np.isfinite(refined_tvec).all():
        raise _PoseAttemptError("nonfinite_pose")
    return refined_rvec, refined_tvec


def _pose_errors(
    object_points: np.ndarray,
    image_points: np.ndarray,
    rvec: np.ndarray,
    tvec: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    try:
        projected, _ = cv2.projectPoints(
            object_points, rvec, tvec, K, ZERO_DISTORTION
        )
        rotation, _ = cv2.Rodrigues(rvec)
    except cv2.error:
        raise _PoseAttemptError("pose_projection_failed") from None
    projected = np.asarray(projected, dtype=np.float64).reshape(-1, 2)
    errors = np.linalg.norm(projected - image_points, axis=1)
    camera_points = object_points @ rotation.T + tvec.reshape(1, 3)
    positive_depth = camera_points[:, 2] > 0.0
    return errors, positive_depth


def _solve_reference_pair(
    reference_gray: np.ndarray,
    current_gray: np.ndarray,
    reference_depth: np.ndarray,
    config: dict[str, Any],
) -> tuple[np.ndarray, dict[str, Any]]:
    """Return a 4x4 current-from-reference pose and its quality record."""

    object_points, image_points, candidate_count, flow_matched_count = (
        _track_reference_features(
            reference_gray, current_gray, reference_depth, config
        )
    )
    tracked_count = int(object_points.shape[0])

    try:
        ransac_ok, ransac_rvec, ransac_tvec, inlier_indices = cv2.solvePnPRansac(
            object_points,
            image_points,
            K,
            ZERO_DISTORTION,
            None,
            None,
            False,
            RANSAC_ITERATIONS,
            RANSAC_REPROJECTION_PX,
            RANSAC_CONFIDENCE,
            None,
            cv2.SOLVEPNP_EPNP,
        )
    except cv2.error:
        raise _PoseAttemptError("pnp_ransac_failed") from None
    if not ransac_ok or ransac_rvec is None or ransac_tvec is None or inlier_indices is None:
        raise _PoseAttemptError("pnp_ransac_no_solution")
    rvec = np.asarray(ransac_rvec, dtype=np.float64).reshape(3, 1)
    tvec = np.asarray(ransac_tvec, dtype=np.float64).reshape(3, 1)
    if not np.isfinite(rvec).all() or not np.isfinite(tvec).all():
        raise _PoseAttemptError("nonfinite_ransac_pose")
    inlier_indices = np.asarray(inlier_indices, dtype=np.int64).reshape(-1)
    if (
        inlier_indices.size < MIN_INLIERS
        or np.any(inlier_indices < 0)
        or np.any(inlier_indices >= tracked_count)
    ):
        raise _PoseAttemptError("too_few_ransac_inliers")
    active_mask = np.zeros(tracked_count, dtype=bool)
    active_mask[inlier_indices] = True
    ransac_inlier_count = int(np.count_nonzero(active_mask))
    if ransac_inlier_count < MIN_INLIERS:
        raise _PoseAttemptError("too_few_ransac_inliers")

    # Refine on RANSAC inliers, reclassify against all tracked points, and do
    # one final LM pass when the inlier set changed.  No questionable pose is
    # converted into an identity or any other fallback value.
    final_mask: np.ndarray | None = None
    errors: np.ndarray | None = None
    lm_passes = 0
    for _ in range(2):
        rvec, tvec = _lm_refine(
            np.ascontiguousarray(object_points[active_mask]),
            np.ascontiguousarray(image_points[active_mask]),
            rvec,
            tvec,
        )
        lm_passes += 1
        errors, positive_depth = _pose_errors(
            object_points, image_points, rvec, tvec
        )
        new_mask = positive_depth & np.isfinite(errors) & (
            errors <= RANSAC_REPROJECTION_PX
        )
        count = int(np.count_nonzero(new_mask))
        if count < MIN_INLIERS or count / tracked_count < MIN_INLIER_RATIO:
            raise _PoseAttemptError("lm_inliers_low")
        final_mask = new_mask
        if np.array_equal(new_mask, active_mask):
            break
        active_mask = new_mask

    if final_mask is None or errors is None:
        raise _PoseAttemptError("lm_no_inliers")
    if not np.array_equal(final_mask, active_mask):
        rvec, tvec = _lm_refine(
            np.ascontiguousarray(object_points[active_mask]),
            np.ascontiguousarray(image_points[active_mask]),
            rvec,
            tvec,
        )
        lm_passes += 1
        errors, positive_depth = _pose_errors(
            object_points, image_points, rvec, tvec
        )
        final_mask = positive_depth & np.isfinite(errors) & (
            errors <= RANSAC_REPROJECTION_PX
        )

    final_count = int(np.count_nonzero(final_mask))
    inlier_ratio = final_count / tracked_count
    if final_count < MIN_INLIERS or inlier_ratio < MIN_INLIER_RATIO:
        raise _PoseAttemptError("lm_inliers_low")
    if not np.isfinite(errors).all():
        raise _PoseAttemptError("nonfinite_reprojection_error")

    rotation, _ = cv2.Rodrigues(rvec)
    trace_value = float(np.trace(rotation))
    step_rotation_deg = math.degrees(
        math.acos(max(-1.0, min(1.0, (trace_value - 1.0) * 0.5)))
    )
    step_translation_m = float(np.linalg.norm(tvec))
    if not math.isfinite(step_rotation_deg) or not math.isfinite(step_translation_m):
        raise _PoseAttemptError("nonfinite_motion")

    inlier_errors = errors[final_mask]
    diagnostics = {
        "candidate_corners": candidate_count,
        "flow_matches": flow_matched_count,
        "tracked": tracked_count,
        "ransac_inliers": ransac_inlier_count,
        "lm_inliers": final_count,
        "inlier_ratio": float(inlier_ratio),
        "reprojection_rmse_px": float(
            math.sqrt(float(np.mean(np.square(inlier_errors))))
        ),
        "reprojection_median_px": float(np.median(inlier_errors)),
        "reprojection_p95_px": float(np.percentile(inlier_errors, 95.0)),
        "reprojection_max_px": float(np.max(inlier_errors)),
        "reprojection_threshold_px": RANSAC_REPROJECTION_PX,
        "step_rotation_deg": float(step_rotation_deg),
        "step_translation_m": float(step_translation_m),
        "lm_passes": lm_passes,
    }

    delta = np.eye(4, dtype=np.float64)
    delta[:3, :3] = rotation
    delta[:3, 3] = tvec.reshape(3)
    if not np.isfinite(delta).all():
        raise _PoseAttemptError("nonfinite_relative_pose")
    return delta, diagnostics


def _estimate_pose(
    reference_gray: np.ndarray,
    current_gray: np.ndarray,
    reference_depth: np.ndarray,
    position: int,
) -> tuple[np.ndarray, dict[str, Any]]:
    attempt_records: list[dict[str, Any]] = []
    for attempt_number, config in enumerate(FLOW_ATTEMPTS, start=1):
        try:
            delta, quality = _solve_reference_pair(
                reference_gray, current_gray, reference_depth, config
            )
        except _PoseAttemptError as error:
            attempt_records.append(
                {
                    "attempt": attempt_number,
                    "success": False,
                    "reason": error.reason,
                }
            )
            continue
        attempt_records.append(
            {"attempt": attempt_number, "success": True, "reason": None}
        )
        quality["attempt"] = attempt_number
        quality["attempts"] = attempt_records
        quality["solver"] = "EPNP_RANSAC_then_LM"
        quality["method"] = "forward_backward_lk_then_pnp"
        return delta, quality

    last_reason = attempt_records[-1]["reason"] if attempt_records else "unknown"
    raise StereoError(
        f"pose estimation failed at exported position {position} ({last_reason})"
    )


def _frame_diagnostic(
    position: int,
    pair_id: int,
    is_holdout: bool,
    reference_position: int | None,
    reference_id: int | None,
    depth_valid_fraction: float,
) -> dict[str, Any]:
    return {
        "position": position,
        "id": pair_id,
        "is_holdout": is_holdout,
        "reference_position": reference_position,
        "reference_id": reference_id,
        "success": True,
        "depth_valid_fraction": float(depth_valid_fraction),
    }


def export_sequence(
    pairs_dir: str | os.PathLike[str],
    out_file: str | os.PathLike[str],
    *,
    start: int = 0,
    stop: int | None = None,
    step: int = 1,
) -> dict[str, int]:
    """Compute and save one complete stereo/pose export in a single npz."""

    cv2.setRNGSeed(0)
    pairs = discover_pairs(pairs_dir)
    ids = select_pair_ids(len(pairs), start=start, stop=stop, step=step)
    count = int(ids.shape[0])
    test_positions = holdout_positions(count)
    test_mask = np.zeros((count,), dtype=bool)
    test_mask[test_positions] = True

    out_path = Path(out_file)
    if not out_path.parent.is_dir():
        raise StereoError("output directory does not exist")

    rgb = np.empty((count, HEIGHT, WIDTH, 3), dtype=np.uint8)
    depth_output = np.empty((count, HEIGHT, WIDTH), dtype=np.float32)
    poses = np.empty((count, 4, 4), dtype=np.float64)
    poses[0] = np.eye(4, dtype=np.float64)
    frame_diagnostics: list[dict[str, Any]] = []

    reference_position: int | None = None
    reference_gray: np.ndarray | None = None
    reference_depth: np.ndarray | None = None
    matcher = _make_matcher()

    for position in range(count):
        pair_id = int(ids[position])
        left_path, right_path = pairs[pair_id]
        left_bgr, right_bgr = _load_pair(left_path, right_path)
        rgb[position] = cv2.cvtColor(left_bgr, cv2.COLOR_BGR2RGB)
        left_gray = cv2.cvtColor(left_bgr, cv2.COLOR_BGR2GRAY)
        right_gray = cv2.cvtColor(right_bgr, cv2.COLOR_BGR2GRAY)

        try:
            depth = compute_stereo_depth(left_gray, right_gray, matcher)
        except StereoError as error:
            raise StereoError(
                f"StereoSGBM failed at exported position {position}: {error}"
            ) from None
        valid_count = int(np.count_nonzero(depth))
        depth_valid_fraction = valid_count / float(depth.size)
        depth_output[position] = depth

        is_holdout = bool(test_mask[position])
        if position == 0:
            frame_diagnostics.append(
                {
                    **_frame_diagnostic(
                        position,
                        pair_id,
                        is_holdout,
                        None,
                        None,
                        depth_valid_fraction,
                    ),
                    "method": "identity_world_anchor",
                    "attempt": None,
                    "attempts": [],
                }
            )
            # Position zero is never a held-out position.  It anchors the world
            # frame, and is the first permitted reference for later frames.
            reference_position = 0
            reference_gray = left_gray
            reference_depth = depth
            continue

        if (
            reference_position is None
            or reference_gray is None
            or reference_depth is None
        ):
            raise StereoError("missing non-held-out reference frame")

        relative_pose, quality = _estimate_pose(
            reference_gray, left_gray, reference_depth, position
        )
        pose = relative_pose @ poses[reference_position]
        if not np.isfinite(pose).all():
            raise StereoError(f"non-finite world pose at exported position {position}")
        poses[position] = pose
        frame_diagnostics.append(
            {
                **_frame_diagnostic(
                    position,
                    pair_id,
                    is_holdout,
                    reference_position,
                    int(ids[reference_position]),
                    depth_valid_fraction,
                ),
                **quality,
            }
        )

        # This condition is the leakage boundary: a held-out camera never
        # becomes the reference for the next frame.  Held-out frames still get
        # a pose, measured only from the last non-held-out camera.
        if not is_holdout:
            reference_position = position
            reference_gray = left_gray
            reference_depth = depth

    solved = [
        frame
        for frame in frame_diagnostics
        if frame.get("method") == "forward_backward_lk_then_pnp"
    ]
    summary: dict[str, Any] = {
        "frame_count": count,
        "held_out_count": int(test_positions.size),
        "pose_solved_count": count - 1,
        "anchor_position": 0,
        "min_lm_inliers": (
            min(int(frame["lm_inliers"]) for frame in solved) if solved else None
        ),
        "min_inlier_ratio": (
            min(float(frame["inlier_ratio"]) for frame in solved) if solved else None
        ),
        "max_reprojection_median_px": (
            max(float(frame["reprojection_median_px"]) for frame in solved)
            if solved
            else None
        ),
    }
    document = {
        "schema": "capture37-stereo-pose-diagnostics-v1",
        "camera_model": "pinhole, zero distortion, rectified; p_c = R p_w + t",
        "camera_frame": "OpenCV camera: x right, y down, z forward",
        "pose_layout": "T[position] is 4x4 world-to-camera; p_camera = T @ [p_world, 1]",
        "world_anchor": "world equals the OpenCV camera frame of exported position 0",
        "calibration": {
            "width": WIDTH,
            "height": HEIGHT,
            "fx": FX,
            "fy": FY,
            "cx": CX,
            "cy": CY,
            "baseline_m": BASELINE_M,
        },
        "holdout_rule": {
            "period": HOLDOUT_PERIOD,
            "remainder": HOLDOUT_REMAINDER,
            "first_position": HOLDOUT_FIRST_POSITION,
            "positions": [int(value) for value in test_positions],
            "reference_rule": "last earlier non-held-out exported position; never a held-out position",
        },
        "frames": frame_diagnostics,
        "summary": summary,
    }
    diagnostics_text = json.dumps(
        document,
        allow_nan=False,
        ensure_ascii=True,
        sort_keys=True,
        separators=(",", ":"),
    )

    try:
        with out_path.open("wb") as output:
            np.savez(
                output,
                rgb=rgb,
                depth=depth_output,
                K=K.copy(),
                T=poses.astype(np.float32),
                ids=ids,
                test=test_positions,
                diagnostics_json=np.asarray(diagnostics_text),
            )
    except OSError:
        raise StereoError("cannot write output archive") from None

    return {
        "frames": count,
        "test": int(test_positions.size),
        "pose_solved": count - 1,
    }


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description=(
            "Export metric stereo depth and world-to-camera PnP poses from "
            "sorted rectified left/right image pairs."
        )
    )
    parser.add_argument("pairs", help="directory containing matching *left.jpg and *right.jpg pairs")
    parser.add_argument("out_npz", help="destination .npz archive")
    parser.add_argument("--start", type=int, default=0, help="first sorted pair id (inclusive)")
    parser.add_argument("--stop", type=int, default=None, help="sorted pair id bound (exclusive)")
    parser.add_argument("--step", type=int, default=1, help="positive sorted-pair stride")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    try:
        result = export_sequence(
            args.pairs,
            args.out_npz,
            start=args.start,
            stop=args.stop,
            step=args.step,
        )
    except StereoError as error:
        print(f"stereo.py: {error}", file=sys.stderr)
        return 2
    except cv2.error:
        print("stereo.py: OpenCV operation failed", file=sys.stderr)
        return 2
    except (OSError, MemoryError):
        print("stereo.py: filesystem or memory operation failed", file=sys.stderr)
        return 2
    except Exception as error:  # keep unexpected failures non-zero and terse
        print(f"stereo.py: unexpected {type(error).__name__}", file=sys.stderr)
        return 2
    print(
        f"exported {result['frames']} frames; "
        f"test_positions={result['test']}; pose_solved={result['pose_solved']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
