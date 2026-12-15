"""World in metres, arc-length road coordinates, zero-based output frames."""

import math

import numpy as np

W, H, FPS, N = 1344, 768, 24, 144
LANE = 3.7
# Two opposite bends. Invert accumulated arc length so the speed is independent of yaw.
yy = np.arange(-450.0, 451.0, 0.01)


def transverse(y):
    return 7.8 * np.sin((y - 10) / 29.0)


xx = transverse(yy)
ss = np.r_[0, np.cumsum(np.hypot(np.diff(xx), np.diff(yy)))]
ss -= ss[np.argmin(np.abs(yy))]


def route(s, d=0, z=0):
    y = float(np.interp(s, ss, yy))
    a = math.atan(7.8 / 29 * math.cos((y - 10) / 29))
    return (float(transverse(y)) + d * math.cos(a), y - d * math.sin(a), z)


def yaw(s):
    y = float(np.interp(s, ss, yy))
    return -math.atan(7.8 / 29 * math.cos((y - 10) / 29))


def gap(t):
    # Cubic Hermite segments with continuous closing speed, then constant separation.
    if t >= 5:
        return 4.0
    if t <= 3:
        u = t / 3
        a, b, ta, tb = -4.0, 0.0, 0.0, 6.0
    else:
        u = (t - 3) / 2
        a, b, ta, tb = 0.0, 4.0, 4.0, 0.0
    return a + (b - a) * u * u * (3 - 2 * u) + u * (1 - u) * ((1 - u) * ta - u * tb)


PALETTE = [
    ("suv", "12191f", "黑"),
    ("sport", "da1722", "红"),
    ("sedan", "c1c9cf", "银"),
    ("sedan", "ecc03b", "黄"),
    ("sedan", "2e789c", "蓝"),
    ("sport", "eae7dd", "白"),
    ("suv", "326660", "墨绿"),
    ("sedan", "db6034", "橙"),
    ("sedan", "f8f6f3", "白"),
    ("sport", "5b7290", "灰蓝"),
    ("suv", "ad3921", "暗红"),
    ("sedan", "85b5c4", "浅蓝"),
    ("sedan", "d3d3c8", "银白"),
    ("sport", "e7b426", "黄"),
    ("suv", "37536c", "蓝灰"),
    ("sedan", "548474", "绿"),
    ("sedan", "e9e7da", "白"),
    ("sport", "bd392d", "红"),
    ("suv", "7f8f9f", "银灰"),
    ("sedan", "d59230", "橙黄"),
]


def metadata(j):
    kind, color, label = PALETTE[j]
    lane = (1, 0, -1)[j] if j < 3 else (1, -1, 0)[(j - 3) % 3]
    return {"id": j + 1, "kind": kind, "color": color, "label": label, "lane": lane}


def schedule(i, j):
    t = i / FPS
    s = 19 * t
    if j == 0:
        return s + gap(t)
    if j == 1:
        return s
    if j == 2:
        return s - 1.7
    return s - 11.0 - ((j - 3) // 3) * 8.6 - ((j - 3) % 3) * 0.40


def rig(i, aerial):
    s = 19 * i / FPS
    if aerial:
        return {
            "eye": route(s + 22, 0, 22.5),
            "target": route(s - 10, 0, 0.25),
            "lens": 24.8,
        }
    return {
        "eye": route(s + 17.5, 0, 4.2),
        "target": route(s + 0.5, 0, 1.28),
        "lens": 32.5,
    }
