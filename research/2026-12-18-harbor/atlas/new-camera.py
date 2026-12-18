"""Unseen bridge dolly for Switchyard. Input time is world seconds."""

import numpy as np


def harbor_dolly(state, t):
    # Absolute world-space camera. No data from the Atlas frames are fitted here.
    u = float(t) - 51.0
    e = np.array([330.5 + 1.55 * u, 604.0 + 9.6 * u, 3.45 + 0.24 * u])
    k = int(np.clip(round(t * 120), 0, len(state) - 1))
    p = state[k, 2, :3].astype(float).copy()
    p[:2] += (1.8, 1.3)
    p[2] = 1.6
    return e, p, 24.0, 0.0
