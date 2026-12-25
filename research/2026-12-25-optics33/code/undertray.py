"""Research-only modular undertray study for Blender 4.5.
Concept geometry only, not production/factory structure; all samples precede additions.
"""
import bpy
from math import cos, sin, pi
from mathutils import Vector
OBJ_NAME = "Undertray_Research_Detail"
TARGET_NAME = "Object_245"
MIN_Z, SAFE_Z = 0.065, 0.0005
Y_INNER, Y_OUTER = 0.240, 0.690
COVER = (-0.250, 0.060, 0.345, 0.585)
VENT = (-0.832, -0.552, 0.356, 0.576)
UP = Vector((0.0, 0.0, 1.0))
MAT_DEFS = {
    "satin": ("UT Research Satin", (0.082, 0.091, 0.100), 0.72, 0.47),
    "satin2": ("UT Research Satin B", (0.071, 0.080, 0.088), 0.68, 0.50),
    "access": ("UT Research Access", (0.112, 0.120, 0.128), 0.62, 0.52),
    "fastener": ("UT Research Fastener", (0.24, 0.25, 0.26), 0.90, 0.34),
    "fold": ("UT Research Heat Fold", (0.14, 0.105, 0.075), 0.80, 0.43),
    "slot": ("UT Research Slot", (0.014, 0.016, 0.019), 0.30, 0.68),
}
MAT_KEYS = tuple(MAT_DEFS)
MI = {k: i for i, k in enumerate(MAT_KEYS)}
V, F, FM = [], [], []
def _lin(a, b, n):
    return [a + (b - a) * i / (n - 1) for i in range(n)]
def _probe(scene, dg, x, y):
    """Walk upward through hits and accept only the original Object_245 face."""
    z = 0.0
    for _ in range(24):
        hit, loc, _n, _i, obj, _m = scene.ray_cast(dg, Vector((x, y, z)), UP, distance=1.25)
        if not hit: return None
        if obj is not None and obj.name == TARGET_NAME: return float(loc.z)
        z = float(loc.z) + 0.00015
        if z > 1.0: return None
    return None
def _specs():
    c0, c1, c2, c3 = COVER
    hx0, hx1, hy0, hy1 = c0 - 0.008, c1 + 0.008, c2 - 0.008, c3 + 0.008
    rows = [
        ("rear_a", -1.394, -0.938, Y_INNER, Y_OUTER, 0.0052, "satin", 5, 4),
        ("rear_b", -0.930, -0.454, Y_INNER, Y_OUTER, 0.0052, "satin2", 5, 4),
        ("mid_left", -0.446, hx0, Y_INNER, Y_OUTER, 0.0050, "satin", 3, 4),
        ("mid_right", hx1, 0.196, Y_INNER, Y_OUTER, 0.0050, "satin2", 3, 4),
        ("mid_low", hx0, hx1, Y_INNER, hy0, 0.0050, "satin2", 4, 2),
        ("mid_high", hx0, hx1, hy1, Y_OUTER, 0.0050, "satin", 4, 2),
        ("access", c0, c1, c2, c3, 0.0062, "access", 4, 4),
        ("front_a", 0.204, 0.638, Y_INNER, Y_OUTER, 0.0052, "satin2", 5, 4),
        ("front_b", 0.646, 1.094, Y_INNER, Y_OUTER, 0.0052, "satin", 5, 4),
    ]
    out = []
    for side, prefix in ((1, "L"), (-1, "R")):
        for key, x0, x1, y0, y1, thick, mat, nx, ny in rows:
            lo, hi = sorted((side * y0, side * y1))
            out.append(dict(id=f"{prefix}_{key}", key=key, side=side, x0=x0, x1=x1,
                            y0=lo, y1=hi, thick=thick, mat=mat, nx=nx, ny=ny))
    return out
def _sample(scene, dg, specs):
    count = 0
    for s in specs:
        xs, ys = _lin(s["x0"], s["x1"], s["nx"]), _lin(s["y0"], s["y1"], s["ny"])
        zz = [[_probe(scene, dg, x, y) for x in xs] for y in ys]
        count += len(xs) * len(ys)
        good = all(z is not None and MIN_Z + .003 < z < .16 for row in zz for z in row)
        if good:
            heights = [z for row in zz for z in row]
            good = max(heights) - min(heights) < .032
        s.update(xs=xs, ys=ys, zz=zz, ok=good)
        if good:
            s["eff"] = min(s["thick"], min(min(row) for row in zz) - MIN_Z - SAFE_Z)
            s["ok"] = s["eff"] >= 0.0015
    return count
def _z_at(s, x, y):
    xs, ys, zz = s["xs"], s["ys"], s["zz"]
    i, j = 0, 0
    while i < len(xs) - 2 and x > xs[i + 1]:
        i += 1
    while j < len(ys) - 2 and y > ys[j + 1]:
        j += 1
    u = max(0.0, min(1.0, (x - xs[i]) / (xs[i + 1] - xs[i])))
    v = max(0.0, min(1.0, (y - ys[j]) / (ys[j + 1] - ys[j])))
    a = zz[j][i] * (1 - u) + zz[j][i + 1] * u
    b = zz[j + 1][i] * (1 - u) + zz[j + 1][i + 1] * u
    return a * (1 - v) + b * v
def _add_slab(xs, ys, zz, thick, mat_i):
    nx, ny, base = len(xs), len(ys), len(V)
    nt = nx * ny
    for layer in (0, 1):
        for j, y in enumerate(ys):
            for i, x in enumerate(xs):
                V.append((x, y, zz[j][i] - layer * thick))
    for j in range(ny - 1):
        for i in range(nx - 1):
            a = base + j * nx + i
            F.append((a, a + 1, a + nx + 1, a + nx)); FM.append(mat_i)
            a += nt
            F.append((a, a + nx, a + nx + 1, a + 1)); FM.append(mat_i)
    for i in range(nx - 1):
        a = base + i
        F.append((a, a + nt, a + nt + 1, a + 1)); FM.append(mat_i)
        a = base + (ny - 1) * nx + i
        F.append((a + 1, a + 1 + nt, a + nt, a)); FM.append(mat_i)
    for j in range(ny - 1):
        a = base + j * nx
        F.append((a, a + nx, a + nx + nt, a + nt)); FM.append(mat_i)
        a = base + j * nx + nx - 1
        F.append((a + nx, a, a + nt, a + nx + nt)); FM.append(mat_i)
def _add_cyl(cx, cy, z_top, radius, height, sides, mat_i):
    base, z_bot = len(V), z_top - height
    for i in range(sides):
        a = 2.0 * pi * i / sides
        p = (cx + radius * cos(a), cy + radius * sin(a))
        V.append((*p, z_top)); V.append((*p, z_bot))
    F.append(tuple(base + 2 * i for i in range(sides))); FM.append(mat_i)
    F.append(tuple(base + 2 * i + 1 for i in reversed(range(sides)))); FM.append(mat_i)
    for i in range(sides):
        j = (i + 1) % sides
        F.append((base + 2 * i, base + 2 * i + 1, base + 2 * j + 1, base + 2 * j))
        FM.append(mat_i)
def _add_vent(parent, side, frame_i, slat_i, back_i):
    x0, x1, y0, y1 = VENT
    if side < 0:
        y0, y1 = -y1, -y0
    fw, count, blade = 0.012, 6, 0.008
    depth = min(0.004, parent["min_z"] - parent["eff"] - MIN_Z - 0.0008)
    if depth < 0.002: return False
    def pg(xa, xb, ya, yb, nx, ny, drop=0.0):
        xs, ys = _lin(xa, xb, nx), _lin(ya, yb, ny)
        zz = [[_z_at(parent, x, y) - parent["eff"] - drop for x in xs] for y in ys]
        return xs, ys, zz
    for box in ((x0, x0 + fw, y0, y1, 2, 5), (x1 - fw, x1, y0, y1, 2, 5),
                (x0 + fw, x1 - fw, y0, y0 + fw, 5, 2),
                (x0 + fw, x1 - fw, y1 - fw, y1, 5, 2)):
        _add_slab(*pg(*box), depth, frame_i)
    ix0, ix1, iy0, iy1 = x0 + fw, x1 - fw, y0 + fw, y1 - fw
    _add_slab(*pg(ix0, ix1, iy0, iy1, 6, 4, depth - 0.0003), 0.00055, back_i)
    gap = ((iy1 - iy0) - count * blade) / (count - 1)
    for k in range(count):
        ya = iy0 + k * (blade + gap)
        _add_slab(*pg(ix0, ix1, ya, ya + blade, 6, 2), depth * 0.80, slat_i)
    return True
def _add_fold(parent, side, mat_i):
    inner = side * (Y_INNER + 0.0015)
    root, width, sheet = 0.004, 0.006, 0.0013
    xs = _lin(parent["x0"] + 0.006, parent["x1"] - 0.006, 9)
    bases = [_z_at(parent, x, inner) - parent["eff"] for x in xs]
    drop = min(0.006, min(bases) - MIN_Z - sheet - 0.0005)
    if drop < 0.002: return False
    base = len(V)
    for x, zb in zip(xs, bases):
        yz = ((inner + side * root, zb), (inner, zb),
              (inner, zb - drop - sheet), (inner + side * width, zb - drop - sheet),
              (inner + side * width, zb - drop), (inner + side * sheet, zb - drop),
              (inner + side * sheet, zb - sheet), (inner + side * root, zb - sheet))
        V.extend((x, y, z) for y, z in yz)
    for k in range(len(xs) - 1):
        a, b = base + k * 8, base + (k + 1) * 8
        for i in range(8):
            j = (i + 1) % 8
            F.append((a + i, a + j, b + j, b + i)); FM.append(mat_i)
    F.append(tuple(base + i for i in range(8))); FM.append(mat_i)
    last = base + (len(xs) - 1) * 8
    F.append(tuple(last + i for i in reversed(range(8)))); FM.append(mat_i)
    return True
def _bolts(spec, mat_i):
    x0, x1, y0, y1 = spec["x0"], spec["x1"], spec["y0"], spec["y1"]
    ix, iy = min(0.025, (x1 - x0) * 0.22), min(0.025, (y1 - y0) * 0.25)
    xs = ([x0 + ix, x1 - ix] if x1 - x0 <= 0.34
          else [x0 + ix, (x0 + x1) * 0.5, x1 - ix])
    ys = [(y0 + y1) * 0.5] if y1 - y0 < 0.13 else [y0 + iy, y1 - iy]
    used = 0
    for x in xs:
        for y in ys:
            zb = _z_at(spec, x, y) - spec["eff"]
            if zb - 0.0034 < MIN_Z: continue
            _add_cyl(x, y, zb + 0.0002, 0.0062, 0.0012, 10, mat_i)
            _add_cyl(x, y, zb - 0.00105, 0.0035, 0.0022, 6, mat_i)
            used += 1
    return used
def build():
    """Sample Object_245, then add one grouped research-detail mesh."""
    V.clear(); F.clear(); FM.clear()
    scene = bpy.context.scene
    target = scene.objects.get(TARGET_NAME)
    if target is None:
        return {"ok": False, "error": "Object_245 not found"}
    old = bpy.data.objects.get(OBJ_NAME)
    old_mesh = old.data if old is not None and old.type == "MESH" else None
    if old is not None:
        bpy.data.objects.remove(old, do_unlink=True)
    if old_mesh is not None and old_mesh.users == 0:
        bpy.data.meshes.remove(old_mesh)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    specs = _specs()
    samples = _sample(scene, dg, specs)
    for s in specs:
        if s["ok"]: s["min_z"] = min(min(row) for row in s["zz"])
    valid = {s["id"]: s for s in specs if s["ok"]}
    if not valid: return {"ok": False, "error": "no conforming samples", "samples": samples}
    for s in valid.values():
        _add_slab(s["xs"], s["ys"], s["zz"], s["eff"], MI[s["mat"]])
    bolts = sum(_bolts(s, MI["fastener"]) for s in valid.values())
    vents, folds = 0, 0
    for side, prefix in ((1, "L"), (-1, "R")):
        parent = valid.get(prefix + "_rear_b")
        if parent:
            vents += int(_add_vent(parent, side, MI["satin2"], MI["fold"], MI["slot"]))
        for key in ("rear_a", "rear_b"):
            parent = valid.get(prefix + "_" + key)
            if parent:
                folds += int(_add_fold(parent, side, MI["fold"]))
    if not F: return {"ok": False, "error": "no geometry generated", "samples": samples}
    zmin, zmax = min(v[2] for v in V), max(v[2] for v in V)
    if zmin < MIN_Z - 1e-6: return {"ok": False, "error": "clearance guard", "z_min": zmin}
    if (min(v[0] for v in V) < -1.40 - 1e-6 or max(v[0] for v in V) > 1.10 + 1e-6
            or min(abs(v[1]) for v in V) < 0.235 - 1e-6
            or max(abs(v[1]) for v in V) > 0.695 + 1e-6):
        return {"ok": False, "error": "envelope guard"}
    materials = []
    for key in MAT_KEYS:
        name, color, metallic, roughness = MAT_DEFS[key]
        mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
        mat.use_nodes = True
        bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
        bsdf.inputs["Base Color"].default_value = (*color, 1.0)
        bsdf.inputs["Metallic"].default_value = metallic
        bsdf.inputs["Roughness"].default_value = roughness
        mat.diffuse_color = (*color, 1.0)
        mat.metallic, mat.roughness = metallic, roughness
        materials.append(mat)
    mesh = bpy.data.meshes.new(OBJ_NAME + "_Mesh")
    mesh.from_pydata(V, [], F)
    mesh.update()
    for mat in materials: mesh.materials.append(mat)
    for poly, mat_i in zip(mesh.polygons, FM):
        poly.material_index = mat_i
        poly.use_smooth = False
    mesh.validate(verbose=False, clean_customdata=False)
    obj = bpy.data.objects.new(OBJ_NAME, mesh)
    obj["purpose"] = "Research concept study; no production-structure claim."
    holder = target.users_collection[0] if target.users_collection else scene.collection
    holder.objects.link(obj)
    return {"ok": True, "object": OBJ_NAME, "target": TARGET_NAME,
            "samples": samples, "vertices": len(V), "faces": len(F),
            "sections": len(valid), "fasteners": bolts,
            "vent_banks": vents, "folded_edges": folds,
            "z_min": round(zmin, 6), "z_max": round(zmax, 6),
            "materials": [MAT_DEFS[k][0] for k in MAT_KEYS],
            "note": "Research concept detail; not a factory or production claim."}
