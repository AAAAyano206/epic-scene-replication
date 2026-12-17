"""Repair tow-cable attachment continuity in three generated takes.

The repairs relocate generated cable ends while deliberately leaving the
trucks, vault and every other take untouched.

``repair`` is designed to be called by the final frame compositor before crop
and colour work.  Input and output are BGR uint8 frames at 1344 x 768.
"""

from __future__ import annotations

import cv2 as cv
import numpy as np


_KEYS = np.array([0, 30, 60, 90, 123], dtype=np.float32)

# Manually reviewed source geometry.  Each row is x, y in the uncropped H3
# frame.  The far endpoint is where the original cable disappears behind the
# vault, so the repair preserves the generated load direction.
_GEOMETRY = {
    "left": {
        "old_start": np.array(
            [[182, 269], [242, 294], [286, 297], [302, 291], [334, 285]],
            dtype=np.float32,
        ),
        "vault": np.array(
            [[408, 390], [438, 410], [468, 409], [481, 392], [494, 390]],
            dtype=np.float32,
        ),
        "receiver": np.array(
            [[129, 313], [100, 324], [148, 317], [152, 296], [191, 299]],
            dtype=np.float32,
        ),
    },
    "right": {
        "old_start": np.array(
            [[1133, 259], [1075, 292], [1046, 299], [1018, 292], [1017, 289]],
            dtype=np.float32,
        ),
        "vault": np.array(
            [[930, 377], [909, 391], [896, 409], [868, 391], [882, 375]],
            dtype=np.float32,
        ),
        "receiver": np.array(
            [[1244, 311], [1262, 322], [1220, 314], [1225, 299], [1187, 302]],
            dtype=np.float32,
        ),
    },
}

_SWEEP_KEYS = np.array([0, 3, 15, 30, 45, 57], dtype=np.float32)
_SWEEP_GEOMETRY = {
    "receiver": np.array(
        [[760, 396], [758, 396], [704, 392], [588, 372], [547, 352], [529, 335]],
        dtype=np.float32,
    ),
}

_SWEEP_ERASE_KEYS=np.array([0,5,10,15,20,25,30,35,40,45,50,55,57],np.float32)
_SWEEP_ERASE_GEOMETRY = {
    "start": np.array([[468,383],[468,383],[463,385],[448,392],[436,395],
        [415,391],[393,391],[384,390],[381,384],[384,384],[418,391],[423,371],[443,373]],np.float32),
    "vault": np.array([[874,508],[874,508],[868,511],[859,512],[846,513],
        [820,506],[790,501],[735,490],[689,476],[648,461],[614,456],[588,438],[577,432]],np.float32)
}

_PIVOT_KEYS = np.array([0, 16, 32, 48, 64, 80, 87], dtype=np.float32)
_PIVOT_GEOMETRY = {
    "receiver": np.array(
        [[187, 310], [179, 302], [153, 287], [108, 276], [89, 260], [115, 245], [128, 239]],
        dtype=np.float32,
    ),
    # End at the near edge of the blue truck.  The rest of this cable is
    # physically behind that truck, while the two generated lines on its far
    # side continue toward the vault.
    "blue_occlusion": np.array(
        [[270, 332], [265, 323], [247, 306], [217, 294], [181, 279], [173, 257], [160, 249]],
        dtype=np.float32,
    ),
}


def _point(
    track: np.ndarray,
    frame_index: int,
    keys: np.ndarray = _KEYS,
) -> np.ndarray:
    """Linearly interpolate a reviewed coordinate track."""

    frame_index = int(np.clip(frame_index, int(keys[0]), int(keys[-1])))
    return np.array(
        [np.interp(frame_index, keys, track[:, axis]) for axis in range(2)],
        dtype=np.float32,
    )


def _curve(start: np.ndarray, end: np.ndarray, frame_index: int) -> np.ndarray:
    """Return a taut cable with a restrained load-induced bow."""

    t = np.linspace(0.0, 1.0, 65, dtype=np.float32)
    points = start[None, :] * (1.0 - t[:, None]) + end[None, :] * t[:, None]
    # Keep the bow sub-pixel at the ends and below three pixels at mid-span.
    # A slow phase change prevents a perfectly static computer-drawn contour.
    bow = (2.1 + 0.35 * np.sin(frame_index * 0.13)) * 4.0 * t * (1.0 - t)
    points[:, 1] += bow
    return np.rint(points).astype(np.int32)


def _erase_old_cable(
    frame: np.ndarray,
    start: np.ndarray,
    end: np.ndarray,
    width: int = 11,
) -> np.ndarray:
    """Remove one generated cable with a narrow, feathered inpaint mask."""

    mask = np.zeros(frame.shape[:2], dtype=np.uint8)
    # The reviewed start lies where the line leaves the wheel.  Extend the mask
    # backwards through the small wheel overlap so the inpaint does not retain
    # a short, visually obvious second cable.
    direction = end - start
    direction /= max(float(np.linalg.norm(direction)), 1.0)
    start = start - direction * 12.0
    # Stop just short of the vault so its edge and the generated occlusion stay
    # intact.  The replacement cable covers the remaining transition.
    finish = start * 0.035 + end * 0.965
    cv.line(
        mask,
        tuple(np.rint(start).astype(int)),
        tuple(np.rint(finish).astype(int)),
        255,
        width,
        cv.LINE_AA,
    )
    mask = cv.GaussianBlur(mask, (5, 5), 0.85)
    mask = np.where(mask > 40, 255, 0).astype(np.uint8)
    return cv.inpaint(frame, mask, 3.5, cv.INPAINT_TELEA)


def _erase_sweep_cable(
    frame: np.ndarray,
    frame_index: int,
    start: np.ndarray,
    end: np.ndarray,
) -> np.ndarray:
    """Remove the reviewed upper strand without touching the lower cable."""

    direction = end - start
    direction /= max(float(np.linalg.norm(direction)), 1.0)
    # Leave the last few pixels under the vault edge.  The replacement reaches
    # the edge and covers this transition, while the mask never enters the
    # steel face.
    visible_end = end - direction * 7.0
    t = np.linspace(0.0, 1.0, 96, dtype=np.float32)
    points = start[None, :] * (1.0 - t[:, None]) + visible_end[None, :] * t[:, None]
    bow = (-1.6 + 0.25 * np.sin(frame_index * 0.11)) * 4.0 * t * (1.0 - t)
    points[:, 1] += bow
    points = np.rint(points).astype(np.int32)
    points = np.vstack((np.rint(start - direction * 9.0).astype(np.int32), points))

    mask = np.zeros(frame.shape[:2], dtype=np.uint8)
    cv.polylines(mask, [points], False, 255, 15, cv.LINE_AA)
    mask = cv.GaussianBlur(mask, (3, 3), 0.65)
    mask = np.where(mask > 40, 255, 0).astype(np.uint8)

    # Use the texture of intact panels and pavement above and below the tracked band.
    filled=cv.inpaint(frame,mask,3,cv.INPAINT_NS)
    return filled


def _draw_cable(
    frame: np.ndarray,
    points: np.ndarray,
    receiver: np.ndarray,
    frame_index: int,
    opacity: float = 0.20,
) -> None:
    """Composite a dark braided cable and a small receiver/shackle."""

    overlay = frame.copy()
    # Use one narrow body.  A dark outline around a bright core reads as two
    # parallel lines in smoke, which is precisely the continuity error being
    # corrected here.
    cv.polylines(overlay, [points], False, (52, 56, 56), 2, cv.LINE_AA)

    # Broken highlights imitate twisted strands and survive motion blur better
    # than a single bright vector line.  Offset the phase per frame so the
    # texture moves with the cable rather than sticking to the screen.
    phase = frame_index % 6
    for first in range(phase, len(points) - 2, 6):
        last = min(first + 2, len(points) - 1)
        cv.line(
            overlay,
            tuple(points[first]),
            tuple(points[last]),
            (142, 148, 147),
            1,
            cv.LINE_AA,
        )
    opacity = float(np.clip(opacity, 0.0, 1.0))
    cv.addWeighted(overlay, opacity, frame, 1.0 - opacity, 0.0, frame)


def _repair_sweep(frame_index: int, frame: np.ndarray) -> np.ndarray:
    """Reconnect the upper cable to blue until the vault occludes that truck."""

    # From frame 58 onward the blue truck and its cable are behind the vault.
    if not 0 <= frame_index <= 57:
        return frame
    old_start = _point(
        _SWEEP_ERASE_GEOMETRY["start"], frame_index, _SWEEP_ERASE_KEYS
    )
    vault = _point(
        _SWEEP_ERASE_GEOMETRY["vault"], frame_index, _SWEEP_ERASE_KEYS
    )
    receiver = _point(_SWEEP_GEOMETRY["receiver"], frame_index, _SWEEP_KEYS)
    output = _erase_sweep_cable(frame.copy(), frame_index, old_start, vault)
    # Fade the replacement as the blue truck passes behind the vault.  This
    # avoids drawing a line over the occluding steel face in frames 58 onward.
    visibility = float(np.clip((58 - frame_index) / 7.0, 0.0, 1.0))
    _draw_cable(
        output,
        _curve(receiver, vault, frame_index),
        receiver,
        frame_index,
        opacity=0.54 * visibility,
    )
    return output


def _repair_pivot(frame_index: int, frame: np.ndarray) -> np.ndarray:
    """Add only the short yellow-cable section visible before blue occludes it."""

    if not 0 <= frame_index <= 87:
        return frame
    receiver = _point(_PIVOT_GEOMETRY["receiver"], frame_index, _PIVOT_KEYS)
    occlusion = _point(
        _PIVOT_GEOMETRY["blue_occlusion"], frame_index, _PIVOT_KEYS
    )
    output = frame.copy()
    _draw_cable(
        output,
        _curve(receiver, occlusion, frame_index),
        receiver,
        frame_index,
        opacity=0.18,
    )
    return output


def repair(name: str, ix: int, frame: np.ndarray) -> np.ndarray:
    """Return the repaired frame, or the original frame for every other take."""

    if name not in {"mass", "sweep", "pivot"}:
        return frame
    if frame.dtype != np.uint8 or frame.shape != (768, 1344, 3):
        raise ValueError("cable repair expects a 1344x768 BGR uint8 frame")
    if name == "sweep":
        return _repair_sweep(int(ix), frame)
    if name == "pivot":
        return _repair_pivot(int(ix), frame)
    if not 0 <= int(ix) <= 123:
        return frame

    output = frame.copy()
    tracks = []
    for side in ("left", "right"):
        geometry = _GEOMETRY[side]
        old_start = _point(geometry["old_start"], ix)
        vault = _point(geometry["vault"], ix)
        receiver = _point(geometry["receiver"], ix)
        output = _erase_old_cable(output, old_start, vault)
        tracks.append((receiver, _curve(receiver, vault, ix)))

    for receiver, points in tracks:
        _draw_cable(output, points, receiver, ix)
    return output


__all__ = ["repair"]
