"""Keep the existing left-side damage in car-local image coordinates.

The operation is intended for a generation guide.  It transports only local
spatial detail from frame 31 and keeps each target frame's illumination and
coarse shape.  This avoids a frozen-image patch while preventing the old fold
pattern from being redrawn independently in frames 35--42.
"""

from __future__ import annotations

from pathlib import Path

import cv2 as cv
import numpy as np


cv.setNumThreads(1)

ANCHOR = 31
LAST = 42
_PANELS = (
    Path(__file__).resolve().parents[2]
    / "2026-12-22-foundry/g12/programs/panels.npz"
)


def _lines() -> np.ndarray:
    with np.load(_PANELS) as panels:
        names = panels["names"].tolist()
        return panels["xy"][:, names.index("old_damage_door")].astype("f4")


def _similarity(source: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Return a stable source-to-target similarity for a near-linear panel."""
    source_mean = source.mean(axis=0)
    target_mean = target.mean(axis=0)
    source_zero = source - source_mean
    target_zero = target - target_mean
    left, singular, right = np.linalg.svd(source_zero.T @ target_zero)
    rotation = left @ right
    if np.linalg.det(rotation) < 0:
        left[:, -1] *= -1
        rotation = left @ right
    denominator = float(np.square(source_zero).sum())
    if denominator <= 1e-6:
        raise ValueError("door panel correspondence has zero extent")
    linear_row = rotation * (float(singular.sum()) / denominator)
    matrix = np.empty((2, 3), dtype="f4")
    matrix[:, :2] = linear_row.T
    matrix[:, 2] = target_mean - source_mean @ linear_row
    result = np.eye(3, dtype="f4")
    result[:2] = matrix
    return result


def _tube(shape: tuple[int, int], points: np.ndarray) -> np.ndarray:
    mask = np.zeros(shape, dtype="u1")
    cv.polylines(mask, [np.rint(points).astype("i4")], False, 255, 86, cv.LINE_AA)
    return cv.GaussianBlur(mask.astype("f4") / 255.0, (0, 0), 5.5)


def _validate(frames: object) -> list[np.ndarray]:
    if isinstance(frames, np.ndarray):
        sequence = list(frames)
    else:
        sequence = list(frames)  # type: ignore[arg-type]
    if len(sequence) <= LAST:
        raise ValueError(f"at least {LAST + 1} frames are required")
    shape = sequence[ANCHOR].shape
    if shape != (624, 1344, 3):
        raise ValueError(f"expected 1344x624 BGR frames, received {shape}")
    for index in range(ANCHOR, LAST + 1):
        frame = sequence[index]
        if frame.dtype != np.uint8 or frame.shape != shape:
            raise ValueError(f"invalid frame {index}: {frame.shape} {frame.dtype}")
    return sequence


def prepare(frames: object, strength: float = 1.0) -> dict[int, np.ndarray]:
    """Return replacement guide frames for the left-door damage interval.

    ``frames`` may be a list, tuple, or ``N x H x W x 3`` array.  Returned
    images are independent copies.  Frames outside 35--42 are never returned
    or modified.  ``strength`` is deliberately bounded because replacing all
    local frequency bands would look like a pasted, frozen patch.
    """
    sequence = _validate(frames)
    if not np.isfinite(strength) or not 0.0 <= strength <= 1.25:
        raise ValueError("strength must be finite and in [0, 1.25]")
    if strength == 0:
        return {}

    lines = _lines()
    anchor = sequence[ANCHOR].astype("f4")
    output: dict[int, np.ndarray] = {}
    for index in range(35, LAST + 1):
        target = sequence[index].astype("f4")
        transform = _similarity(lines[ANCHOR], lines[index])
        donor = cv.warpPerspective(
            anchor,
            transform,
            target.shape[1::-1],
            flags=cv.INTER_LINEAR,
            borderMode=cv.BORDER_REFLECT_101,
        )

        # Replace spatial detail while preserving target-frame exposure,
        # emergency-light colour, motion shading, and the large-scale panel
        # silhouette.  Two frequency bands retain both the long fold and the
        # fine chipped-paint texture without copying a whole exposure.
        target_wide = cv.GaussianBlur(target, (0, 0), 5.2)
        donor_wide = cv.GaussianBlur(donor, (0, 0), 5.2)
        donor_detail = donor - donor_wide
        # Clamping prevents the anchor's police-light flare from becoming a
        # bright streak in a later exposure.  Negative detail carries the dark
        # fold and chipped-paint boundary, while positive highlights are kept
        # deliberately weak because their location changes with illumination.
        donor_luma = cv.cvtColor(
            np.clip(donor, 0, 255).astype("u1"), cv.COLOR_BGR2GRAY
        ).astype("f4")
        glare = np.clip((donor_luma - 185.0) / 50.0, 0.0, 1.0)
        donor_detail *= (1.0 - 0.76 * glare[..., None])
        replacement = target_wide + donor_detail

        alpha = _tube(target.shape[:2], lines[index])
        # Let a newly occluding tyre or underbody stay in front of the door.
        # The condition is based on coarse luminance, so dark old-damage marks
        # remain eligible for transport.
        target_luma = cv.cvtColor(target.astype("u1"), cv.COLOR_BGR2GRAY)
        donor_luma = donor_luma.astype("u1")
        target_luma = cv.GaussianBlur(target_luma, (0, 0), 5.0)
        donor_luma = cv.GaussianBlur(donor_luma, (0, 0), 5.0)
        occluded = ((target_luma < 39) & (donor_luma > 92)).astype("u1") * 255
        occluded = cv.dilate(occluded, np.ones((7, 7), dtype="u1"))
        visibility = 1.0 - cv.GaussianBlur(occluded.astype("f4") / 255.0, (0, 0), 3.2)

        # F35 is a short pre-roll into the first unstable frame.  Control is
        # full through the rest of the measured window, then eases out.  F42
        # carries only a weak residual to avoid a boundary pop.
        fade = {35: 0.08, 39: 0.78, 40: 0.52, 41: 0.27, 42: 0.08}.get(index, 1.0)
        blend = np.clip(alpha * visibility * strength * fade, 0.0, 0.97)[..., None]
        result = target + blend * (replacement - target)
        output[index] = np.clip(result + 0.5, 0, 255).astype("u1")
    return output


__all__ = ["prepare"]
