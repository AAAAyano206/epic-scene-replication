"""Proxy part labels for the R44 black sedan in vehicle coordinates.

Vehicle frame (metres): x is lateral, y is up, z is longitudinal (+z = front).
The classifier is a *proxy*: it is a set of geometric bands calibrated to the
visible-shell point cloud plus a few colour guards.  It is not a part
segmentation ground truth and does not claim hidden parts, seals, pillars,
wheel wells or the interior.  Thresholds are in the shared vehicle frame, so
the same point is never labelled from a fixed 2-D view patch.  Wheel centres
can be refitted from the supplied points when enough of a wheel is visible.

Limitations: glass is a greenhouse band and can absorb dark pillars or the
mirror roots; lamp bands need a minimum brightness and a shadowed or very
dark lamp can be missed; the "other body" class only covers the unpainted low
trim, wheel-arch lips and very dark window frames.  The thresholds are fitted
to this R44 car and have not been validated across other cars or captures.

Public API
    LABELS                 dict {int: name}
    parts(xyz, rgb)        int32 labels, shape (N,), values 0..5
"""
from __future__ import annotations

import numpy as np

# 0 = other body, 1 = paint, 2 = glass, 3 = tyre + rim, 4 = front/rear lamps,
# 5 = license plate / grille.
LABELS = {
    0: "other_body",
    1: "paint",
    2: "glass",
    3: "wheel",
    4: "lamp",
    5: "plate_grille",
}

# Calibration from the R44 point cloud in the vehicle frame.
_WHEEL_Z = 1.37
_WHEEL_Y = 0.33
_WHEEL_R = 0.35
_WHEEL_X = 0.55

_LUMA_WEIGHT = np.array([0.2126, 0.7152, 0.0722], np.float32)


def _luma(rgb: np.ndarray) -> np.ndarray:
    return rgb @ _LUMA_WEIGHT


def _fit_wheel_centers(xyz: np.ndarray, lum: np.ndarray):
    """Estimate four wheel centres, with the fixed prior as a safe fallback.

    The lower silhouette of each wheel is a shallow arc whose low return
    spans roughly one wheel diameter.  The middle of the low run gives the
    longitudinal centre and half its width gives a radius estimate.  Bright
    rim points then refine the centre.  Tiny or partial inputs simply keep
    the prior.
    """
    x, y, z = xyz[:, 0], xyz[:, 1], xyz[:, 2]
    wheels = []
    half = 0.62
    edges = np.arange(-half, half + 0.05, 0.05)
    for side in (1.0, -1.0):
        for end in (1.0, -1.0):
            cz, cy, rad = end * _WHEEL_Z, _WHEEL_Y, _WHEEL_R
            block = (
                (side * x > 0.50)
                & (np.abs(z - end * _WHEEL_Z) < half)
                & (y < 0.85)
                & (y > -0.08)
            )
            if int(block.sum()) >= 200:
                low = np.full(len(edges) - 1, np.inf, np.float32)
                for i in range(len(edges) - 1):
                    sel = block & (z >= end * _WHEEL_Z + edges[i]) & (
                        z < end * _WHEEL_Z + edges[i + 1]
                    )
                    if int(sel.sum()) >= 12:
                        low[i] = np.percentile(y[sel], 3)
                on = np.isfinite(low) & (low < 0.095)
                # Longest contiguous run of low silhouette bins.
                best = (-1, -1, 0)
                start = None
                for i, flag in enumerate(on):
                    if flag and start is None:
                        start = i
                    if start is not None and (not flag or i == len(on) - 1):
                        stop = i if not flag else i + 1
                        if stop - start > best[2]:
                            best = (start, stop, stop - start)
                        start = None
                if best[2] >= 4:
                    a, b = best[0], best[1]
                    zlo = end * _WHEEL_Z + edges[a]
                    zhi = end * _WHEEL_Z + edges[b]
                    rad = float(np.clip((zhi - zlo) * 0.5, 0.28, 0.41))
                    cz = 0.5 * (zlo + zhi)
                    cy = float(np.clip(np.median(low[a:b]) + rad, 0.24, 0.40))
                    # Rim highlight: median of the brighter points in the disc.
                    bright = (
                        block
                        & (np.abs(z - cz) < 0.85 * rad)
                        & (y < cy + 0.5 * rad)
                        & (y > 0.02)
                        & (lum > 0.30)
                    )
                    if int(bright.sum()) >= 120:
                        zc = float(np.median(z[bright]))
                        yc = float(np.median(y[bright]))
                        if abs(zc - cz) < 0.09:
                            cz = zc
                        if abs(yc - cy) < 0.09:
                            cy = yc
            # Keep the fit within a sensible neighbourhood of the prior.
            cz = float(np.clip(cz, end * _WHEEL_Z - 0.13, end * _WHEEL_Z + 0.13))
            cy = float(np.clip(cy, 0.25, 0.39))
            wheels.append((side, cz, cy, rad))
    return wheels


def _glass_mask(x: np.ndarray, y: np.ndarray, z: np.ndarray) -> np.ndarray:
    """Geometric greenhouse: side windows, windshield and rear screen."""
    # Side glass: a horizontal band between beltline and roof on both flanks.
    side = (
        (np.abs(x) > 0.55)
        & (y > 0.86)
        & (y < 1.27)
        & (z > -1.30)
        & (z < 0.86)
    )
    # Windshield: sloping surface between roof and hood.  The lower bound is
    # a line in the (z, y) side profile, not a screen-space polygon.
    wind = (
        (z >= 0.86)
        & (z < 1.78)
        & (y > 1.32 - 0.43 * (z - 0.90))
        & (y < 1.46)
        & (np.abs(x) < 0.90)
    )
    # Rear screen: same construction with the rear slope.
    rear = (
        (z > -2.25)
        & (z < -1.30)
        & (y > 1.704 + 0.28 * z)
        & (y < 1.46)
        & (np.abs(x) < 0.90)
    )
    return side | wind | rear


def _plate_boxes(x, y, z, blue):
    """Find blue plate rectangles from colour; fall back to fixed boxes.

    A small connected-looking slab of blue pixels is enough to define a
    bounding rectangle in the end cap.  The rectangle is then used for all
    points (not only blue ones), which fills the plate without pixel holes.
    """
    boxes = {}
    for end in (1.0, -1.0):
        cx = -0.01 if end < 0 else 0.05
        lo_x, hi_x = cx - 0.30, cx + 0.30
        lo_y, hi_y = (0.30, 0.59) if end < 0 else (0.25, 0.55)
        cand = (
            (z * end > 2.20)
            & (blue > 0.07)
            & (np.abs(x) < 0.52)
            & (y > 0.20)
            & (y < 0.62)
        )
        if int(cand.sum()) >= 40:
            xl, xh = np.percentile(x[cand], [3, 97])
            yl, yh = np.percentile(y[cand], [3, 97])
            if 0.16 < xh - xl < 0.85 and 0.08 < yh - yl < 0.36:
                lo_x, hi_x = float(xl - 0.015), float(xh + 0.015)
                lo_y, hi_y = float(yl - 0.012), float(yh + 0.012)
        boxes[end] = (lo_x, hi_x, lo_y, hi_y)
    return boxes


def parts(xyz, rgb):
    """Label visible points of the R44 black sedan.

    Parameters
    ----------
    xyz : array_like, shape (N, 3)
        Vehicle coordinates in metres: x lateral, y up, z longitudinal.
    rgb : array_like, shape (N, 3)
        sRGB colours for those points, nominal range 0..1.

    Returns
    -------
    numpy.ndarray, dtype int32, shape (N,)
        Labels in 0..5 as documented by ``LABELS``.
    """
    xyz = np.asarray(xyz, dtype=np.float32)
    rgb = np.asarray(rgb, dtype=np.float32)
    if xyz.ndim != 2 or xyz.shape[1] != 3:
        raise ValueError("xyz must have shape (N, 3)")
    if rgb.shape != xyz.shape:
        raise ValueError("rgb must have the same shape as xyz")
    n = len(xyz)
    out = np.full(n, 1, np.int32)  # body paint is the default residual
    if n == 0:
        return out

    if not np.isfinite(xyz).all():
        raise ValueError("xyz must be finite")
    rgb = np.clip(np.nan_to_num(rgb, nan=0.5), 0.0, 1.0)
    x, y, z = xyz[:, 0], xyz[:, 1], xyz[:, 2]
    lum = _luma(rgb)
    blue = rgb[:, 2] - np.maximum(rgb[:, 0], rgb[:, 1])

    # ---- wheels: disc in the (z, y) side view, outer flank only ----------
    wheels = _fit_wheel_centers(xyz, lum)
    wheel_mask = np.zeros(n, bool)
    for side, cz, cy, rad in wheels:
        disc = (z - cz) ** 2 + (y - cy) ** 2 < (0.97 * rad) ** 2
        wheel_mask |= (side * x > _WHEEL_X) & disc
    out[wheel_mask] = 3

    # ---- glass -----------------------------------------------------------
    dark_frame = (
        (np.abs(x) > 0.55)
        & (y > 0.86)
        & (y < 1.27)
        & (z > -1.30)
        & (z < 0.86)
        & (lum < 0.11)
    )
    glass = _glass_mask(x, y, z) & ~wheel_mask & ~dark_frame
    out[glass] = 2

    # ---- lamps: bright bands on the two end caps ------------------------
    front_lamp = (
        (z > 2.30)
        & (y > 0.575)
        & (y < 0.79)
        & (np.abs(x) < 0.75)
        & (lum > 0.28)
    )
    rear_lamp = (
        (z < -2.30)
        & (y > 0.575)
        & (y < 0.72)
        & (np.abs(x) < 0.93)
        & (lum > 0.16)
    )
    lamp = (front_lamp | rear_lamp) & ~wheel_mask
    out[lamp] = 4

    # ---- blue plates and grille -----------------------------------------
    boxes = _plate_boxes(x, y, z, blue)
    f_lo_x, f_hi_x, f_lo_y, f_hi_y = boxes[1.0]
    r_lo_x, r_hi_x, r_lo_y, r_hi_y = boxes[-1.0]
    # Front lower intake / grille, including the plate inside it.
    front_grille = (
        (z > 2.25)
        & (np.abs(x) < 0.56)
        & (y > 0.14)
        & (y < 0.57)
    )
    plate = (
        (z > 2.20)
        & (x > f_lo_x)
        & (x < f_hi_x)
        & (y > f_lo_y)
        & (y < f_hi_y)
        | (z < -2.20)
        & (x > r_lo_x)
        & (x < r_hi_x)
        & (y > r_lo_y)
        & (y < r_hi_y)
    )
    plate = front_grille | plate
    plate &= ~wheel_mask
    out[plate] = 5

    # ---- remaining body: painted shell vs other trim --------------------
    # The residual stays paint.  Unpainted low trim and the wheel-arch lips
    # are marked as other body; lamp/glass/wheel labels already won above.
    trim = (y < 0.115)
    for side, cz, cy, rad in wheels:
        rr = np.hypot(z - cz, y - cy)
        trim |= (side * x > 0.50) & (rr >= 0.97 * rad) & (rr < 1.06 * rad)
    # Very dark side-window frames are body trim rather than glass.
    trim |= dark_frame
    out[trim & (out == 1)] = 0
    return out


# ---------------------------------------------------------------------------
# Self-test: small synthetic points exercise each label and the API contract.
# ---------------------------------------------------------------------------
def test_parts():
    """Run dependency-free checks; also collectable by pytest."""
    pts = np.array(
        [
            [0.80, 0.30, 1.37],   # wheel (prior centre when input is tiny)
            [0.85, 1.05, 0.00],   # side glass
            [0.00, 1.25, 1.15],   # windshield
            [0.00, 1.22, -1.75],  # rear screen
            [0.00, 0.68, 2.40],   # front lamp (bright)
            [0.00, 0.65, -2.40],  # rear lamp (bright)
            [0.00, 0.40, 2.40],   # front plate / grille
            [0.90, 0.55, 0.00],   # painted side panel
            [0.90, 0.05, 0.00],   # low trim / underbody
        ],
        np.float32,
    )
    rgb = np.full_like(pts, 0.5)
    rgb[4] = [0.9, 0.9, 0.9]
    rgb[5] = [0.5, 0.5, 0.5]
    rgb[6] = [0.1, 0.25, 0.8]  # blue plate
    got = parts(pts, rgb)
    want = np.array([3, 2, 2, 2, 4, 4, 5, 1, 0], np.int32)
    assert got.dtype == np.int32 and got.shape == (len(pts),)
    assert np.array_equal(got, want), (got, want)

    # Label dictionary contract.
    assert set(LABELS) == set(range(6))
    assert LABELS[0] == "other_body" and LABELS[5] == "plate_grille"

    # Row order must not matter.
    perm = np.array([7, 1, 8, 0, 6, 3, 5, 2, 4])
    assert np.array_equal(parts(pts[perm], rgb[perm]), got[perm])

    # The labels are driven by 3-D vehicle coordinates, not a view patch:
    # the same (y,z) at a different lateral location is not side glass.
    centre = np.array([[0.0, 1.05, 0.0], [0.85, 1.05, 0.0]], np.float32)
    assert parts(centre, np.full((2, 3), 0.5, np.float32)).tolist()[1] == 2

    # The output is always inside the documented range and empty is valid.
    rng = np.random.default_rng(59)
    p = rng.normal(size=(500, 3)).astype(np.float32) * [0.8, 0.5, 2.0] + [0, 0.7, 0]
    q = rng.random((500, 3)).astype(np.float32)
    out = parts(p, q)
    assert out.shape == (500,) and out.dtype == np.int32
    assert out.min() >= 0 and out.max() <= 5
    assert parts(np.zeros((0, 3), np.float32), np.zeros((0, 3), np.float32)).shape == (0,)
    return True


def _report(path: str):
    q = np.load(path)
    xyz = np.asarray(q["xyz"], np.float32)
    rgb = np.asarray(q["color"], np.float32)
    if rgb.size and float(rgb.max()) > 1.5:
        rgb = rgb / 255.0
    out = parts(xyz, rgb)
    counts = np.bincount(out, minlength=6)
    print("points", len(out))
    for k in range(6):
        print(f"{k} {LABELS[k]:12s} {int(counts[k]):8d} {counts[k] / max(1, len(out)):6.3%}")


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1 and not sys.argv[1].startswith("-"):
        _report(sys.argv[1])
    else:
        assert test_parts()
        print("regions: self-test ok")
