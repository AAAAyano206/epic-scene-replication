"""Fit reprojected car-paint observations with robust, camera-balanced IRLS.

Model: rgb = base + diffuse + specular_scale * specular[k].
All inputs are treated as read-only. No randomness is used by fit().
"""
import json
import sys
import numpy as np

_TINY = 1e-12


def _wmedian(x, w):
    order = np.argsort(x)
    cw = np.cumsum(np.asarray(w)[order])
    return float(x[order][np.searchsorted(cw, 0.5 * cw[-1])])


def _view_weights(views):
    _, inv, counts = np.unique(views, return_inverse=True, return_counts=True)
    return 1.0 / counts[inv]


def _solve(y, s, w):
    wsum = w.sum()
    ym = (w[:, None] * y).sum(axis=0) / wsum
    sm = (w[:, None] * s).sum(axis=0) / wsum
    dy, ds = y - ym, s - sm
    den = (w[:, None] * ds * ds).sum()
    ss = (w[:, None] * s * s).sum()
    usable = den > 10.0 * np.finfo(float).eps * ss
    coef = (w[:, None] * ds * dy).sum() / den if usable else 0.0
    coef = max(0.0, float(coef))
    return ym - coef * sm, coef


def _irls(y, s, wv, iterations=60):
    """Tukey-biweight IRLS for a nonnegative common specular scale."""
    n = len(y)
    rw = np.ones(n)
    b = np.zeros(3)
    coef = 0.0
    for _ in range(iterations):
        w = wv * rw
        if w.sum() <= _TINY:
            rw = np.ones(n)
            w = wv.copy()
        nb, nc = _solve(y, s, w)
        r = y - nb - nc * s
        floor = np.finfo(float).eps * max(1.0, float(np.max(np.abs(y))))
        sig = np.array([
            1.4826 * _wmedian(np.abs(r[:, c] - _wmedian(r[:, c], wv)), wv)
            for c in range(3)
        ])
        sig = np.maximum(sig, floor)
        u = np.sqrt(np.mean((r / sig) ** 2, axis=1)) / 4.685
        nw = np.where(u < 1.0, (1.0 - u * u) ** 2, 0.0)
        if wv @ nw <= _TINY:
            nw = 1.0 / (1.0 + (4.685 * u) ** 2)
        change = max(abs(nc - coef), float(np.max(np.abs(nb - b))))
        b, coef, rw = nb, nc, nw
        if change <= 1e-10 * (1.0 + abs(coef) + float(np.max(np.abs(b)))):
            break
    return b, coef


def _score(r, w):
    a = np.mean(np.abs(r), axis=1)
    cap = 2.0 * _wmedian(a, w)
    return float(np.average(np.minimum(a, cap), weights=w))


def _best(y, spec, wv):
    best = (np.inf, 0, None, None)
    for j in range(spec.shape[0]):
        b, coef = _irls(y, spec[j], wv)
        score = _score(y - b - coef * spec[j], wv)
        if score < best[0]:
            best = (score, j, b, coef)
    return best[1], best[2], best[3]


def _checked(a, shape, name):
    a = np.asarray(a, dtype=float)
    if a.shape != shape:
        raise ValueError(f"{name} must have shape {shape}, got {a.shape}")
    if not np.isfinite(a).all():
        raise ValueError(f"{name} contains non-finite values")
    return a


def fit(rgb, diffuse, specular, roughness, view_ids):
    """Return base, global grey specular scale, selected roughness and LOO MAE.

    roughness is one of the supplied candidates. LOOCV holds out each camera,
    redoes roughness selection on the remaining cameras, and averages the
    per-camera mean absolute RGB error equally. If only one camera exists,
    holdout_mae is None because leave-one-camera-out is undefined.
    """
    rgb = np.asarray(rgb, dtype=float)
    if rgb.ndim != 2 or rgb.shape[1] != 3 or rgb.shape[0] == 0:
        raise ValueError("rgb must be a non-empty N x 3 array")
    if not np.isfinite(rgb).all():
        raise ValueError("rgb contains non-finite values")
    n = rgb.shape[0]
    roughness = np.asarray(roughness, dtype=float)
    if roughness.ndim != 1 or roughness.size == 0:
        raise ValueError("roughness must be a non-empty length-K vector")
    k = roughness.size
    diffuse = _checked(diffuse, (n, 3), "diffuse")
    specular = _checked(specular, (k, n, 3), "specular")
    roughness = _checked(roughness, (k,), "roughness")
    views = np.asarray(view_ids)
    if (views.ndim != 1 or views.size != n or
            not np.issubdtype(views.dtype, np.integer)):
        raise ValueError("view_ids must be a length-N integer vector")
    y = rgb - diffuse
    wv = _view_weights(views)
    index, base, coef = _best(y, specular, wv)
    groups = np.unique(views)
    holdout = None
    if groups.size >= 2:
        fold_mae = []
        for group in groups:
            train = views != group
            w_train = _view_weights(views[train])
            j, b, c = _best(y[train], specular[:, train], w_train)
            err = y[~train] - b - c * specular[j, ~train]
            fold_mae.append(float(np.mean(np.abs(err))))
        holdout = float(np.mean(fold_mae))
    return {
        "base": [float(v) for v in base],
        "specular_scale": float(coef),
        "roughness": float(roughness[index]),
        "holdout_mae": holdout,
    }


def _self_test():
    rng = np.random.default_rng(20261225)
    n, k = 180, 5
    views = np.concatenate([np.full(c, g) for g, c in enumerate([15, 20, 25, 30, 40, 50])])
    diffuse = rng.uniform(0.01, 0.05, (n, 3))
    spec = rng.uniform(0.0, 0.8, (k, n, 3))
    truth_base, truth_scale, truth_k = [0.08, 0.12, 0.17], 0.7, 3
    rgb = np.array(truth_base) + diffuse + truth_scale * spec[truth_k]
    rgb += rng.normal(0.0, 0.005, rgb.shape)
    rgb[::29] += 0.25  # gross outliers in a few rows
    roughness = np.array([0.05, 0.12, 0.25, 0.38, 0.60])
    out = fit(rgb, diffuse, spec, roughness, views)
    assert out["roughness"] == roughness[truth_k], out
    assert np.allclose(out["base"], truth_base, atol=0.01), out
    assert abs(out["specular_scale"] - truth_scale) < 0.03, out
    assert out["holdout_mae"] < 0.02, out
    json.dumps(out, allow_nan=False)
    print(json.dumps(out, allow_nan=False))


if __name__ == "__main__":
    if "--self-test" not in sys.argv[1:]:
        raise SystemExit("usage: python inversecoat.py --self-test")
    _self_test()
