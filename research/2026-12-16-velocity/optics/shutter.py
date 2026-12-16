"""Direction-aware virtual shutter for already-rendered BGR frames.

The public entry point is :func:`apply`.  It estimates motion at reduced
resolution, reconstructs two exposure samples from the neighbouring frames,
and blends them only where motion and temporal agreement provide evidence for
doing so.  No random shake, sound, or frame-rate conversion is performed.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache

import cv2
import numpy as np


@dataclass(frozen=True)
class _Profile:
    exposure: float
    blend: float
    threshold: float
    maximum: float
    curve: float
    resolution: int
    taps: int


_PROFILES = {
    # A following camera leaves the pursued body comparatively crisp while
    # the road and close foreground carry most of the relative motion.
    # A multiple-of-32 flow plane is faster on the current ARM OpenCV build.
    "follow": _Profile(0.58, 0.72, 0.55, 18.0, 0.78, 384, 7),
    # A lateral pass permits a longer virtual shutter and larger displacement.
    "pass": _Profile(0.78, 0.90, 0.38, 42.0, 0.70, 384, 9),
    # Wheel inserts retain a little more spatial detail for rotation and spokes.
    "wheel": _Profile(0.68, 0.88, 0.28, 30.0, 0.62, 480, 9),
    # Establishing views should still disclose road geometry and city scale.
    "wide": _Profile(0.44, 0.58, 0.65, 22.0, 0.86, 320, 5),
    # Impact is short and abrupt.  The stronger blend is intended for a few
    # frames around the impulse, rather than a complete shot.
    "impact": _Profile(0.76, 0.90, 0.30, 30.0, 0.66, 384, 9),
}


def _check_frame(name: str, frame: np.ndarray) -> None:
    if not isinstance(frame, np.ndarray):
        raise TypeError(f"{name} must be a NumPy array")
    if frame.dtype != np.uint8 or frame.ndim != 3 or frame.shape[2] != 3:
        raise ValueError(f"{name} must be an H x W x 3 BGR uint8 array")
    if frame.shape[0] < 32 or frame.shape[1] < 32:
        raise ValueError(f"{name} is too small for motion estimation")


@lru_cache(maxsize=8)
def _grid(width: int, height: int) -> tuple[np.ndarray, np.ndarray]:
    x, y = np.meshgrid(
        np.arange(width, dtype=np.float32), np.arange(height, dtype=np.float32)
    )
    return x, y


def _gray(frame: np.ndarray, size: tuple[int, int]) -> np.ndarray:
    # Area reduction is important here.  It preserves the mean road texture
    # better than taking sparse pixels and keeps flow estimation inexpensive.
    small = cv2.resize(frame, size, interpolation=cv2.INTER_AREA)
    return cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)


def _flow(source: np.ndarray, target: np.ndarray) -> np.ndarray:
    return cv2.calcOpticalFlowFarneback(
        source,
        target,
        None,
        pyr_scale=0.5,
        levels=3,
        winsize=17,
        iterations=2,
        poly_n=5,
        poly_sigma=1.1,
        flags=cv2.OPTFLOW_FARNEBACK_GAUSSIAN,
    )


def _warp_small(image: np.ndarray, flow: np.ndarray) -> np.ndarray:
    height, width = image.shape
    x, y = _grid(width, height)
    return cv2.remap(
        image,
        x + flow[..., 0],
        y + flow[..., 1],
        interpolation=cv2.INTER_LINEAR,
        borderMode=cv2.BORDER_REFLECT101,
    )


def apply(
    prev: np.ndarray,
    cur: np.ndarray,
    next: np.ndarray,
    style: str,
    strength: float = 1.0,
) -> np.ndarray:
    """Apply a spatially varying virtual shutter to one decoded frame.

    Args:
        prev: Previous decoded frame, BGR uint8.
        cur: Current decoded frame, BGR uint8.
        next: Next decoded frame, BGR uint8.
        style: One of ``follow``, ``pass``, ``wheel``, ``wide`` or ``impact``.
        strength: Exposure multiplier in the inclusive range 0..1.5.

    Returns:
        A new BGR uint8 frame with the same shape as ``cur``.
    """
    for name, frame in (("prev", prev), ("cur", cur), ("next", next)):
        _check_frame(name, frame)
    if prev.shape != cur.shape or next.shape != cur.shape:
        raise ValueError("prev, cur and next must have identical shapes")
    if style not in _PROFILES:
        raise ValueError(f"unknown style {style!r}; expected {sorted(_PROFILES)}")
    if not np.isfinite(strength) or not 0.0 <= float(strength) <= 1.5:
        raise ValueError("strength must be finite and in the range 0..1.5")
    if strength == 0:
        return cur.copy()

    cv2.setNumThreads(2)
    profile = _PROFILES[style]
    height, width = cur.shape[:2]
    sample_width = min(profile.resolution, width)
    sample_height = max(32, int(round(height * sample_width / width)))
    size = (sample_width, sample_height)
    previous_gray = _gray(prev, size)
    current_gray = _gray(cur, size)
    following_gray = _gray(next, size)

    # These maps point from a current-frame pixel to the corresponding sample
    # in each neighbour.  Their vector difference is an estimate of motion
    # during one complete 24 fps interval.
    to_previous = _flow(current_gray, previous_gray)
    to_following = _flow(current_gray, following_gray)
    velocity = 0.5 * (to_following - to_previous)
    magnitude = cv2.magnitude(velocity[..., 0], velocity[..., 1])

    # Align both neighbours all the way to the current frame and compare their
    # luminance.  Poor temporal reconstruction is typical at disocclusions,
    # highlights, subtitles and topology changes.  It attenuates the shutter
    # there, which prevents a bright double edge from becoming a long ghost.
    aligned_previous = _warp_small(previous_gray, to_previous)
    aligned_following = _warp_small(following_gray, to_following)
    residual = 0.5 * (
        cv2.absdiff(current_gray, aligned_previous).astype(np.float32)
        + cv2.absdiff(current_gray, aligned_following).astype(np.float32)
    )
    agreement = np.exp(-residual / (13.0 if style == "impact" else 10.0))
    # A small floor preserves a visible continuous trail on fast textured
    # wheels and guardrails, where perfect optical-flow reconstruction is not
    # possible.  The motion threshold still prevents static text from smearing.
    agreement = 0.18 + 0.82 * agreement

    effective = float(strength)
    threshold = profile.threshold / effective
    amount = np.clip((magnitude - threshold) / max(profile.maximum, 1e-6), 0.0, 1.0)
    amount = np.power(amount, profile.curve)
    # Preserve high-contrast object boundaries unless the temporal evidence is
    # unusually good.  This deliberately leaves the centre of a tracked car
    # crisper than the road, guardrail and nearby foreground.
    edge = cv2.Laplacian(current_gray, cv2.CV_32F, ksize=3)
    edge_guard = 1.0 / (1.0 + np.abs(edge) / 38.0)
    mask_small = amount * agreement * (0.38 + 0.62 * edge_guard)
    mask_small = cv2.GaussianBlur(mask_small, (0, 0), 1.1)

    # Integrate the current image continuously along the measured velocity.
    # Sampling one topology avoids exposing two detached object silhouettes
    # when the neighbouring frames contain large displacements or disocclusion.
    sx = width / sample_width
    sy = height / sample_height
    shutter_flow = cv2.resize(velocity, (width, height), interpolation=cv2.INTER_LINEAR)
    shutter_flow[..., 0] *= sx
    shutter_flow[..., 1] *= sy
    maximum = profile.maximum * effective
    length = cv2.magnitude(shutter_flow[..., 0], shutter_flow[..., 1])
    scale = np.minimum(1.0, maximum / np.maximum(length, 1e-5))
    shutter_flow *= scale[..., None]

    x, y = _grid(width, height)
    exposure = profile.exposure * effective
    accumulator = np.zeros_like(cur, dtype=np.float32)
    for position in np.linspace(-exposure, exposure, profile.taps, dtype=np.float32):
        sample = cv2.remap(
            cur,
            x + shutter_flow[..., 0] * position,
            y + shutter_flow[..., 1] * position,
            interpolation=cv2.INTER_LINEAR,
            borderMode=cv2.BORDER_REFLECT101,
        )
        accumulator += sample
    sample = accumulator * (1.0 / profile.taps)
    mask = cv2.resize(mask_small, (width, height), interpolation=cv2.INTER_LINEAR)
    mask = np.clip(mask * profile.blend * effective, 0.0, 0.92)[..., None]
    result = cur.astype(np.float32) * (1.0 - mask) + sample * mask
    return np.clip(result + 0.5, 0, 255).astype(np.uint8)


__all__ = ["apply"]
