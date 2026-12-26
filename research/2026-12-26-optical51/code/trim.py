"""Missing exterior trim for the optical51 FE sedan, built as Blender 4.5 geometry.

``supplement(mats)`` adds independent, closed, solid proxy parts that the
finite-element body scan does not contain: two side-mirror assemblies with a
real metallic mirror surface, four door handles, black B-pillar appliques,
upper/lower 2012-Camry-style grilles and small rear trunk patch plugs plus a
blank matte licence plate.  It never touches existing body, lamps, glass or
the camera, and it uses data API only (no bpy.ops, no UI, no timers).

All anchors were measured from the already-built FE shell in the coordinates
nose +X, left +Y, up +Z.  The host lowers body and wheels by ``DROP`` metres;
every part is authored in the measured frame and lowered by the same amount,
so the default call lands in the corrected frame.  If the host instead lowers
all objects (including the returned ones) after this call, pass
``drop=0.0`` to avoid a double shift.

These are hand-built approximations (straight/loft/superellipse shells), not
scanned geometry: each object carries the custom property ``trim51_proxy``.
"""

from __future__ import annotations

import math

import numpy as np
import bpy
import bmesh

__all__ = ["supplement", "DROP"]
PREFIX = "trim51_"
DROP = 0.023  # metre, body + wheel global lowering used by optical51

# ---------------------------------------------------------------------------
# measured anchors (pre-drop coordinates)
# ---------------------------------------------------------------------------

# Front/rear door handle pockets.  y = y0 + px*(x-x0) + pz*(z-z0) on the +Y
# door skin (measured, plane residual < 6 mm).
_HANDLES = (
    (-0.010, 0.855, 0.88937, -0.010336, -0.210533),
    (-1.080, 0.882, 0.87113, 0.026007, -0.236603),
)

# B-pillar outer skin between the two side windows (+Y), (z, xL, xR) and the
# surface height at five across-gap fractions.
_BP = (
    (0.960, -0.104, -0.249), (0.985, -0.111, -0.247),
    (1.010, -0.115, -0.248), (1.035, -0.121, -0.250),
    (1.060, -0.126, -0.252), (1.085, -0.135, -0.255),
    (1.110, -0.141, -0.258), (1.135, -0.146, -0.261),
    (1.160, -0.152, -0.264), (1.185, -0.160, -0.266),
    (1.210, -0.166, -0.269), (1.235, -0.173, -0.272),
    (1.260, -0.179, -0.274), (1.285, -0.187, -0.277),
    (1.310, -0.194, -0.280), (1.335, -0.200, -0.282),
    (1.360, -0.201, -0.285),
)
_BP_F = (0.04, 0.27, 0.50, 0.73, 0.96)
_BP_Y = (
    (0.849, 0.850, 0.850, 0.851, 0.847), (0.833, 0.828, 0.830, 0.830, 0.826),
    (0.799, 0.801, 0.806, 0.806, 0.807), (0.792, 0.792, 0.798, 0.798, 0.799),
    (0.785, 0.785, 0.789, 0.790, 0.790), (0.776, 0.776, 0.780, 0.781, 0.782),
    (0.766, 0.766, 0.770, 0.770, 0.772), (0.755, 0.755, 0.760, 0.760, 0.760),
    (0.744, 0.744, 0.749, 0.749, 0.749), (0.732, 0.732, 0.737, 0.737, 0.737),
    (0.720, 0.720, 0.725, 0.725, 0.725), (0.706, 0.706, 0.712, 0.712, 0.712),
    (0.693, 0.693, 0.695, 0.698, 0.698), (0.678, 0.678, 0.681, 0.683, 0.683),
    (0.663, 0.663, 0.666, 0.666, 0.668), (0.644, 0.645, 0.650, 0.650, 0.649),
    (0.627, 0.627, 0.634, 0.634, 0.633),
)

# Front bumper opening half-widths vs height (pre-drop), from the FE boundary.
_UP_HW = ((0.627, 0.399), (0.647, 0.411), (0.667, 0.430), (0.687, 0.444),
          (0.707, 0.462), (0.727, 0.476), (0.747, 0.495), (0.767, 0.509))
_LO_HW = ((0.262, 0.518), (0.282, 0.532), (0.302, 0.533), (0.322, 0.529),
          (0.342, 0.521), (0.362, 0.513), (0.382, 0.506), (0.402, 0.496))

# Trunk hole boundary loops (y, z, x), ordered, measured from the FE mesh.
_PATCHES = (
    (0, ((0.516, 0.904, -2.217), (0.519, 0.898, -2.217), (0.519, 0.891, -2.218),
         (0.518, 0.884, -2.219), (0.514, 0.878, -2.220), (0.508, 0.873, -2.222),
         (0.500, 0.871, -2.223), (0.492, 0.870, -2.224), (0.483, 0.869, -2.225),
         (0.475, 0.869, -2.225), (0.467, 0.868, -2.226), (0.458, 0.869, -2.227),
         (0.453, 0.872, -2.227), (0.448, 0.877, -2.227), (0.445, 0.882, -2.227),
         (0.443, 0.889, -2.226), (0.444, 0.895, -2.225), (0.446, 0.901, -2.223),
         (0.451, 0.905, -2.222), (0.456, 0.910, -2.221), (0.463, 0.911, -2.220),
         (0.470, 0.912, -2.220), (0.477, 0.913, -2.219), (0.484, 0.914, -2.218),
         (0.491, 0.915, -2.217), (0.498, 0.915, -2.217), (0.505, 0.914, -2.216),
         (0.511, 0.910, -2.216))),
    (0, ((-0.475, 0.912, -2.218), (-0.468, 0.911, -2.219), (-0.461, 0.910, -2.220),
         (-0.455, 0.906, -2.221), (-0.451, 0.901, -2.222), (-0.448, 0.895, -2.223),
         (-0.446, 0.889, -2.224), (-0.449, 0.882, -2.225), (-0.453, 0.875, -2.225),
         (-0.458, 0.870, -2.225), (-0.465, 0.867, -2.225), (-0.473, 0.867, -2.224),
         (-0.480, 0.868, -2.224), (-0.488, 0.868, -2.223), (-0.496, 0.869, -2.222),
         (-0.503, 0.870, -2.221), (-0.510, 0.872, -2.220), (-0.516, 0.876, -2.219),
         (-0.521, 0.882, -2.218), (-0.523, 0.890, -2.217), (-0.522, 0.897, -2.216),
         (-0.519, 0.904, -2.215), (-0.515, 0.909, -2.215), (-0.509, 0.913, -2.215),
         (-0.502, 0.914, -2.215), (-0.495, 0.914, -2.216), (-0.488, 0.913, -2.217),
         (-0.481, 0.912, -2.217))),
    (1, ((0.158, 0.880, -2.310), (0.159, 0.875, -2.307), (0.159, 0.870, -2.303),
         (0.157, 0.864, -2.300), (0.150, 0.863, -2.299), (0.142, 0.863, -2.299),
         (0.135, 0.862, -2.299), (0.128, 0.862, -2.299), (0.121, 0.864, -2.300),
         (0.113, 0.864, -2.300), (0.106, 0.865, -2.300), (0.106, 0.870, -2.304),
         (0.106, 0.875, -2.307), (0.107, 0.880, -2.310), (0.114, 0.881, -2.310),
         (0.121, 0.881, -2.310), (0.129, 0.881, -2.310), (0.136, 0.880, -2.310),
         (0.143, 0.880, -2.310), (0.150, 0.880, -2.310))),
    (1, ((-0.110, 0.880, -2.310), (-0.109, 0.874, -2.306), (-0.109, 0.868, -2.302),
         (-0.112, 0.863, -2.299), (-0.119, 0.863, -2.299), (-0.126, 0.863, -2.299),
         (-0.133, 0.861, -2.298), (-0.140, 0.861, -2.298), (-0.147, 0.863, -2.299),
         (-0.154, 0.863, -2.299), (-0.161, 0.864, -2.300), (-0.162, 0.869, -2.303),
         (-0.162, 0.875, -2.307), (-0.161, 0.880, -2.310), (-0.154, 0.880, -2.310),
         (-0.146, 0.880, -2.310), (-0.139, 0.880, -2.310), (-0.132, 0.880, -2.310),
         (-0.125, 0.880, -2.310), (-0.117, 0.880, -2.310))),
)


# ---------------------------------------------------------------------------
# numpy helpers
# ---------------------------------------------------------------------------

def _se(v, e):
    """Superellipse shaping function sign(v)*|v|**e."""
    v = np.asarray(v, dtype=np.float64)
    return np.sign(v) * np.abs(v) ** e


def _unit(v):
    v = np.asarray(v, dtype=np.float64)
    return v / max(float(np.linalg.norm(v)), 1e-12)


def _loft(rings):
    """Quad strips between consecutive rings -> verts, faces, strip index."""
    n = len(rings[0])
    v = np.concatenate([np.asarray(r, dtype=np.float64) for r in rings], 0)
    f = []
    strips = []
    for i in range(len(rings) - 1):
        for j in range(n):
            f.append((i * n + j, i * n + (j + 1) % n,
                      (i + 1) * n + (j + 1) % n, (i + 1) * n + j))
            strips.append(i)
    return v, f, strips


def _add_fan(verts, faces, strips, ring_base, n, center, strip_id):
    """Close a ring with a triangle fan; returns the new centre index."""
    ci = len(verts)
    verts.append(np.asarray(center, dtype=np.float64))
    for j in range(n):
        faces.append((ring_base + j, ring_base + (j + 1) % n, ci))
        strips.append(strip_id)
    return ci


def _sweep_x(centers, a, b, e, n=24, ext0=0.0, ext1=0.0):
    """Sweep a superellipse along a polyline in the YZ plane.

    Section axes are world X (half size a) and cross(tangent, X) (half size b).
    Returns verts, faces, strips; strip -1 marks both end caps.
    """
    P = np.asarray(centers, dtype=np.float64)
    m = len(P)
    tang = []
    for i in range(m):
        d = P[min(i + 1, m - 1)] - P[max(i - 1, 0)]
        tang.append(_unit(d))
    th = np.linspace(0.0, 2.0 * math.pi, n, endpoint=False)
    cc, ss = _se(np.cos(th), e), _se(np.sin(th), e)
    xax = np.array([1.0, 0.0, 0.0])
    rings = []
    for i in range(m):
        t = tang[i]
        e2 = np.cross(t, xax)
        ln = np.linalg.norm(e2)
        if ln < 1e-9:
            e2 = np.array([0.0, 0.0, 1.0])
        else:
            e2 = e2 / ln
        rings.append(P[i] + np.outer(cc * a[i], xax) + np.outer(ss * b[i], e2))
    v, f, st = _loft(rings)
    v = [q for q in v]
    _add_fan(v, f, st, 0, n, P[0] - tang[0] * ext0, -1)
    _add_fan(v, f, st, (m - 1) * n, n, P[-1] + tang[-1] * ext1, -1)
    return np.asarray(v), f, st


# ---------------------------------------------------------------------------
# builders (all in +Y coordinates, pre-drop; side mirroring happens in emit)
# ---------------------------------------------------------------------------

def _mirror_parts(side, add):
    """Side mirror: hull with mirror face, arm, folded hinge base."""
    yc, zc, e = 0.995, 0.985, 0.769
    # x, half y, half z, vertical centre offset (rear rim -> rounded nose)
    spec = ((0.8580, 0.0790, 0.0435, 0.0000), (0.8640, 0.0825, 0.0455, 0.0000),
            (0.8780, 0.0830, 0.0460, 0.0010), (0.8960, 0.0780, 0.0435, 0.0020),
            (0.9120, 0.0640, 0.0370, 0.0030), (0.9260, 0.0440, 0.0270, 0.0040),
            (0.9360, 0.0220, 0.0140, 0.0045), (0.9410, 0.0060, 0.0045, 0.0045))
    n = 44
    th = np.linspace(0.0, 2.0 * math.pi, n, endpoint=False)
    cy, sz = _se(np.cos(th), e), _se(np.sin(th), e)

    def ring(x, ay, az, dz):
        v = np.stack([np.full(n, x), side * (yc + ay * cy), zc + dz + az * sz], 1)
        return v

    glass_ring = np.stack([np.full(n, 0.8595), side * (yc + 0.90 * spec[0][1] * cy),
                           zc + 0.90 * spec[0][2] * sz], 1)
    rings = [glass_ring] + [ring(*s) for s in spec]
    v, f, st = _loft(rings)
    v = [q for q in v]
    _add_fan(v, f, st, 0, n, (0.8550, side * yc, zc), -2)           # mirror face
    _add_fan(v, f, st, (len(rings) - 1) * n, n,
             (0.9428, side * yc, zc + 0.0045), -1)                  # nose cap
    st = np.asarray(st)
    idx = np.zeros(len(f), dtype=np.int32)
    for fi, s in enumerate(st):
        if s == 0 or s == 1:                                        # bezel
            idx[fi] = 1
        elif s == -2:                                               # mirror glass
            idx[fi] = 2
        elif s == -1:
            idx[fi] = 0
        else:
            zmean = float(np.mean([v[q][2] for q in f[fi]]))
            idx[fi] = 1 if zmean < zc - 0.011 else 0
    add("mirror_hull_%s" % ("L" if side > 0 else "R"), v, f,
        ("paint", "black", "mirror"), idx, True, 40.0)

    # folded hinge base: foot on the door shoulder then a kinked pedestal
    P = ((0.9150, side * 0.8030, 0.9400), (0.9150, side * 0.8200, 0.9480),
         (0.9155, side * 0.8370, 0.9530), (0.9155, side * 0.8490, 0.9575))
    v, f, st = _sweep_x(P, (0.048, 0.047, 0.041, 0.034),
                        (0.030, 0.030, 0.027, 0.026), 0.50, 30, 0.001, 0.002)
    add("mirror_base_%s" % ("L" if side > 0 else "R"), v, f, ("black",),
        None, True, 55.0)

    # tapered arm from hinge into the hull
    P = ((0.9150, side * 0.8430, 0.9575), (0.9140, side * 0.8680, 0.9640),
         (0.9110, side * 0.8950, 0.9720), (0.9060, side * 0.9200, 0.9780),
         (0.9000, side * 0.9400, 0.9820))
    r = (0.0300, 0.0280, 0.0260, 0.0240, 0.0220)
    v, f, st = _sweep_x(P, r, r, 1.0, 16, 0.001, 0.002)
    add("mirror_arm_%s" % ("L" if side > 0 else "R"), v, f, ("black",),
        None, True, 60.0)


def _handle_parts(side, add):
    """Four handles: rounded pull bar plus a slim chrome insert per door."""
    g = 0.155
    for hi, (cx, cz, y0, px, pz) in enumerate(_HANDLES):
        p0 = np.array([cx, side * y0, cz])
        nrm = _unit(np.array([-px, side, -pz]))
        t = _unit(np.array([1.0, side * px, 0.0]))
        u = _unit(np.cross(t, nrm))
        c0 = p0 - nrm * 0.006
        s = np.linspace(-0.995, 0.995, 13)
        sc = np.ones_like(s)
        out = np.abs(s) > 0.80
        sc[out] = np.sqrt(np.maximum(0.0, 1.0 - ((np.abs(s[out]) - 0.80) / 0.20) ** 2))
        th = np.linspace(0.0, 2.0 * math.pi, 32, endpoint=False)
        cc, ss = _se(np.cos(th), 0.55), _se(np.sin(th), 0.55)
        rings = []
        for si, sci in zip(s, sc):
            r = (c0 + t * si * g * 0.5
                 + np.outer(cc * 0.016 * sci, nrm)
                 + np.outer(ss * 0.015 * sci, u))
            rings.append(r)
        v, f, st = _loft(rings)
        v = [q for q in v]
        _add_fan(v, f, st, 0, 32, c0 - t * g * 0.5 * 0.997, -1)
        _add_fan(v, f, st, (len(rings) - 1) * 32, 32,
                 c0 + t * g * 0.5 * 0.997, -1)
        tag = ("front" if hi == 0 else "rear") + ("_L" if side > 0 else "_R")
        add("handle_%s" % tag, v, f, ("paint",), None, True, 50.0)

        # low-profile chrome rib on the handle face (still a solid bar)
        cc2, ss2 = _se(np.cos(th), 0.60), _se(np.sin(th), 0.60)
        s2 = np.linspace(-0.96, 0.96, 5)
        sc2 = np.sqrt(np.maximum(0.0, 1.0 - (np.abs(s2) / 1.0) ** 6))
        rings = []
        for si, sci in zip(s2, sc2):
            rings.append(c0 + nrm * 0.0163 + t * si * 0.036
                         + np.outer(cc2 * 0.0026 * sci, nrm)
                         + np.outer(ss2 * 0.0048 * sci, u))
        v, f, st = _loft(rings)
        v = [q for q in v]
        _add_fan(v, f, st, 0, 32, c0 + nrm * 0.0163 - t * 0.036 * 0.99, -1)
        _add_fan(v, f, st, (len(rings) - 1) * 32, 32,
                 c0 + nrm * 0.0163 + t * 0.036 * 0.99, -1)
        add("handle_chrome_%s" % tag, v, f, ("chrome",), None, True, 50.0)


def _bpillar(side, add):
    """Black B-pillar applique ribbon (closed solid) on both sides."""
    nr, nc = len(_BP), len(_BP_F)
    front = np.zeros((nr, nc, 3))
    for i, (z, xl, xr) in enumerate(_BP):
        for j, fr in enumerate(_BP_F):
            front[i, j] = (xr + (xl - xr) * fr, side * (_BP_Y[i][j] + 0.0020), z)
    back = front.copy()
    back[:, :, 1] -= side * 0.006
    v = np.concatenate([front.reshape(-1, 3), back.reshape(-1, 3)], 0).tolist()
    f = []
    off = nr * nc

    def fi(i, j):
        return i * nc + j

    for i in range(nr - 1):
        for j in range(nc - 1):
            f.append((fi(i, j), fi(i, j + 1), fi(i + 1, j + 1), fi(i + 1, j)))
            f.append((off + fi(i, j), off + fi(i + 1, j), off + fi(i + 1, j + 1),
                      off + fi(i, j + 1)))
    for j in range(nc - 1):
        f.append((fi(0, j), off + fi(0, j), off + fi(0, j + 1), fi(0, j + 1)))
        f.append((fi(nr - 1, j), fi(nr - 1, j + 1), off + fi(nr - 1, j + 1),
                  off + fi(nr - 1, j)))
    for i in range(nr - 1):
        f.append((fi(i, 0), fi(i + 1, 0), off + fi(i + 1, 0), off + fi(i, 0)))
        f.append((fi(i, nc - 1), off + fi(i, nc - 1), off + fi(i + 1, nc - 1),
                  fi(i + 1, nc - 1)))
    add("bpillar_%s" % ("L" if side > 0 else "R"), v, f, ("black",), None, True, 40.0)


def _hw(table, z):
    zs = np.array([r[0] for r in table])
    hs = np.array([r[1] for r in table])
    return float(np.interp(z, zs, hs))


def _gx_up(y, z):
    return 2.3172 - 0.3680 * y * y - 0.7166 * (z - 0.70) - 5.652 * (z - 0.70) ** 2


def _gx_lo(y, z):
    return 2.3781 - 0.2184 * y * y + 0.0955 * (z - 0.33) + 0.6338 * (z - 0.33) ** 2


def _slab_grid(rows, xfun, thick, add, name, sharp=35.0):
    """rows: list of (z, halfwidth); builds a closed curved slab."""
    nr, nc = len(rows), 15
    ys = np.linspace(-1.0, 1.0, nc)
    front = np.zeros((nr, nc, 3))
    back = np.zeros((nr, nc, 3))
    for i, (z, hw) in enumerate(rows):
        for j, fr in enumerate(ys):
            y = hw * fr
            x = xfun(y, z)
            front[i, j] = (x, y, z)
            back[i, j] = (x - thick, y, z)
    v = np.concatenate([front.reshape(-1, 3), back.reshape(-1, 3)], 0).tolist()
    f = []
    off = nr * nc

    def fi(i, j):
        return i * nc + j

    for i in range(nr - 1):
        for j in range(nc - 1):
            f.append((fi(i, j), fi(i, j + 1), fi(i + 1, j + 1), fi(i + 1, j)))
            f.append((off + fi(i, j), off + fi(i + 1, j), off + fi(i + 1, j + 1),
                      off + fi(i, j + 1)))
    for j in range(nc - 1):
        f.append((fi(0, j), off + fi(0, j), off + fi(0, j + 1), fi(0, j + 1)))
        f.append((fi(nr - 1, j), fi(nr - 1, j + 1), off + fi(nr - 1, j + 1),
                  off + fi(nr - 1, j)))
    for i in range(nr - 1):
        f.append((fi(i, 0), fi(i + 1, 0), off + fi(i + 1, 0), off + fi(i, 0)))
        f.append((fi(i, nc - 1), off + fi(i, nc - 1), off + fi(i + 1, nc - 1),
                  fi(i + 1, nc - 1)))
    add(name, v, f, ("grille",), None, True, sharp)


def _bar(ys, zfun, xfun, inset, xh, zh, e, add, name, sharp=60.0, nycap=0.002):
    """Curved horizontal bar swept along y, capped at both ends."""
    n = 10
    th = np.linspace(0.0, 2.0 * math.pi, n, endpoint=False)
    cc, ss = _se(np.cos(th), e), _se(np.sin(th), e)
    rings = []
    for y in ys:
        z = float(zfun(y))
        x = float(xfun(y, z)) - inset
        rings.append(np.stack([x + xh * cc, np.full(n, y), z + zh * ss], 1))
    v, f, st = _loft(rings)
    v = [q for q in v]
    _add_fan(v, f, st, 0, n, (rings[0][:, 0].mean(), ys[0] - nycap,
                              rings[0][:, 2].mean()), -1)
    _add_fan(v, f, st, (len(rings) - 1) * n, n,
             (rings[-1][:, 0].mean(), ys[-1] + nycap, rings[-1][:, 2].mean()), -1)
    add(name, v, f, ("grille",), None, True, sharp)


def _grilles(add):
    # backing slabs sit 34-44 mm behind the measured bumper skin
    rows_up = [(float(z), _hw(_UP_HW, z) + 0.022)
               for z in np.linspace(0.615, 0.777, 15)]
    _slab_grid(rows_up, lambda y, z: _gx_up(y, z) - 0.034, 0.010,
               add, "grille_upper_backing")
    rows_lo = [(float(z), _hw(_LO_HW, z) + 0.022)
               for z in np.linspace(0.250, 0.420, 13)]
    _slab_grid(rows_lo, lambda y, z: _gx_lo(y, z) - 0.035, 0.010,
               add, "grille_lower_backing")

    # upper opening contours measured from its boundary loop
    zt = lambda y: 0.735 + 0.033 * (y / 0.509) ** 2
    zb = lambda y: 0.627 if abs(y) < 0.39 else 0.627 + 1.168 * (abs(y) - 0.39)

    # three bowed black slats (z rises toward the corners)
    ups = ((0.647, 0.012, 0.370), (0.681, 0.026, 0.405), (0.712, 0.020, 0.380))
    for i, (z0, bow, half) in enumerate(ups):
        ys = np.linspace(-half, half, 23)
        zf = (lambda y, z0=z0, bow=bow, half=half:
              z0 + bow * (y / half) ** 2 - bow * 0.35)
        _bar(ys, zf, _gx_up, 0.022, 0.011, 0.0065, 0.62, add,
             "grille_upper_slat_%d" % (i + 1))

    # one bright trim hugging the upper top arc, one on the lower top edge
    ys = np.linspace(-0.455, 0.455, 23)
    _bar(ys, lambda y: zt(y) - 0.014, _gx_up, 0.0185, 0.0045, 0.0045, 0.85,
         add, "grille_upper_chrome", sharp=60.0)
    ys = np.linspace(-0.449, 0.449, 21)
    _bar(ys, lambda y: 0.397 + 0.0015 * (y / 0.45) ** 2, _gx_lo, 0.0185,
         0.0045, 0.0045, 0.85, add, "grille_lower_chrome", sharp=60.0)

    # four straight-in-height lower bars, curved in plan with the bumper
    for i, z0 in enumerate((0.291, 0.321, 0.351, 0.381)):
        half = _hw(_LO_HW, z0) - 0.045
        ys = np.linspace(-half, half, 21)
        _bar(ys, lambda y, z0=z0: z0 + 0.003 * (y / 0.46) ** 2 - 0.001,
             _gx_lo, 0.022, 0.011, 0.0065, 0.62, add,
             "grille_lower_slat_%d" % (i + 1))


def _patch_plugs(add):
    """Close the four trunk holes: outer lamp-band pair + two small holes."""
    for k, (small, loop) in enumerate(_PATCHES):
        P = np.asarray(loop, dtype=np.float64)[:, (2, 0, 1)]  # stored y,z,x
        n = len(P)
        c = P.mean(0)
        inner = P.copy()
        inner[:, 0] = c[0] + (P[:, 0] - c[0]) * 0.78 + 0.004
        inner[:, 1] = c[1] + (P[:, 1] - c[1]) * 0.80
        inner[:, 2] = c[2] + (P[:, 2] - c[2]) * 0.80
        front_c = c + np.array([0.0065, 0.0, 0.0])
        back = P + np.array([0.018, 0.0, 0.0])
        back_c = front_c + np.array([0.018, 0.0, 0.0])
        v = np.concatenate([P, inner, back, front_c[None], back_c[None]], 0).tolist()
        ib, bb, fci, bci = n, 2 * n, 3 * n, 3 * n + 1
        f = []
        for j in range(n):
            a, b = j, (j + 1) % n
            f.append((a, b, ib + b, ib + a))                 # bevel face
            f.append((ib + a, ib + b, fci))                  # inner cap fan
            f.append((a, bb + a, bb + b, b))                 # rim wall
            f.append((bb + a, bci, bb + b))                  # back fan
        add("trunk_patch_%d" % (k + 1), v, f, ("black",) if small else ("paint",),
            None, True, 50.0)


def _plate_x(y, z):
    dz = z - 0.76
    return (-2.29899 - 0.00206 * y + 0.19695 * dz
            + 0.07375 * y * y - 0.98698 * dz * dz)


def _plate_ring(scale, off, n, e=0.36, zc=0.762):
    th = np.linspace(0.0, 2.0 * math.pi, n, endpoint=False)
    cc, ss = _se(np.cos(th), e), _se(np.sin(th), e)
    y = 0.1525 * scale * cc
    z = zc + 0.0760 * scale * ss
    x = _plate_x(y, z) - off
    return np.stack([x, y, z], 1)


def _plate(add):
    n = 48
    # dark backing frame: a closed slab 6.5 % larger than the blank plate face
    border = _plate_ring(1.065, 0.0035, n)
    border_back = border + np.array([0.0025, 0.0, 0.0])
    fc = np.array([float(np.mean(border[:, 0])) - 0.0008, 0.0, 0.762])
    bkc = np.array([float(np.mean(border_back[:, 0])) + 0.0008, 0.0, 0.762])
    vf = np.concatenate([border, border_back, fc[None], bkc[None]], 0).tolist()
    ff = []
    for j in range(n):
        a, b = j, (j + 1) % n
        ff.append((a, b, 2 * n))                       # frame front fan
        ff.append((n + a, n + b, 2 * n + 1))           # frame back fan
        ff.append((a, n + a, n + b, b))                # frame wall
    add("plate_frame", vf, ff, ("black",), None, True, 50.0)

    # blank matte plate: raised border lip, flat unlettered panel, solid back
    body = _plate_ring(1.0, 0.0065, n)
    panel = _plate_ring(0.90, 0.0085, n)
    back = body + np.array([0.0012, 0.0, 0.0])
    pc = np.array([float(np.mean(panel[:, 0])) - 0.0008, 0.0, 0.762])
    pc_back = np.array([float(np.mean(back[:, 0])) + 0.0010, 0.0, 0.762])
    vp = np.concatenate([body, panel, back, pc[None], pc_back[None]], 0).tolist()
    fp = []
    for j in range(n):
        a, b = j, (j + 1) % n
        fp.append((a, b, n + b, n + a))                # lip -> raised panel
        fp.append((n + a, n + b, 3 * n))               # matte panel fan
        fp.append((a, 2 * n + a, 2 * n + b, b))        # rim wall
        fp.append((2 * n + a, 2 * n + b, 3 * n + 1))   # solid back fan
    add("plate_panel", vp, fp, ("plate",), None, True, 45.0)

    # four small blank bolt caps, no lettering or brand marks anywhere
    for bi, (by, bz) in enumerate(((0.108, 0.808), (-0.108, 0.808),
                                   (0.108, 0.716), (-0.108, 0.716))):
        cx = _plate_x(by, bz) - 0.0100
        rr = 0.0060
        th = np.linspace(0.0, 2.0 * math.pi, 12, endpoint=False)
        front = np.stack([np.full(12, cx), by + rr * np.cos(th),
                          bz + rr * np.sin(th)], 1)
        back = front + np.array([0.0022, 0, 0])
        vv = np.concatenate([front, back, [[cx - 0.0006, by, bz],
                                          [cx + 0.0028, by, bz]]], 0).tolist()
        ff = []
        for j in range(12):
            a, b = j, (j + 1) % 12
            ff.append((a, b, 12 + b, 12 + a))
            ff.append((a, 24, b))
            ff.append((12 + a, 12 + b, 25))
        add("plate_bolt_%d" % (bi + 1), vv, ff, ("chrome",), None, True, 50.0)


# ---------------------------------------------------------------------------
# material + object management / public entry point
# ---------------------------------------------------------------------------

def _blank_plate_material():
    """Dedicated light grey, rough, non-descript matte material (no text)."""
    name = PREFIX + "plate_matte"
    m = bpy.data.materials.get(name)
    if m is not None:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes.get("Principled BSDF")
    if p is not None:
        def put(key, value):
            try:
                p.inputs[key].default_value = value
            except Exception:
                pass
        put("Base Color", (0.46, 0.49, 0.47, 1.0))
        put("Roughness", 0.72)
        put("Metallic", 0.0)
        put("Specular IOR Level", 0.25)
    m.diffuse_color = (0.46, 0.49, 0.47, 1.0)
    return m


def _resolve(mats, key):
    m = None
    if mats is not None:
        try:
            m = mats.get(key)
        except Exception:
            m = None
    return m if m is not None else None


def supplement(mats, drop=DROP):
    """Create the missing trim proxies and return the list of new objects.

    Parameters
    ----------
    mats : mapping
        The dict returned by ``scene.materials()`` (keys ``paint``, ``black``,
        ``chrome``, ``grille``, ``mirror`` ... are used read-only).
    drop : float
        Global lowering in metres applied to every new vertex.  Defaults to
        DROP = 0.023 so the parts land on the corrected body; use 0.0 when the
        caller lowers the complete scene (including these objects) itself.

    Calling it twice replaces only its own ``trim51_`` objects; other objects
    and the camera are untouched.  Works in background mode, no bpy.ops.
    """
    # drop our own previous generation, never other collaborators' objects
    for ob in list(bpy.data.objects):
        if ob.name.startswith(PREFIX):
            me = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            if me is not None and getattr(me, "users", 0) == 0:
                try:
                    bpy.data.meshes.remove(me)
                except Exception:
                    pass

    records = []

    def add(name, verts, faces, keys, idx=None, smooth=True, sharp=None):
        records.append((name, np.asarray(verts, dtype=np.float64),
                        [tuple(int(q) for q in f) for f in faces],
                        tuple(keys), None if idx is None else
                        np.asarray(idx, dtype=np.int32), bool(smooth), sharp))

    for side in (1, -1):
        _mirror_parts(side, add)
        _handle_parts(side, add)
        _bpillar(side, add)
    _grilles(add)
    _patch_plugs(add)
    _plate(add)

    plate_mat = _blank_plate_material()
    default = _resolve(mats, "black")
    created = []
    for name, v, faces, keys, idx, smooth, sharp in records:
        if drop:
            v = v.copy()
            v[:, 2] -= float(drop)
        mat_list = []
        for k in keys:
            m = plate_mat if k == "plate" else _resolve(mats, k)
            if m is None:
                m = default
            if m is None:
                raise RuntimeError("trim51: material %r missing and no black fallback" % k)
            mat_list.append(m)
        me = bpy.data.meshes.new(PREFIX + name)
        me.from_pydata(v.tolist(), [], faces)
        me.update(calc_edges=True)
        for m in mat_list:
            me.materials.append(m)
        if idx is not None:
            me.polygons.foreach_set("material_index", idx)
        # close / fix winding with bmesh (cheap, no operators / no UI)
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.to_mesh(me)
        bm.free()
        if smooth:
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        if sharp is not None and hasattr(me, "set_sharp_from_angle"):
            try:
                me.set_sharp_from_angle(angle=math.radians(float(sharp)))
            except Exception:
                pass
        me.update()
        ob = bpy.data.objects.new(PREFIX + name, me)
        bpy.context.scene.collection.objects.link(ob)
        ob["trim51_proxy"] = "synthetic_approximation_not_scanned"
        ob["trim51_part"] = name
        created.append(ob)
    return created
