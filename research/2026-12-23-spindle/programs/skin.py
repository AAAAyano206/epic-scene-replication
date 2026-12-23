"""Carry the already damaged left door in car-local image coordinates.

The collision that produced this damage happened before this local repair
window.  The damaged paint is therefore treated as a persistent material
state.  This module transports that state through the camera motion while
retaining each target frame's illumination and new foreground occluders.

``prepare`` is deliberately independent of the physics and video-generation
modules.  It can be applied to a generation guide and again to the generated
picture without changing the rest of the frame.
"""

from __future__ import annotations

from pathlib import Path

import cv2 as cv
import numpy as np


cv.setNumThreads(1)

_FIRST = 25
_ANCHOR = 31
_LAST = 43
_PANELS = (
    Path(__file__).resolve().parents[2]
    / "2026-12-22-foundry/g12/programs/panels.npz"
)

# Kept as module constants so the experiment can record the exact spatial
# bandwidth without changing the public function signature.
_CORE_WIDTH = 82
_FEATHER_SIGMA = 5.0
_DETAIL_SIGMA = 8.0
_LIGHT_SIGMA = 23.0
_DETAIL_GAIN = 1.0
_LOW_GAIN = 0.12


def _damage_lines() -> np.ndarray:
    with np.load(_PANELS) as panels:
        names = panels["names"].tolist()
        return panels["xy"][:, names.index("old_damage_door")].astype("f4")


def _similarity(source: np.ndarray, target: np.ndarray) -> np.ndarray:
    """Return the least-squares source-to-target similarity transform."""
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
        raise ValueError("damage correspondence has zero extent")
    row = rotation * (float(singular.sum()) / denominator)
    result = np.eye(3, dtype="f4")
    result[:2, :2] = row.T
    result[:2, 2] = target_mean - source_mean @ row
    return result


def _tube(shape: tuple[int, int], points: np.ndarray, width: int) -> np.ndarray:
    mask = np.zeros(shape, dtype="u1")
    cv.polylines(
        mask,
        [np.rint(points).astype("i4")],
        False,
        255,
        width,
        cv.LINE_AA,
    )
    return cv.GaussianBlur(
        mask.astype("f4") / 255.0, (0, 0), _FEATHER_SIGMA
    )


def _validate(frames: object) -> list[np.ndarray]:
    sequence = list(frames)  # type: ignore[arg-type]
    if len(sequence) <= _LAST:
        raise ValueError(f"at least {_LAST + 1} frames are required")
    expected = (624, 1344, 3)
    for index in range(_FIRST, _LAST + 1):
        frame = sequence[index]
        if not isinstance(frame, np.ndarray):
            raise TypeError(f"frame {index} is not a numpy array")
        if frame.shape != expected or frame.dtype != np.uint8:
            raise ValueError(
                f"invalid frame {index}: expected {expected} uint8, "
                f"received {frame.shape} {frame.dtype}"
            )
    return sequence


def _visibility(target: np.ndarray, donor: np.ndarray) -> np.ndarray:
    """Keep new tyre, underbody, and window occlusion in the foreground."""
    target_gray = cv.cvtColor(target.astype("u1"), cv.COLOR_BGR2GRAY)
    donor_gray = cv.cvtColor(
        np.clip(donor, 0, 255).astype("u1"), cv.COLOR_BGR2GRAY
    )
    target_coarse = cv.GaussianBlur(target_gray, (0, 0), 4.2)
    donor_coarse = cv.GaussianBlur(donor_gray, (0, 0), 4.2)
    dark_foreground = (
        (target_coarse < 43)
        & (donor_coarse > 88)
        & ((donor_coarse.astype("i2") - target_coarse.astype("i2")) > 31)
    )
    blocked = cv.dilate(dark_foreground.astype("u1"), np.ones((9, 9), "u1"))
    return 1.0 - cv.GaussianBlur(blocked.astype("f4"), (0, 0), 3.0)


def prepare(frames: object) -> dict[int, np.ndarray]:
    """Return replacement frames whose old left-door damage is frozen.

    The function returns independent full-frame BGR images for F25--F43 and
    never mutates ``frames``.  F31 is copied as an explicit state boundary.
    All other frames transport F31's spatial damage detail with the recorded
    body-local correspondence, while target-frame low-frequency lighting and
    later foreground occlusion remain in place.
    """
    sequence = _validate(frames)
    lines = _damage_lines()
    anchor = sequence[_ANCHOR].astype("f4")
    anchor_low = cv.GaussianBlur(anchor, (0, 0), _DETAIL_SIGMA)
    anchor_detail = anchor - anchor_low
    output: dict[int, np.ndarray] = {}

    for index in range(_FIRST, _LAST + 1):
        if index == _ANCHOR:
            output[index] = sequence[index].copy()
            continue

        target = sequence[index].astype("f4")
        transform = _similarity(lines[_ANCHOR], lines[index])
        size = target.shape[1::-1]
        donor = cv.warpPerspective(
            anchor,
            transform,
            size,
            flags=cv.INTER_CUBIC,
            borderMode=cv.BORDER_REFLECT_101,
        )
        donor_detail = cv.warpPerspective(
            anchor_detail,
            transform,
            size,
            flags=cv.INTER_CUBIC,
            borderMode=cv.BORDER_REFLECT_101,
        )

        # The target supplies diffuse illumination and the donor supplies the
        # persistent fold and chipped-paint edges.  A small amount of warped
        # low-frequency shape prevents the damage edge from becoming a floating
        # decal without making the patch look exposure-locked.
        target_low = cv.GaussianBlur(target, (0, 0), _DETAIL_SIGMA)
        target_light = cv.GaussianBlur(target, (0, 0), _LIGHT_SIGMA)
        donor_light = cv.GaussianBlur(donor, (0, 0), _LIGHT_SIGMA)
        replacement = (
            target_low
            + _DETAIL_GAIN * donor_detail
            + _LOW_GAIN * np.clip(donor_light - target_light, -28.0, 28.0)
        )

        mask = _tube(target.shape[:2], lines[index], _CORE_WIDTH)
        mask *= _visibility(target, donor)

        # The measured state begins at F31.  Earlier frames are included to
        # avoid introducing a new boundary at the measurement window.  The
        # final three frames ease out as the door disappears behind the wheel.
        if index < _ANCHOR:
            fade = min(1.0, (index - _FIRST + 1) / 4.0)
        else:
            fade = {41: 0.82, 42: 0.52, 43: 0.22}.get(index, 1.0)
        alpha = np.clip(mask * fade, 0.0, 0.985)[..., None]
        result = target + alpha * (replacement - target)
        output[index] = np.clip(result + 0.5, 0, 255).astype("u1")

    return output


__all__ = ["prepare"]
