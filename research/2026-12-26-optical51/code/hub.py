"""Procedural multi-spoke hub caps and lug nuts for the scanned steel wheels.

This module is supplementary geometry, not part of the original FE scan.  It
adds independent mesh objects in front of the four plain steel wheels; it does
not edit, hide or delete any existing object, light or material.

Coordinates are metres in the vehicle frame: +X nose, +Y left, +Z up.  Each
item of ``wheels`` is a dict written by ``scene.wheel_regions`` and supplies
``id``, ``center``, ``measured_radius``, ``measured_width`` and ``sink``.
The corrected wheel centre is

    (center[0], center[1], measured_radius - sink)

The front face plane follows the measured sidewall: ``center[1] + sign *
(measured_width / 2 - 0.0158)``.  That is about +/-0.897 m at the front axle
and +/-0.883 m at the rear axle.  The visible cover reaches r = 0.209 m,
inside the 0.217 m rim; the tire is untouched.

Only numpy and Blender's own data API are used.  Call ``caps(mats, wheels)``
inside Blender 4.5 with the material dict returned by ``scene.materials()``;
it returns the list of newly created objects.
"""
from __future__ import annotations

import math

import numpy as np
import bpy

# ---------------------------------------------------------------- dimensions
COVER_R = 0.209          # visible outer radius of the decorative cover
SPOKES = 10              # evenly spaced silver spokes
LUGS = 5                 # lug nuts on the bolt circle
LUG_CIRCLE = 0.0585      # bolt circle radius
FACE_INSET = 0.0158      # face plane is this far inside the sidewall bulge
_FACE_OFF = 0.5 * 0.216287 - FACE_INSET   # nominal face plane, offset from axle

# Radial description of one spoke.  R is the radius, W the half width, PF the
# outboard height of the front surface and TH the full axial thickness.
_SP_R = np.array([0.045, 0.060, 0.080, 0.100, 0.110, 0.120, 0.130,
                  0.140, 0.150, 0.160, 0.175, 0.188, 0.198, 0.201])
_SP_W = np.array([0.0068, 0.0080, 0.0095, 0.0108, 0.0116, 0.0124, 0.0131,
                  0.0138, 0.0145, 0.0152, 0.0162, 0.0170, 0.0175, 0.0177])
_SP_PF = np.array([0.0004, 0.0007, 0.0012, 0.0018, 0.0021, 0.0025, 0.0028,
                   0.0028, 0.0023, 0.0015, 0.0001, -0.0011, -0.0014, -0.0016])
_SP_TH = np.array([0.0110, 0.0115, 0.0120, 0.0120, 0.0118, 0.0115, 0.0112,
                   0.0110, 0.0105, 0.0100, 0.0092, 0.0085, 0.0080, 0.0080])
_SP_TWIST = math.radians(7.0)

# Conservative upper envelope (relative to the wheel centre, along the axle)
# of the existing steel-wheel face.  The dark window plate and the spokes are
# both kept outboard of this envelope so the old rim never pokes through the
# new cover.  Values are grouped by the measured radial bands.
_ENV_R = np.array([0.000, 0.075, 0.080, 0.085, 0.090, 0.095, 0.100, 0.105,
                   0.110, 0.115, 0.120, 0.125, 0.130, 0.135, 0.140, 0.145,
                   0.150, 0.155, 0.160, 0.165, 0.170, 0.175, 0.180, 0.185,
                   0.190, 0.200, 0.210])
_ENV_P = np.array([0.0530, 0.0530, 0.0570, 0.0650, 0.0655, 0.0695, 0.0690,
                   0.0740, 0.0745, 0.0900, 0.0910, 0.0940, 0.0940, 0.0940,
                   0.0930, 0.0920, 0.0810, 0.0770, 0.0740, 0.0715, 0.0655,
                   0.0615, 0.0585, 0.0530, 0.0500, 0.0500, 0.0500])


def _table(x, y, q):
    """Piecewise linear lookup, clamped to the table ends."""
    return float(np.interp(q, x, y))


def _front(r):
    return _table(_SP_R, _SP_PF, r)


def _back_plate(r):
    """Outboard height of the dark window plate at radius r.

    It follows a shallow recessed dish except where the old steel face bulges
    outboard; there it steps forward just enough to stay in front of it.
    """
    clear = _table(_ENV_R, _ENV_P, r) - _FACE_OFF + 0.0006
    return max(_front(r) - 0.0080, clear)


# --------------------------------------------------------------- mesh tools
def _merge(parts):
    """Concatenate (verts, faces) pairs into one mesh."""
    verts, faces, n = [], [], 0
    for pv, pf in parts:
        verts.extend(pv)
        faces.extend(tuple(i + n for i in f) for f in pf)
        n += len(pv)
    return np.asarray(verts, dtype=np.float64), faces


def _lathe(profile, segments):
    """Revolve a closed (r, p) loop around the local axle (p axis).

    Local coordinates are (x, p, z); p is the outboard depth in metres.
    A profile point with r == 0 becomes one shared axis vertex (triangle fan).
    """
    verts, rings = [], []
    for r, p in profile:
        if r < 1e-9:
            rings.append([len(verts)] * segments)
            verts.append((0.0, float(p), 0.0))
        else:
            base = len(verts)
            for j in range(segments):
                a = 2.0 * math.pi * j / segments
                verts.append((r * math.cos(a), float(p), r * math.sin(a)))
            rings.append([base + j for j in range(segments)])
    faces = []
    n = len(profile)
    for i in range(n):
        a, b = rings[i], rings[(i + 1) % n]
        for j in range(segments):
            k = (j + 1) % segments
            f = []
            for q in (a[j], a[k], b[k], b[j]):
                if q not in f:
                    f.append(q)
            if len(f) >= 3:
                faces.append(tuple(f))
    return verts, faces


def _lip_part(segments=48):
    """Rounded outer lip ring: 0.1955 m to exactly 0.2090 m."""
    profile = [
        (0.1955, -0.0090), (0.1945, -0.0040), (0.1960, -0.0008),
        (0.1985, 0.0000), (0.2030, 0.0000), (0.2062, -0.0006),
        (0.2082, -0.0021), (0.2090, -0.0042), (0.2090, -0.0080),
        (0.2077, -0.0120), (0.2048, -0.0152), (0.2012, -0.0168),
        (0.1980, -0.0162), (0.1960, -0.0135),
    ]
    return _lathe(profile, segments)


def _window_plate(segments=48):
    """Dark disc behind the spokes, closed with a 3.5 mm shell."""
    radii = np.linspace(0.040, 0.201, 24)
    front = [(float(r), _back_plate(float(r))) for r in radii]
    back = [(float(r), _back_plate(float(r)) - 0.0035) for r in radii[::-1]]
    return _lathe(front + back, segments)


def _hub_part(segments=48):
    """Shallow domed hub boss, radius 0.068 m, closed back."""
    rr = 0.068
    edge, height = -0.0115, 0.0143
    front = []
    for i in range(13):
        t = 0.5 * math.pi * i / 12.0
        r = rr * math.sin(t)
        front.append((r, edge + height * math.cos(t)))
    back = [(r, p - 0.0040) for r, p in front[::-1]]
    return _lathe(front + back, segments)


def _torus(radius, tube, p0, major=48, minor=8):
    """Small machined accent ring around the blank centre cap."""
    profile = []
    for j in range(minor):
        a = 2.0 * math.pi * j / minor
        profile.append((radius + tube * math.cos(a), p0 + tube * math.sin(a)))
    return _lathe(profile, major)


def _centre_cap(segments=32):
    """Plain chrome centre cap, radius 0.025 m, no lettering or brand mark."""
    rr, edge, height = 0.025, 0.0002, 0.0030
    front = []
    for i in range(10):
        t = 0.5 * math.pi * i / 9.0
        front.append((rr * math.sin(t), edge + height * math.cos(t)))
    back = [(r, p - 0.0025) for r, p in front[::-1]]
    return _lathe(front + back, segments)


def _spoke(angle, nsec=12):
    """One swept spoke with a rounded super-elliptic section and end caps."""
    rings = []
    for k in range(len(_SP_R)):
        r = float(_SP_R[k])
        halfw = float(_SP_W[k])
        thick = float(_SP_TH[k])
        front = float(_SP_PF[k])
        mid = front - 0.5 * thick
        theta = angle + _SP_TWIST * (k / (len(_SP_R) - 1) - 0.5)
        ct, st = math.cos(theta), math.sin(theta)
        ring = []
        for j in range(nsec):
            a = 2.0 * math.pi * j / nsec
            c, s = math.cos(a), math.sin(a)
            u = math.copysign(abs(c) ** (2.0 / 3.0), c)
            v = math.copysign(abs(s) ** (2.0 / 3.0), s)
            s_off = halfw * u
            p = mid + 0.5 * thick * v
            ring.append((r * ct - s_off * st, p, r * st + s_off * ct))
        rings.append(ring)
    verts = [v for ring in rings for v in ring]
    faces = []
    for k in range(len(rings) - 1):
        b0, b1 = k * nsec, (k + 1) * nsec
        for j in range(nsec):
            j1 = (j + 1) % nsec
            faces.append((b0 + j, b0 + j1, b1 + j1, b1 + j))
    # Fan caps at both ends of the spoke.
    for k, rev in ((0, True), (len(rings) - 1, False)):
        c = len(verts)
        ring = rings[k]
        verts.append((sum(v[0] for v in ring) / nsec,
                      sum(v[1] for v in ring) / nsec,
                      sum(v[2] for v in ring) / nsec))
        b = k * nsec
        for j in range(nsec):
            j1 = (j + 1) % nsec
            faces.append((c, b + j1, b + j) if rev else (c, b + j, b + j1))
    return verts, faces


def _lug_nut(angle):
    """Chamfered hex lug nut; base is hidden in the hub, crown outboard."""
    radius = 0.0106
    ca, sa = math.cos(angle), math.sin(angle)
    # (outboard depth, radial scale): straight body then rounded-off crown.
    stations = [(-0.0068, 1.00), (-0.0010, 1.00), (0.0005, 0.92),
                (0.0014, 0.66), (0.0019, 0.30)]
    verts = []
    for p, scale in stations:
        for j in range(6):
            a = 2.0 * math.pi * j / 6.0 + math.pi / 6.0
            x, z = radius * scale * math.cos(a), radius * scale * math.sin(a)
            verts.append((LUG_CIRCLE * ca + x * ca - z * sa, p,
                          LUG_CIRCLE * sa + x * sa + z * ca))
    faces = []
    for k in range(len(stations) - 1):
        b0, b1 = k * 6, (k + 1) * 6
        for j in range(6):
            j1 = (j + 1) % 6
            faces.append((b0 + j, b0 + j1, b1 + j1, b1 + j))
    faces.append(tuple(range(5, -1, -1)))                 # flat base, hidden
    tip = len(verts)
    verts.append((LUG_CIRCLE * ca, 0.0021, LUG_CIRCLE * sa))
    b = (len(stations) - 1) * 6
    for j in range(6):
        faces.append((tip, b + j, b + (j + 1) % 6))
    return verts, faces


# ------------------------------------------------------------ scene assembly
def _material(mats, *names):
    for name in names:
        m = mats.get(name) if hasattr(mats, "get") else None
        if isinstance(m, bpy.types.Material):
            return m
    raise KeyError("hub.caps needs a material among " + ", ".join(names))


def _add_mesh(name, verts, faces, material, smooth=True):
    """Create one independent mesh object in the active scene collection."""
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([tuple(map(float, v)) for v in verts], [], faces)
    mesh.validate(verbose=False)
    mesh.update()
    if smooth:
        mesh.polygons.foreach_set("use_smooth", [True] * len(mesh.polygons))
    mesh.update()
    obj = bpy.data.objects.new(name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    mesh.materials.append(material)
    # Make all normals point outwards (the right side is a mirror image).
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(mesh)
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.to_mesh(mesh)
    bm.free()
    mesh.update()
    return obj


def caps(mats, wheels):
    """Append four decorative multi-spoke wheel covers with lug nuts.

    Parameters
    ----------
    mats : dict
        Material dict from ``scene.materials()``; uses ``alloy``, ``black``
        (fallback ``metal``) and ``chrome`` (fallback ``alloy``).
    wheels : sequence of dict
        The four wheel records produced by ``scene.wheel_regions``.

    Returns
    -------
    list of bpy.types.Object
        Four independent objects per wheel: alloy cover body (spokes, lip,
        hub, accent ring), dark window plate, chrome centre cap, and the
        chrome lug nuts.  Existing scene data are not modified.
    """
    alloy = _material(mats, "alloy", "metal", "chrome")
    dark = _material(mats, "black", "metal", "alloy")
    bright = _material(mats, "chrome", "alloy", "metal")

    # Geometry parts independent of the wheel; assembled once per wheel.
    lip = _lip_part()
    plate = _window_plate()
    hub = _hub_part()
    ring = _torus(0.033, 0.0016, 0.0008, major=40)
    centre = _centre_cap()
    spoke_parts = [_spoke(2.0 * math.pi * k / SPOKES) for k in range(SPOKES)]
    nut_parts = [_lug_nut(math.pi / 10.0 + 2.0 * math.pi * (k + 0.5) / LUGS)
                 for k in range(LUGS)]
    body = _merge([lip, hub, ring] + spoke_parts)
    nuts = _merge(nut_parts)

    created = []
    for idx, w in enumerate(wheels):
        wid = w.get("id", idx)
        c = w["center"]
        cx, cy = float(c[0]), float(c[1])
        radius = float(w["measured_radius"])
        width = float(w.get("measured_width", 0.216))
        sink = float(w["sink"])
        cz = radius - sink
        side = 1.0 if cy >= 0.0 else -1.0
        face_off = 0.5 * width - FACE_INSET
        face_y = cy + side * face_off

        # dark recess was built relative to the same face plane as the spokes
        def place(part):
            v = np.asarray(part[0], dtype=np.float64).copy()
            v[:, 1] = face_y + side * v[:, 1]
            v[:, 0] += cx
            v[:, 2] += cz
            return v, part[1]

        tag = "hubcap-%s" % wid
        created.append(_add_mesh(tag + "-body", *place(body), alloy))
        created.append(_add_mesh(tag + "-recess", *place(plate), dark))
        created.append(_add_mesh(tag + "-centre", *place(centre), bright))
        created.append(_add_mesh(tag + "-nuts", *place(nuts), bright,
                                 smooth=False))
    return created


# ------------------------------------------------------------------- test
def _selftest():
    """Run ``python hub.py`` inside Blender's Python for a geometry check."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    mats = {}
    for name, col, rough, metal in (("alloy", (0.38, 0.412, 0.43), 0.21, 0.85),
                                    ("black", (0.015, 0.014, 0.013), 0.44, 0.0),
                                    ("chrome", (0.53, 0.58, 0.6), 0.12, 0.96)):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        p = m.node_tree.nodes.get("Principled BSDF")
        p.inputs["Base Color"].default_value = (*col, 1.0)
        p.inputs["Roughness"].default_value = rough
        p.inputs["Metallic"].default_value = metal
        mats[name] = m

    # The four wheel records written by the R51 scene (same values as the log).
    wheels = [
        dict(id=2000424, center=[1.4579415, 0.8047413, 0.3361182],
             measured_radius=0.32488337, measured_width=0.21628714,
             sink=0.004994265),
        dict(id=2000483, center=[-1.3319104, -0.7910923, 0.3382647],
             measured_radius=0.32488337, measured_width=0.21628815,
             sink=0.0036165945),
        dict(id=2000487, center=[-1.3319099, 0.7911919, 0.3382647],
             measured_radius=0.32488334, measured_width=0.21628797,
             sink=0.003616596),
        dict(id=2000491, center=[1.4579414, -0.8047413, 0.3361181],
             measured_radius=0.32488334, measured_width=0.21628714,
             sink=0.004994265),
    ]

    # Existing object and light must survive untouched.
    sentinel_mesh = bpy.data.meshes.new("sentinel")
    sentinel = bpy.data.objects.new("sentinel", sentinel_mesh)
    bpy.context.scene.collection.objects.link(sentinel)
    light = bpy.data.lights.new("existing-light", "POINT")
    light_obj = bpy.data.objects.new("existing-light", light)
    bpy.context.scene.collection.objects.link(light_obj)
    before = len(bpy.data.objects), len(bpy.data.lights)

    made = caps(mats, wheels)
    assert (len(bpy.data.objects), len(bpy.data.lights)) == (before[0] + 16,
                                                              before[1])
    assert sentinel.name in bpy.data.objects and light_obj.name in bpy.data.objects

    for wi, w in enumerate(wheels):
        objs = made[wi * 4:(wi + 1) * 4]
        sy = 1.0 if w["center"][1] > 0 else -1.0
        cz = w["measured_radius"] - w["sink"]
        ys = []
        radii = []
        for ob in objs:
            me = ob.data
            assert len(me.vertices) > 0 and len(me.polygons) > 0
            co = np.empty(len(me.vertices) * 3, dtype=np.float64)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            assert np.isfinite(co).all()
            r = np.hypot(co[:, 0] - w["center"][0], co[:, 2] - cz)
            radii.append(r.max())
            ys.append(co[:, 1])
            # every polygon is non-degenerate
            assert all(p.area > 1e-12 for p in me.polygons)
        ymax = max(a.max() for a in ys) if sy > 0 else min(a.min() for a in ys)
        assert abs(abs(ymax) - (abs(w["center"][1]) +
                           (0.5 * w["measured_width"] - FACE_INSET) + 0.0032)) < 0.0008, (wi, ymax)
        assert max(radii) <= 0.20905 and max(radii) > 0.208, (wi, max(radii))

    # Left and right covers must be exact mirrors about the car centre plane.
    def bbox(ob):
        co = np.empty(len(ob.data.vertices) * 3, dtype=np.float64)
        ob.data.vertices.foreach_get("co", co)
        return co.reshape(-1, 3)
    for a0, b0, wa, wb in ((0, 12, wheels[0], wheels[3]),
                           (4, 8, wheels[1], wheels[2])):
        ca = np.array([wa["center"][0], wa["measured_radius"] - wa["sink"]])
        cb = np.array([wb["center"][0], wb["measured_radius"] - wb["sink"]])
        for k in range(4):
            va, vb = bbox(made[a0 + k]), bbox(made[b0 + k])
            ra = va[:, [0, 2]] - ca
            rb = vb[:, [0, 2]] - cb
            assert np.allclose(ra, rb, atol=1e-5), (a0, b0, k)
            assert np.allclose(va[:, 1] - wa["center"][1],
                               -(vb[:, 1] - wb["center"][1]), atol=1e-5), (a0, b0, k)

    print("hub self-test OK: %d objects, %d wheels, cover radius %.4f" %
          (len(made), len(wheels), COVER_R))


if __name__ == "__main__":
    _selftest()
