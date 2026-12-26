#!/usr/bin/env python3
"""View-dependent highlight separation from multiview surface samples.

Interface
---------
``separate(rgb, valid, view, normal)`` accepts samples of the same surface
points across cameras:

    rgb      (N, K, 3)  linear RGB
    valid    (N, K)     0/1 visibility (bools are accepted too)
    view     (N, K, 3)  unit directions from point to camera
    normal   (N, 3)     unit surface normals

It returns a dict with

    base        (N, 3)     view-independent diffuse colour
    spec        (N, K, 3)  non-negative view-dependent highlight estimate
    confidence  (N,)       heuristic reliability in [0, 1]

The decomposition is performed across views of each point, never by a
single-frame spatial low-pass.  A highlight is an additive, non-negative,
view-dependent term.  At each point a robust low-radiance angular cluster is
used as the base: sorting the visible samples by luminance and averaging the
lowest fraction rejects views where an additive lobe is present.  The
remaining positive RGB residuals are the specular estimates.

This positivity envelope needs at least three distinct visible samples to
claim a separation.  Points with one or two samples use a median fallback
with zero specular and confidence <= 0.12.  A point with no usable samples
returns zeros and confidence zero.  Even with three samples a highlight that
is present in every view is indistinguishable from base colour; the geometry
and residual-spread terms in ``confidence`` lower the score when the angular
evidence is weak.  No illumination direction is assumed, so no single light
or BRDF model is imposed.
"""

from __future__ import annotations

import math

import numpy as np

__all__ = ["separate"]


_LUMA = np.array([0.2126, 0.7152, 0.0722], dtype=np.float64)
_EPS = 1e-12
_MIN_VIEWS = 3
_LOW_FRACTION = 0.35


def _unit_rows(values: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Normalise vectors along the last axis and report usable norms."""
    length = np.linalg.norm(values, axis=-1)
    ok = np.isfinite(length) & (length > _EPS)
    unit = values / np.maximum(length[..., None], _EPS)
    return unit, ok


def _masked_minmax(values: np.ndarray, mask: np.ndarray,
                   fill: float) -> tuple[np.ndarray, np.ndarray]:
    """Per-row min/max over masked lanes without Python loops."""
    present = mask.any(axis=1)
    vmax = np.where(mask, values, -np.inf).max(axis=1)
    vmin = np.where(mask, values, np.inf).min(axis=1)
    return (
        np.where(present, vmin, fill),
        np.where(present, vmax, fill),
    )


def separate(rgb, valid, view, normal) -> dict:
    """Separate diffuse base colour from view-dependent highlights.

    Parameters follow the module docstring.  Invalid, non-finite and
    degenerate (zero-length direction) samples are ignored conservatively.
    The implementation is vectorised in NumPy and makes no file, network or
    global-state access.
    """
    rgb_in = np.asarray(rgb)
    view_in = np.asarray(view)
    normal_in = np.asarray(normal)
    valid_in = np.asarray(valid)

    if rgb_in.ndim != 3 or rgb_in.shape[2] != 3:
        raise ValueError("rgb must have shape (N, K, 3)")
    n, k, _ = rgb_in.shape
    if valid_in.shape != (n, k):
        raise ValueError("valid must have shape (N, K)")
    if view_in.shape != (n, k, 3):
        raise ValueError("view must have shape (N, K, 3)")
    if normal_in.shape != (n, 3):
        raise ValueError("normal must have shape (N, 3)")
    if np.issubdtype(rgb_in.dtype, np.floating):
        out_dtype = np.float32 if rgb_in.dtype.itemsize < 8 else np.float64
    else:
        out_dtype = np.float64

    rgb64 = rgb_in.astype(np.float64, copy=False)
    view64 = view_in.astype(np.float64, copy=False)
    normal64 = normal_in.astype(np.float64, copy=False)
    valid_b = np.asarray(valid_in, dtype=bool)

    if n == 0:
        empty_base = np.zeros((0, 3), dtype=out_dtype)
        empty_spec = np.zeros((0, k, 3), dtype=out_dtype)
        return {
            "base": empty_base,
            "spec": empty_spec,
            "confidence": np.zeros((0,), dtype=out_dtype),
        }

    # Geometry is usable only where every coordinate is finite.  A zero
    # normal or view cannot supply an angular confidence estimate.
    view_unit, view_ok = _unit_rows(view64)
    normal_len = np.linalg.norm(normal64, axis=1)
    normal_ok = np.isfinite(normal_len) & (normal_len > _EPS)
    normal_unit = normal64 / np.maximum(normal_len[:, None], _EPS)

    ok = (
        valid_b
        & np.isfinite(rgb64).all(axis=2)
        & np.isfinite(view64).all(axis=2)
        & view_ok
        & normal_ok[:, None]
    )
    # Negative linear radiance is not a measurement we trust.  Leave such
    # lanes out instead of letting them masquerade as negative highlights.
    ok &= (rgb64 >= 0.0).all(axis=2)

    counts = ok.sum(axis=1)
    base = np.zeros((n, 3), dtype=np.float64)
    spec = np.zeros((n, k, 3), dtype=np.float64)
    confidence = np.zeros((n,), dtype=np.float64)

    # Fallback for sparse points: a per-channel median over available views,
    # no claimed highlight, and explicitly low confidence.
    available = counts > 0
    if available.any():
        rgb_masked = np.where(ok[..., None], rgb64, np.nan)
        # np.nanmedian emits an all-NaN warning for the zero-sample rows, so
        # compute on the non-empty subset only.
        with np.errstate(all="ignore"):
            import warnings

            with warnings.catch_warnings():
                warnings.simplefilter("ignore", category=RuntimeWarning)
                fallback = np.nanmedian(rgb_masked[available], axis=1)
        base[available] = fallback
        confidence[available] = 0.06 * counts[available]
        confidence[available] = np.minimum(confidence[available], 0.12)

    enough = counts >= _MIN_VIEWS
    if enough.any():
        idx = np.flatnonzero(enough)
        sub_rgb = rgb64[idx]
        sub_ok = ok[idx]
        sub_counts = counts[idx]
        m = sub_counts

        lum = np.sum(sub_rgb * _LUMA[None, None, :], axis=2)
        sort_key = np.where(sub_ok, lum, np.inf)
        order = np.argsort(sort_key, axis=1, kind="stable")
        sorted_rgb = np.take_along_axis(sub_rgb, order[..., None], axis=1)
        sorted_lum = np.take_along_axis(lum, order, axis=1)
        sorted_ok = np.take_along_axis(sub_ok, order, axis=1)

        # Lowest 35 percent (at least two views) form the robust angular
        # baseline.  With highlights in fewer than ~65 percent of views this
        # selects only diffuse-angle samples.
        take = np.maximum(2, np.ceil(_LOW_FRACTION * m).astype(np.int64))
        take = np.minimum(take, m)
        rank = np.arange(k, dtype=np.int64)[None, :]
        selected = (rank < take[:, None]) & sorted_ok
        selected_count = np.maximum(selected.sum(axis=1), 1)
        local_base = (
            np.sum(np.where(selected[..., None], sorted_rgb, 0.0), axis=1)
            / selected_count[:, None]
        )
        local_base = np.maximum(local_base, 0.0)
        base[idx] = local_base

        residual = sub_rgb - local_base[:, None, :]
        local_spec = np.maximum(residual, 0.0)
        local_spec = np.where(sub_ok[..., None], local_spec, 0.0)
        spec[idx] = local_spec

        # Within-baseline spread estimates sample noise.  It is used only by
        # confidence, not as a spatial filter on the colours.
        dev = np.where(selected[..., None], sorted_rgb - local_base[:, None, :], 0.0)
        denom = np.maximum(selected_count - 1, 1)[:, None]
        variance = np.sum(dev * dev, axis=1) / denom
        noise = np.sqrt(np.maximum(variance.mean(axis=1), 0.0))
        bright = np.maximum(local_base.mean(axis=1), 0.05)
        noise_rel = np.clip(noise / bright, 0.0, 1.0)
        noise_score = 1.0 / (1.0 + 3.0 * noise_rel)

        # Angular support: how far the cameras are from one another, plus
        # how wide the sampled cos(view, normal) range is.  The resultant
        # vector gives mean pairwise chord distance without an O(K^2) loop.
        sub_view = view_unit[idx]
        sub_normal = normal_unit[idx]
        result = np.sum(np.where(sub_ok[..., None], sub_view, 0.0), axis=1)
        resultant = np.linalg.norm(result, axis=1) / m
        mean_dot = np.clip(1.0 - (resultant * resultant), 0.0, 2.0)
        chord = np.sqrt(mean_dot * (m / np.maximum(m - 1, 1)))
        direction_score = np.clip(chord / math.sqrt(0.45), 0.0, 1.0)

        cosine = np.abs(np.sum(sub_view * sub_normal[:, None, :], axis=2))
        cosine = np.clip(cosine, 0.0, 1.0)
        cos_min, cos_max = _masked_minmax(cosine, sub_ok, 0.0)
        cos_span = np.where(sub_ok.any(axis=1), cos_max - cos_min, 0.0)
        incidence_score = np.clip(cos_span / 0.45, 0.0, 1.0)
        geometry_score = 0.4 + 0.6 * (
            0.5 * direction_score + 0.5 * incidence_score
        )

        # Fraction of views that remain near the low-radiance envelope.
        # A large fraction means several independent views anchor the base;
        # a small fraction means the angular evidence is more ambiguous.
        residual_lum = residual @ _LUMA
        near_threshold = np.maximum(3.0 * noise, 0.015)
        near_base = (np.abs(residual_lum) <= near_threshold[:, None]) & sub_ok
        base_fraction = near_base.sum(axis=1) / m
        anchor_score = 0.5 + 0.5 * np.clip(base_fraction / 0.6, 0.0, 1.0)

        support_score = 1.0 - np.exp(-(m - 2.0) / 2.5)
        score = (
            support_score
            * geometry_score
            * noise_score
            * anchor_score
        )
        confidence[idx] = np.clip(score, 0.0, 1.0)

    # Ensure finite, correctly ranged outputs even for unusual inputs.
    base = np.nan_to_num(base, nan=0.0, posinf=0.0, neginf=0.0)
    spec = np.nan_to_num(spec, nan=0.0, posinf=0.0, neginf=0.0)
    confidence = np.clip(np.nan_to_num(confidence, nan=0.0), 0.0, 1.0)
    return {
        "base": base.astype(out_dtype, copy=False),
        "spec": spec.astype(out_dtype, copy=False),
        "confidence": confidence.astype(out_dtype, copy=False),
    }


def _make_synthetic(seed: int = 51):
    """Return a multiview synthetic case with exact base/spec truth."""
    rng = np.random.default_rng(seed)
    n, k = 384, 7

    # Normals around the upper hemisphere and cameras spread around each
    # normal.  Some views are deliberately dropped to exercise sparse rows.
    normal = rng.normal(size=(n, 3))
    normal[:, 2] = np.abs(normal[:, 2]) + 0.25
    normal /= np.linalg.norm(normal, axis=1, keepdims=True)
    tangent_seed = rng.normal(size=(n, 3))
    tangent = tangent_seed - normal * np.sum(tangent_seed * normal, axis=1)[:, None]
    tangent /= np.linalg.norm(tangent, axis=1, keepdims=True)
    bitangent = np.cross(normal, tangent)
    angle = np.linspace(-1.15, 1.15, k)[None, :]
    azimuth = 2.0 * math.pi * rng.random(n)[:, None]
    view = (
        normal[:, None, :] * np.cos(angle)[..., None]
        + tangent[:, None, :] * (np.sin(angle) * np.cos(azimuth))[..., None]
        + bitangent[:, None, :] * (np.sin(angle) * np.sin(azimuth))[..., None]
    )
    view /= np.linalg.norm(view, axis=2, keepdims=True)

    base_true = rng.uniform(0.05, 0.55, size=(n, 3))
    light = np.array([0.35, -0.55, 0.75])
    light /= np.linalg.norm(light)
    half = view + light[None, None, :]
    half /= np.maximum(np.linalg.norm(half, axis=2, keepdims=True), 1e-9)
    ndh = np.clip(np.sum(normal[:, None, :] * half, axis=2), 0.0, 1.0)
    lobe = np.where(ndh > 0.0, ndh ** 35, 0.0)
    amplitude = rng.uniform(0.15, 0.9, size=(n, 1))
    tint = rng.uniform(0.75, 1.0, size=(n, 1, 3))
    spec_true = amplitude[:, :, None] * lobe[:, :, None] * tint

    rgb = base_true[:, None, :] + spec_true
    rgb += rng.normal(scale=0.0025, size=rgb.shape)
    valid = rng.random((n, k)) > 0.18
    valid[:16] = False  # explicit no-visible rows
    valid[16:24, 1:] = False  # only one or two usable views
    view = np.where(valid[..., None], view, 0.0)
    rgb = np.where(valid[..., None], rgb, 0.0)
    return rgb, valid.astype(np.uint8), view, normal, base_true, spec_true


def _synthetic_test() -> None:
    """Check known truth and the no-visible fallback without writing files."""
    rgb, valid, view, normal, base_true, spec_true = _make_synthetic()
    out = separate(rgb, valid, view, normal)
    base, spec, confidence = out["base"], out["spec"], out["confidence"]

    assert base.shape == (rgb.shape[0], 3)
    assert spec.shape == rgb.shape
    assert confidence.shape == (rgb.shape[0],)
    for value in (base, spec, confidence):
        assert np.isfinite(value).all()
    assert (base >= 0).all() and (spec >= 0).all()
    assert (confidence >= 0).all() and (confidence <= 1).all()

    counts = np.asarray(valid, bool).sum(axis=1)
    enough = counts >= _MIN_VIEWS
    opaque = enough & (counts <= 6)  # exclude the synthetic one/two-view rows
    # Three or more views must resolve the highlight rather than fold it in.
    base_mae = np.mean(np.abs(base[opaque] - base_true[opaque]))
    assert base_mae < 0.018, base_mae
    spec_mae = np.mean(
        np.abs(spec[opaque] - np.where(valid[opaque][..., None], spec_true[opaque], 0.0))
    )
    assert spec_mae < 0.035, spec_mae
    assert np.mean(confidence[opaque]) > 0.3

    # All-invalid and one-view rows take the low-confidence fallback.
    assert np.all(confidence[:16] == 0.0)
    assert np.all(base[:16] == 0.0) and np.all(spec[:16] == 0.0)
    sparse = (counts > 0) & ~enough
    assert np.all(confidence[sparse] <= 0.12)
    assert np.all(spec[sparse] == 0.0)

    zero_rgb = np.zeros((5, 4, 3), dtype=np.float32)
    zero_valid = np.zeros((5, 4), dtype=np.uint8)
    zero_view = np.zeros((5, 4, 3), dtype=np.float32)
    zero_normal = np.zeros((5, 3), dtype=np.float32)
    zero = separate(zero_rgb, zero_valid, zero_view, zero_normal)
    assert zero["base"].shape == (5, 3)
    assert zero["spec"].shape == (5, 4, 3)
    assert np.all(zero["base"] == 0.0) and np.all(zero["spec"] == 0.0)
    assert np.all(zero["confidence"] == 0.0)
    assert np.isfinite(zero["confidence"]).all()

    print(
        "finish51 synthetic: base_mae=%.5f spec_mae=%.5f "
        "mean_conf=%.3f zero_conf_max=%.3f"
        % (
            base_mae,
            spec_mae,
            float(np.mean(confidence[opaque])),
            float(confidence[:16].max()),
        )
    )


if __name__ == "__main__":
    _synthetic_test()
