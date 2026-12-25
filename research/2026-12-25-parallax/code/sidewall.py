"""Shallow tyre-sidewall relief fitted to the post-load evaluated tyre surface.

Exec once after contact-load.py, materials.py and cabin.py, before world creation.
The only top-level names added by this file are _p1r8_sidewall_apply and the
_p1r8_sidewall_run call.  All generated geometry is world-space, one light batch
mesh, material pass_index 7, with no images, lettering, badges or new materials.
"""

def _p1r8_sidewall_apply():
    import math
    import bpy
    from mathutils import Vector
    from mathutils.bvhtree import BVHTree

    scene = globals().get("sc")
    if scene is None:
        scene = bpy.context.scene
    if bool(scene.get("p1r8_sidewall_v1", False)):
        print("P1-R8-SIDEWALL already applied; skipped", flush=True)
        return

    # Reuse the existing non-image rubber material from parts.py.  Its
    # pass_index is the contract's material number 7.
    mat = bpy.data.materials.get("Tyre shoulder rubber")
    if mat is None or int(mat.pass_index) != 7:
        mat = None
        for candidate in bpy.data.materials:
            if int(candidate.pass_index) != 7:
                continue
            tree = candidate.node_tree
            if tree is None or not any(n.type == "TEX_IMAGE" for n in tree.nodes):
                mat = candidate
                break
    if mat is None:
        print("P1-R8-SIDEWALL skipped: no non-image pass_index-7 rubber material", flush=True)
        return

    tyre_names = ("Object_255001", "Object_257", "Object_259001", "Object_261")
    depsgraph = bpy.context.evaluated_depsgraph_get()
    load_evidence = globals().get("compression")
    clearance = float(globals().get("_PARALLAX_CLEARANCE_M", 0.0005))
    guard_z = clearance + 0.012          # reject the closed bottom shoulder sector
    embed = 0.00065                      # feet enter the old tyre, so no floating shell
    segment_count = 96
    tick_count = 28
    ring_specs = (
        (0.858, 0.00120, 0.00028),
        (0.881, 0.00088, 0.00024),
        (0.904, 0.00150, 0.00034),
    )

    verts = []
    faces = []
    ring_count = 0
    tick_count_built = 0
    wheel_count = 0
    min_z = float("inf")

    # Positive side is +Y outboard; W is chosen so T x W points toward +Y.
    def add_strip(rows, height, closed):
        nonlocal min_z
        ncol = 6
        block = []
        for px, pz, wx, wz, width in rows:
            if pz < guard_z:
                return False
            for frac, lift in (
                (-0.50, -embed), (-0.30, height * 0.52), (-0.10, height),
                (0.10, height), (0.30, height * 0.52), (0.50, -embed),
            ):
                qx = px + wx * width * frac
                qz = pz + wz * width * frac
                if qz < guard_z:
                    return False
                origin = Vector((qx, cy + side * 0.55, qz))
                hit = bvh.ray_cast(origin, Vector((0.0, -side, 0.0)), 0.80)
                location = hit[0]
                if location is None or (location.y - cy) * side < 0.028:
                    return False
                block.append((qx, float(location.y) + side * lift, qz))
        base = len(verts)
        verts.extend(block)
        last = len(rows) if closed else len(rows) - 1
        for i in range(last):
            a = base + i * ncol
            b = base + ((i + 1) % len(rows)) * ncol
            for j in range(ncol - 1):
                if side > 0:
                    faces.append((a + j, b + j, b + j + 1, a + j + 1))
                else:
                    faces.append((a + j, a + j + 1, b + j + 1, b + j))
        if block:
            min_z = min(min_z, min(p[2] for p in block))
        return True

    for tyre_index, name in enumerate(tyre_names):
        obj = bpy.data.objects.get(name)
        if obj is None or obj.type != "MESH":
            continue
        evaluated = obj.evaluated_get(depsgraph)
        mesh = evaluated.to_mesh()
        world_matrix = evaluated.matrix_world
        points = [world_matrix @ v.co for v in mesh.vertices]
        polys = [tuple(p.vertices) for p in mesh.polygons]
        if not points or not polys:
            evaluated.to_mesh_clear()
            continue
        min_x = min(v.x for v in points)
        max_x = max(v.x for v in points)
        min_y = min(v.y for v in points)
        max_y = max(v.y for v in points)
        min_z_old = min(v.z for v in points)
        max_z_old = max(v.z for v in points)
        cx = 0.5 * (min_x + max_x)
        cy = 0.5 * (min_y + max_y)
        side = 1 if cy > 0.0 else -1
        radius = 0.340 if cx > 0.0 else 0.357

        # The returned static-load evidence carries the actual loaded centre.
        # The bbox fallback keeps the script usable if only `sc` is in scope.
        cz = max_z_old - radius
        if isinstance(load_evidence, dict):
            wheels = load_evidence.get("wheels", {})
            wheel = next(
                (w for w in wheels.values() if w.get("tyre_mesh") == name), None
            )
            if wheel is not None:
                centre = wheel.get("loaded_center_world_m", ())
                if len(centre) == 3:
                    cx, cy, cz = (float(centre[0]), float(centre[1]), float(centre[2]))
                    radius = float(wheel.get("tyre_radius_m", radius))
        elif not (abs(cx - 1.1792) < 0.03 or abs(cx + 1.4535) < 0.03):
            evaluated.to_mesh_clear()
            continue
        if not (0.30 < radius < 0.39 and max_z_old > 0.2 and min_z_old >= -0.01):
            evaluated.to_mesh_clear()
            continue

        # BVH is built from Blender's evaluated (subdivision-applied) original
        # tyre, after contact-load has changed its base vertices.  Keep only
        # vertices/faces in world space; no original mesh or modifier is edited.
        bvh = BVHTree.FromPolygons(points, polys)
        evaluated.to_mesh_clear()
        wheel_count += 1
        phase = 0.019 * (tyre_index + 1)

        # Three restrained concentric mould lines on the visible sidewall.
        for spec_index, (factor, width, height) in enumerate(ring_specs):
            ring_radius = radius * factor
            rows = []
            for i in range(segment_count):
                theta = 2.0 * math.pi * i / segment_count
                rr = ring_radius + 0.00007 * math.sin(3.0 * theta + phase + spec_index)
                ct = math.cos(theta)
                st = math.sin(theta)
                rows.append((
                    cx + rr * ct, cz + rr * st,
                    ct, st,                         # radial W
                    width * (1.0 + 0.035 * math.sin(2.0 * theta + phase)),
                ))
            if add_strip(rows, height, True):
                ring_count += 1

        # Short, slightly leaning shoulder sipes.  Their widths taper toward
        # both ends and alternate in radial extent; every failed/BVH-blocked or
        # near-ground strip is rejected as a whole.
        for k in range(tick_count):
            if k % 7 == 6:
                continue
            pattern = k % 4
            if pattern == 0:
                r0, r1 = 0.923, 0.947
            elif pattern == 1:
                r0, r1 = 0.930, 0.954
            elif pattern == 2:
                r0, r1 = 0.925, 0.950
            else:
                r0, r1 = 0.934, 0.960
            theta0 = 2.0 * math.pi * k / tick_count + phase
            skew = 0.026 * math.sin(1.73 * k + 0.61 * tyre_index)
            widths = (0.00050, 0.00088, 0.00064)
            rows = []
            for j, frac in enumerate((0.0, 0.5, 1.0)):
                theta = theta0 + skew * (frac - 0.5)
                rr = radius * (r0 + (r1 - r0) * frac)
                ct = math.cos(theta)
                st = math.sin(theta)
                rows.append((
                    cx + rr * ct, cz + rr * st,
                    st, -ct,                        # clockwise tangential W
                    widths[j],
                ))
            if add_strip(rows, 0.00027, False):
                tick_count_built += 1

    if not verts or not faces:
        scene["p1r8_sidewall_v1"] = True
        scene["p1r8_sidewall_summary"] = "wheels=0 rings=0 sipes=0"
        print("P1-R8-SIDEWALL skipped: BVH could not fit any relief", flush=True)
        return

    mesh = bpy.data.meshes.new("P1R8 sidewall relief batch mesh")
    mesh.from_pydata(verts, [], faces)
    mesh.materials.append(mat)
    mesh.update()
    mesh.validate(verbose=False)
    for polygon in mesh.polygons:
        polygon.use_smooth = True
    relief = bpy.data.objects.new("P1R8 sidewall relief batch", mesh)
    scene.collection.objects.link(relief)
    relief.pass_index = 7
    scene["p1r8_sidewall_v1"] = True
    scene["p1r8_sidewall_summary"] = (
        "wheels=%d rings=%d sipes=%d verts=%d faces=%d min_z=%.6f"
        % (wheel_count, ring_count, tick_count_built, len(verts), len(faces), min_z)
    )
    print(
        "P1-R8-SIDEWALL wheels=%d rings=%d sipes=%d verts=%d faces=%d min_z=%.6f"
        % (wheel_count, ring_count, tick_count_built, len(verts), len(faces), min_z),
        flush=True,
    )


try:
    _p1r8_sidewall_apply()
except Exception as _p1r8_sidewall_exc:
    print("P1-R8-SIDEWALL failed: %r" % (_p1r8_sidewall_exc,), flush=True)
    raise
