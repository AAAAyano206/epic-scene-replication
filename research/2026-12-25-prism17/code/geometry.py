"""PRISM-17: calibrate the four wheel assemblies to the supplied vehicle dimensions.

This module is exec-injected after the complete ``mould`` stage and before the
world is created.  It reads ``here.parent/dimensions.json`` (with the three
upstream-certified values as a documented late fallback), computes a target
centre for each wheel from ``compression['wheels'][*]['loaded_center_world_m']``
and translates *only* the wheel-associated geometry in world X/Y.

The old centres are the authoritative baseline.  The wheelbase change is split
equally between the front and rear axles; the track change is split equally
between the left and right wheels of each axle.  Z, the contact-load
deformation, all materials/material numbers, all transforms' linear parts and
the complete non-wheel scene stay untouched.

All local names live in ``_prism17_geometry_run``.  The single helper name is
removed from the exec globals again after the call.
"""


def _prism17_geometry_run(compression, sc, bpy, np, here, dest, Vector, meshes):
    import hashlib
    import json
    import math
    import re
    import time
    from pathlib import Path

    started = time.monotonic()
    keys = ("front_left", "front_right", "rear_left", "rear_right")
    labels = {
        "front_left": "Front L",
        "front_right": "Front R",
        "rear_left": "Rear L",
        "rear_right": "Rear R",
    }
    # ident = 71 + int(front)*2 + int(side > 0) in parts.py and finish.py.
    expected_pass = {
        "front_left": 74,
        "front_right": 73,
        "rear_left": 72,
        "rear_right": 71,
    }
    pass_to_key = {v: k for k, v in expected_pass.items()}
    # Identity of the four GLB wheel carriers, measured in the preceding
    # parallax material-slot ray probe (log/caliper-rays.txt).  This is a
    # fixed identity table, not a nearest-centre selection.
    source_assembly = {
        "front_left": "Object_185",
        "front_right": "Object_183",
        "rear_left": "Object_257002",
        "rear_right": "Object_255",
    }
    assembly_marker = {
        "front_left": "Meshescaliper0031_diff",
        "front_right": "Meshescaliper0011_diff",
        "rear_left": "Meshesmeshescaliper1mtlobj0021_diff",
        "rear_right": "Meshesmeshescaliper0021mtlobj1_diff",
    }
    source_tyres = frozenset(
        ("Object_255001", "Object_257", "Object_259001", "Object_261")
    )
    prompt_dimensions = {"wheelbase": 2.62, "track_front": 1.668, "track_rear": 1.62}
    role_by_suffix = {
        "disc": "disc",
        "disc hat": "disc_hat",
        "bolt": "bolt",
        "drill mouths": "drill_mouths",
        "boss": "boss",
        "fine gold bevel": "fine_gold_bevel",
        "sidewall bead": "sidewall_bead",
    }
    expected_counts = {
        "tyre": 1,
        "shoulder_blocks": 1,
        "sidewall_bead": 2,
        "source_assembly": 1,
        "disc": 1,
        "disc_hat": 1,
        "bolt": 2,
        "drill_mouths": 1,
        "boss": 1,
        "fine_gold_bevel": 1,
        "center_shield": 1,
        "enamel": 1,
    }
    relief_prefix = "P1R8 sidewall relief batch"
    relief_band = (0.82, 1.00)
    move_tolerance = 2.0e-4       # metres, final transform/measurement check
    z_tolerance = 1.0e-6
    body_tolerance = 1.0e-7
    disc_anchor_tolerance = 2.0e-3
    assembly_anchor_tolerance = 1.0e-2

    def fail(message):
        raise RuntimeError("PRISM17-GEOMETRY: " + str(message))

    def maxabs(a):
        return float(np.max(np.abs(a))) if np.size(a) else 0.0

    def vec(a):
        a = tuple(a)
        return [float(a[0]), float(a[1]), float(a[2])]

    def local_coords(mesh):
        n = len(mesh.vertices)
        arr = np.empty(n * 3, dtype=np.float32)
        if n:
            mesh.vertices.foreach_get("co", arr)
        return arr.reshape(n, 3).astype(np.float64).copy()

    def world_coords(ob):
        co = local_coords(ob.data)
        m = np.asarray(ob.matrix_world, dtype=np.float64)
        return co @ m[:3, :3].T + m[:3, 3]

    def bbox_center(points):
        lo = points.min(axis=0)
        hi = points.max(axis=0)
        return (lo + hi) * 0.5

    def sha_bytes(arr):
        return hashlib.sha256(np.ascontiguousarray(arr).tobytes()).hexdigest()

    # ------------------------------------------------------------------
    # 0. One-shot guard and input dimensions
    # ------------------------------------------------------------------
    if bool(sc.get("prism17_geometry_applied", False)):
        fail("geometry calibration was already applied to this scene; refusing to move twice")

    dim_path = Path(here).parent / "dimensions.json"
    dimensions_file_found = dim_path.is_file()
    if dimensions_file_found:
        try:
            raw_dims = json.loads(dim_path.read_text(encoding="utf-8"))
        except Exception as exc:
            fail("cannot parse %s: %r" % (str(dim_path), exc))
        if not isinstance(raw_dims, dict):
            fail("%s must contain a JSON object" % str(dim_path))
        dims = {}
        for name in ("wheelbase", "track_front", "track_rear"):
            if name not in raw_dims:
                fail("%s is missing required key %r" % (str(dim_path), name))
            try:
                value = float(raw_dims[name])
            except Exception:
                fail("%s[%r] is not a finite number" % (str(dim_path), name))
            if not math.isfinite(value) or value <= 0.0:
                fail("%s[%r] must be a positive finite metre value" % (str(dim_path), name))
            dims[name] = value
        dimension_source = "file"
    else:
        dims = dict(prompt_dimensions)
        dimension_source = "prompt-default (dimensions.json missing)"

    # ------------------------------------------------------------------
    # 1. Old centres from the compression evidence (the mandated baseline)
    # ------------------------------------------------------------------
    if not isinstance(compression, dict):
        fail("compression evidence is missing or is not a dictionary")
    wheel_evidence = compression.get("wheels")
    if not isinstance(wheel_evidence, dict):
        fail("compression['wheels'] is missing")
    if set(wheel_evidence.keys()) != set(keys):
        fail(
            "compression['wheels'] keys differ from the four expected wheels: %r"
            % (sorted(wheel_evidence.keys()),)
        )

    centres = {}
    radii = {}
    for key in keys:
        entry = wheel_evidence[key]
        if not isinstance(entry, dict):
            fail("compression['wheels'][%r] is not a dictionary" % key)
        centre = entry.get("loaded_center_world_m")
        if not isinstance(centre, (list, tuple)) or len(centre) != 3:
            fail("compression wheel %s has no 3-component loaded_center_world_m" % key)
        centre = [float(centre[0]), float(centre[1]), float(centre[2])]
        if not all(math.isfinite(v) for v in centre):
            fail("compression wheel %s centre is not finite" % key)
        centres[key] = centre
        try:
            radius = float(entry.get("tyre_radius_m"))
        except Exception:
            fail("compression wheel %s has no numeric tyre_radius_m" % key)
        if not math.isfinite(radius) or radius <= 0.0:
            fail("compression wheel %s has an invalid tyre_radius_m" % key)
        radii[key] = radius

    front_axle_x0 = 0.5 * (centres["front_left"][0] + centres["front_right"][0])
    rear_axle_x0 = 0.5 * (centres["rear_left"][0] + centres["rear_right"][0])
    old_wheelbase = front_axle_x0 - rear_axle_x0
    old_track_front = centres["front_left"][1] - centres["front_right"][1]
    old_track_rear = centres["rear_left"][1] - centres["rear_right"][1]
    if not (old_wheelbase > 0.0 and old_track_front > 0.0 and old_track_rear > 0.0):
        fail(
            "old baseline is not a positive front-minus-rear x / left-minus-right y layout: "
            "wheelbase=%r track_front=%r track_rear=%r"
            % (old_wheelbase, old_track_front, old_track_rear)
        )
    axle_mid_x0 = 0.5 * (front_axle_x0 + rear_axle_x0)
    front_track_mid_y0 = 0.5 * (centres["front_left"][1] + centres["front_right"][1])
    rear_track_mid_y0 = 0.5 * (centres["rear_left"][1] + centres["rear_right"][1])

    half_wb_change = 0.5 * (dims["wheelbase"] - old_wheelbase)
    half_front_track_change = 0.5 * (dims["track_front"] - old_track_front)
    half_rear_track_change = 0.5 * (dims["track_rear"] - old_track_rear)

    target = {}
    for key in keys:
        x, y, z = centres[key]
        if key.startswith("front"):
            x += half_wb_change
            y += half_front_track_change if key.endswith("left") else -half_front_track_change
        else:
            x -= half_wb_change
            y += half_rear_track_change if key.endswith("left") else -half_rear_track_change
        target[key] = [x, y, z]
    delta = {
        key: [target[key][0] - centres[key][0],
              target[key][1] - centres[key][1],
              target[key][2] - centres[key][2]]
        for key in keys
    }
    for key in keys:
        if delta[key][2] != 0.0:
            fail("internal z target is non-zero for %s" % key)

    # Internal exactness checks for the affine split.
    target_wheelbase = (
        0.5 * (target["front_left"][0] + target["front_right"][0])
        - 0.5 * (target["rear_left"][0] + target["rear_right"][0])
    )
    target_track_front = target["front_left"][1] - target["front_right"][1]
    target_track_rear = target["rear_left"][1] - target["rear_right"][1]
    if max(abs(target_wheelbase - dims["wheelbase"]),
           abs(target_track_front - dims["track_front"]),
           abs(target_track_rear - dims["track_rear"])) > 1.0e-12:
        fail("computed targets do not reproduce the requested dimensions")
    target_axle_mid_x = 0.5 * (
        0.5 * (target["front_left"][0] + target["front_right"][0])
        + 0.5 * (target["rear_left"][0] + target["rear_right"][0])
    )
    if abs(target_axle_mid_x - axle_mid_x0) > 1.0e-12:
        fail("targets do not preserve the old axle midpoint in x")

    # ------------------------------------------------------------------
    # 2. Collect the wheel-associated entities by identity, not proximity
    # ------------------------------------------------------------------
    bpy.context.view_layer.update()
    scene_objs = {ob.name: ob for ob in sc.objects}

    def get_scene_mesh(name, why):
        if not isinstance(name, str) or name not in scene_objs:
            fail("%s object %r is not present in the current scene" % (why, name))
        ob = scene_objs[name]
        if ob.type != "MESH":
            fail("%s object %r is not a mesh" % (why, name))
        return ob

    seen = {}
    groups = {key: {} for key in keys}

    def put(key, role, ob):
        previous = seen.get(ob.name)
        if previous is not None:
            if previous != (key, role):
                fail(
                    "object %r was assigned to both %r and %r"
                    % (ob.name, previous, (key, role))
                )
            return
        seen[ob.name] = (key, role)
        groups[key].setdefault(role, []).append(ob)

    compression_shoulders = {}
    compression_beads = {}

    # 2a. Compression names are the authoritative per-wheel evidence for the
    #     original tyre and for the two deformed rubber additions.
    for key in keys:
        entry = wheel_evidence[key]
        tyre_name = entry.get("tyre_mesh")
        if not isinstance(tyre_name, str):
            fail("compression wheel %s does not name its tyre_mesh" % key)
        put(key, "tyre", get_scene_mesh(tyre_name, "tyre_mesh for %s" % key))

        shoulders = entry.get("shoulder_block_objects")
        if not isinstance(shoulders, (list, tuple)) or not shoulders:
            fail("compression wheel %s has no shoulder_block_objects" % key)
        compression_shoulders[key] = set(shoulders)
        for name in shoulders:
            put(key, "shoulder_blocks", get_scene_mesh(name, "shoulder block for %s" % key))

        beads = entry.get("sidewall_bead_objects")
        if not isinstance(beads, (list, tuple)) or not beads:
            fail("compression wheel %s has no sidewall_bead_objects" % key)
        compression_beads[key] = set(beads)
        for name in beads:
            put(key, "sidewall_bead", get_scene_mesh(name, "sidewall bead for %s" % key))

    if {ob.name for ob in groups["front_left"]["tyre"]} != {
        wheel_evidence["front_left"]["tyre_mesh"]
    }:
        fail("internal tyre ownership error")

    # 2b. The four source wheel carriers: fixed identity table plus a
    #     material-slot marker check that also disambiguates left from right.
    for key in keys:
        ob = get_scene_mesh(source_assembly[key], "source wheel assembly for %s" % key)
        put(key, "source_assembly", ob)
        mat_names = set()
        for m in ob.data.materials:
            if m is not None:
                mat_names.add(str(m.name))
        for slot in ob.material_slots:
            if slot.material is not None:
                mat_names.add(str(slot.material.name))
        if assembly_marker[key] not in mat_names:
            fail(
                "source assembly %r for %s lacks its measured side/front material marker %r; "
                "refusing to guess wheel identity by position"
                % (ob.name, key, assembly_marker[key])
            )

    # 2c. All other generators are identified by their deterministic object
    #     names, plus the wheel pass_index values written by parts.py/finish.py.
    relief_candidates = []
    for name, ob in scene_objs.items():
        if name.startswith(relief_prefix):
            if ob.type != "MESH":
                fail("merged sidewall relief candidate %r is not a mesh" % name)
            relief_candidates.append(ob)
            continue
        if name in seen or ob.type != "MESH":
            continue

        matched_key = None
        suffix = None
        for key in keys:
            lab = labels[key]
            if name.startswith(lab + " "):
                matched_key = key
                suffix = name[len(lab) + 1:]
                break
        if matched_key is not None:
            base = re.sub(r"\.\d+$", "", suffix)
            role = role_by_suffix.get(base)
            wheel_pass = int(ob.pass_index)
            if role is None:
                if wheel_pass != expected_pass[matched_key]:
                    fail(
                        "label-prefixed wheel-like object %r (pass_index=%d) cannot be "
                        "assigned to %s (expected pass_index=%d)"
                        % (name, wheel_pass, matched_key, expected_pass[matched_key])
                    )
                # A new labelled part from the same generator should still be
                # moved with its label's wheel rather than silently left behind.
                role = "generated_" + base.replace(" ", "_")
            if wheel_pass != expected_pass[matched_key]:
                fail(
                    "wheel part %r has the %s label but pass_index=%d (expected %d)"
                    % (name, labels[matched_key], wheel_pass, expected_pass[matched_key])
                )
            put(matched_key, role, ob)
            continue

        if name.startswith("Center shield"):
            key = pass_to_key.get(int(ob.pass_index))
            if key is None:
                fail("Center shield object %r has unexpected pass_index=%d" % (name, int(ob.pass_index)))
            put(key, "center_shield", ob)
            continue
        if name.startswith("Enamel"):
            key = pass_to_key.get(int(ob.pass_index))
            if key is None:
                fail("Enamel object %r has unexpected pass_index=%d" % (name, int(ob.pass_index)))
            put(key, "enamel", ob)
            continue
        if name.startswith("Tyre shoulder blocks"):
            key = pass_to_key.get(int(ob.pass_index))
            if key is None:
                fail("Tyre shoulder blocks object %r has unexpected pass_index=%d" % (name, int(ob.pass_index)))
            put(key, "shoulder_blocks", ob)
            continue
        if name.startswith("Tyre lettering "):
            rest = name[len("Tyre lettering "):]
            key_part, sep, idx_part = rest.rpartition(" ")
            if not sep or key_part not in keys or not idx_part.isdigit():
                fail("cannot parse embossed lettering object name %r" % name)
            put(key_part, "lettering", ob)
            continue
        if name.startswith("Tyre ") or name.startswith("P1R8 sidewall"):
            fail("wheel-looking object %r was not classified; refusing to leave it unmoved" % name)

    if len(relief_candidates) > 1:
        fail("more than one merged sidewall relief object was found: %r" % [o.name for o in relief_candidates])

    # Cross-check the compression lists against the scanned identities.
    for key in keys:
        got_shoulders = {ob.name for ob in groups[key].get("shoulder_blocks", [])}
        got_beads = {ob.name for ob in groups[key].get("sidewall_bead", [])}
        if got_shoulders != compression_shoulders[key]:
            fail(
                "%s shoulder block set differs between compression and pass_index identity: %r vs %r"
                % (key, sorted(got_shoulders), sorted(compression_shoulders[key]))
            )
        if got_beads != compression_beads[key]:
            fail(
                "%s sidewall bead set differs between compression and object label identity: %r vs %r"
                % (key, sorted(got_beads), sorted(compression_beads[key]))
            )
        for role in ("shoulder_blocks", "sidewall_bead"):
            for ob in groups[key].get(role, []):
                if int(ob.pass_index) != expected_pass[key]:
                    fail(
                        "%s %s object %r has pass_index=%d (expected %d)"
                        % (key, role, ob.name, int(ob.pass_index), expected_pass[key])
                    )

    for key in keys:
        for role, expected in expected_counts.items():
            got = len(groups[key].get(role, []))
            if got != expected:
                fail(
                    "%s has %d %s entities, expected %d; roles present=%r"
                    % (key, got, role, expected, sorted(groups[key].keys()))
                )
    lettering_counts = {key: len(groups[key].get("lettering", [])) for key in keys}
    if any(lettering_counts.values()):
        if any(count != 3 for count in lettering_counts.values()):
            fail("embossed lettering is only partially present: %r" % lettering_counts)
    lettering_present = all(count == 3 for count in lettering_counts.values())

    # Compression's own vertex/object totals must be fully accounted for by
    # our identity sets.  A mismatch means a wheel entity would be left behind.
    rigid_count_evidence = {}
    for key in keys:
        entry = wheel_evidence[key]
        rigid = []
        deform = []
        for role, obs in groups[key].items():
            if role in ("tyre", "shoulder_blocks", "sidewall_bead", "lettering"):
                if role != "lettering":
                    deform.extend(obs)
            else:
                rigid.extend(obs)
        try:
            want_rigid_objects = int(entry["rigid_object_count"])
            want_rigid_vertices = int(entry["rigid_vertex_count"])
            want_deform_vertices = int(entry["deform_vertex_count"])
        except Exception:
            fail("compression wheel %s is missing rigid/deform count evidence" % key)
        got_rigid_objects = len(rigid)
        got_rigid_vertices = int(sum(len(o.data.vertices) for o in rigid))
        got_deform_vertices = int(sum(len(o.data.vertices) for o in deform))
        if (got_rigid_objects, got_rigid_vertices, got_deform_vertices) != (
            want_rigid_objects, want_rigid_vertices, want_deform_vertices
        ):
            fail(
                "%s association is incomplete: rigid objs/verts=%d/%d (compression %d/%d), "
                "deform verts=%d (compression %d); roles=%r"
                % (
                    key, got_rigid_objects, got_rigid_vertices,
                    want_rigid_objects, want_rigid_vertices,
                    got_deform_vertices, want_deform_vertices,
                    {r: len(v) for r, v in groups[key].items()},
                )
            )
        rigid_count_evidence[key] = {
            "rigid_objects": got_rigid_objects,
            "rigid_vertices": got_rigid_vertices,
            "deform_vertices": got_deform_vertices,
        }

    if {wheel_evidence[key]["tyre_mesh"] for key in keys} != set(source_tyres):
        fail("compression tyre_mesh names differ from the four source tyres")

    # ------------------------------------------------------------------
    # 3. The single merged sidewall-relief mesh: split its individual vertices
    # ------------------------------------------------------------------
    relief_obj = None
    relief_local0 = None
    relief_world0 = None
    relief_sig0 = None
    relief_idx = {}
    relief_meta = None
    if relief_candidates:
        relief_obj = relief_candidates[0]
        if relief_obj.name in seen:
            fail("merged relief object %r is also assigned as a rigid part" % relief_obj.name)
        rmesh = relief_obj.data
        nrv = len(rmesh.vertices)
        if nrv == 0:
            fail("merged sidewall relief mesh has no vertices")
        if int(rmesh.users) != 1:
            fail(
                "merged sidewall relief mesh %r is shared by %d users; per-vertex "
                "translation would affect geometry outside this wheel set"
                % (rmesh.name, int(rmesh.users))
            )
        summary = sc.get("p1r8_sidewall_summary", "")
        summary_match = re.search(r"verts=(\d+)", str(summary))
        if summary_match and int(summary_match.group(1)) != nrv:
            fail(
                "p1r8 sidewall summary vertex count %s disagrees with mesh vertex count %d"
                % (summary_match.group(1), nrv)
            )

        relief_local0 = local_coords(rmesh)
        rmat = np.asarray(relief_obj.matrix_world, dtype=np.float64)
        relief_world0 = relief_local0 @ rmat[:3, :3].T + rmat[:3, 3]

        # Connected components via polygon connectivity.  No vertices are
        # merged by from_pydata; every ring strip / sipe strip is one island.
        parent = list(range(nrv))

        def find(a):
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a

        for poly in rmesh.polygons:
            vs = poly.vertices
            if len(vs) < 2:
                continue
            root = find(int(vs[0]))
            for vi in vs[1:]:
                q = find(int(vi))
                if q != root:
                    parent[q] = root
        comps = {}
        for i in range(nrv):
            comps.setdefault(find(i), []).append(i)

        assign = {key: [] for key in keys}
        comp_size_hist = {}
        band = {key: [float("inf"), float("-inf")] for key in keys}
        for inds in comps.values():
            idx = np.asarray(inds, dtype=np.int64)
            pts = relief_world0[idx]
            hits = []
            comp_bands = {}
            for key in keys:
                c = centres[key]
                rr = np.hypot(pts[:, 0] - c[0], pts[:, 2] - c[2]) / radii[key]
                lo = float(rr.min())
                hi = float(rr.max())
                comp_bands[key] = (lo, hi)
                side_ok = (float(np.mean(pts[:, 1])) > 0.0) == (c[1] > 0.0)
                if lo >= relief_band[0] and hi <= relief_band[1] and side_ok:
                    hits.append(key)
            if len(hits) != 1:
                fail(
                    "merged relief component of %d vertices cannot be separated by its "
                    "radial annulus: candidates=%r bands=%r"
                    % (len(idx), hits, {k: [round(v[0], 5), round(v[1], 5)] for k, v in comp_bands.items()})
                )
            key = hits[0]
            lo, hi = comp_bands[key]
            band[key][0] = min(band[key][0], lo)
            band[key][1] = max(band[key][1], hi)
            assign[key].append(idx)
            size = str(int(len(idx)))
            comp_size_hist[size] = comp_size_hist.get(size, 0) + 1

        if sum(len(part) for parts in assign.values() for part in parts) != nrv:
            fail("merged relief vertex partition does not cover every vertex exactly once")

        relief_vertex_meta = {}
        for key in keys:
            if assign[key]:
                idx = np.sort(np.concatenate(assign[key]))
                if len(np.unique(idx)) != len(idx):
                    fail("merged relief vertex sets overlap for %s" % key)
                contiguous = bool(np.array_equal(idx, np.arange(int(idx[0]), int(idx[-1]) + 1)))
                relief_idx[key] = idx
                relief_vertex_meta[key] = {
                    "vertices": int(len(idx)),
                    "index_min": int(idx[0]),
                    "index_max": int(idx[-1]),
                    "contiguous": contiguous,
                    "index_sha256": sha_bytes(idx.astype(np.int64)),
                }
            else:
                relief_vertex_meta[key] = {
                    "vertices": 0,
                    "index_min": None,
                    "index_max": None,
                    "contiguous": False,
                    "index_sha256": sha_bytes(np.empty(0, dtype=np.int64)),
                }
        all_idx = np.sort(np.concatenate([a for parts in assign.values() for a in parts]))
        if len(all_idx) != nrv or not np.array_equal(all_idx, np.arange(nrv)):
            fail("merged relief vertex partition is not a disjoint cover of 0..n-1")

        # A stable order check: sidewall.py iterates its tyre tuple in sorted
        # original-tyre name order.  This is supporting evidence, not the
        # primary assignment (the annulus uniqueness above is).
        order_keys = []
        for part in sorted(assign.items(), key=lambda kv: int(np.min(kv[1][0])) if kv[1] else 10 ** 18):
            if part[1]:
                order_keys.append(part[0])
        by_tyre_name = sorted(keys, key=lambda k: wheel_evidence[k]["tyre_mesh"])
        order_ok = order_keys == by_tyre_name

        relief_meta = {
            "object": relief_obj.name,
            "vertices": int(nrv),
            "component_count": int(len(comps)),
            "component_size_histogram": comp_size_hist,
            "vertex_partition_by_wheel": relief_vertex_meta,
            "radius_ratio_bounds": {
                key: [round(band[key][0], 7), round(band[key][1], 7)]
                for key in keys
            },
            "annulus_band": list(relief_band),
            "all_vertices_covered_disjointly": True,
            "component_order_matches_sorted_tyre_names": bool(order_ok),
            "object_pass_index": int(relief_obj.pass_index),
            "summary": str(summary),
        }

    # ------------------------------------------------------------------
    # 4. Snapshot the scene before any mutation
    # ------------------------------------------------------------------
    objs0 = list(sc.objects)
    names0 = {o.name for o in objs0}
    name_to_obj0 = {o.name: o for o in objs0}
    type0 = {o.name: o.type for o in objs0}
    mat_pass0 = {m.name: int(m.pass_index) for m in bpy.data.materials}
    obj_pass0 = {o.name: int(o.pass_index) for o in objs0}
    mw0 = {o.name: np.asarray(o.matrix_world, dtype=np.float64).copy() for o in objs0}
    world0 = {}
    for o in objs0:
        if o.type == "MESH":
            world0[o.name] = world_coords(o)

    target_names = set(seen.keys())
    if relief_obj is not None:
        target_names.add(relief_obj.name)
    if not target_names <= names0:
        fail("an assigned wheel object disappeared from the scene before the snapshot")
    body_names = names0 - target_names
    if not body_names:
        fail("no non-wheel objects were found; refusing an unbounded wheel-only move")

    def shape_sig(ob):
        me = ob.data
        mats = tuple(
            (
                s.material.name if s.material is not None else None,
                int(s.material.pass_index) if s.material is not None else None,
                str(s.link),
            )
            for s in ob.material_slots
        )
        midx = np.fromiter(
            (int(p.material_index) for p in me.polygons), dtype=np.int32, count=len(me.polygons)
        )
        return (
            str(me.name), int(len(me.vertices)), int(len(me.polygons)),
            sha_bytes(midx), mats, int(ob.pass_index),
        )

    recs = []
    for key in keys:
        for role, obs in groups[key].items():
            for ob in obs:
                recs.append({
                    "key": key,
                    "role": role,
                    "obj": ob,
                    "name": ob.name,
                    "n": int(len(ob.data.vertices)),
                    "m0": ob.matrix_world.copy(),
                    "mw0": mw0[ob.name].copy(),
                    "local0": local_coords(ob.data),
                    "w0": world0[ob.name].copy(),
                    "sig0": shape_sig(ob),
                })
    if relief_obj is not None:
        relief_sig0 = shape_sig(relief_obj)

    # Identity anchor probes: generated disc bbox x/z must be centred on the
    # compression centre, the source assembly bbox x/z on the same axle, and
    # the tyre bbox x on the same centre.  These verify the fixed identities;
    # they are never used to look up a nearest wheel.
    anchor_before = {}
    for key in keys:
        dc = np.asarray(world0[groups[key]["disc"][0].name])
        dbc = bbox_center(dc)
        d_err = float(max(abs(dbc[0] - centres[key][0]), abs(dbc[2] - centres[key][2])))
        ac = np.asarray(world0[groups[key]["source_assembly"][0].name])
        abc = bbox_center(ac)
        a_err = float(max(abs(abc[0] - centres[key][0]), abs(abc[2] - centres[key][2])))
        tc = np.asarray(world0[groups[key]["tyre"][0].name])
        tbc = bbox_center(tc)
        t_err = float(abs(tbc[0] - centres[key][0]))
        disc_y_sign = bool(np.mean(dc[:, 1]) > 0.0) == bool(centres[key][1] > 0.0)
        anchor_before[key] = {
            "disc_bbox_center_xz_before_m": [float(dbc[0]), float(dbc[2])],
            "disc_anchor_error_before_m": d_err,
            "assembly_bbox_center_xz_before_m": [float(abc[0]), float(abc[2])],
            "assembly_anchor_error_before_m": a_err,
            "tyre_bbox_center_x_before_m": float(tbc[0]),
            "tyre_anchor_error_before_m": t_err,
            "disc_side_matches_wheel_side": bool(disc_y_sign),
        }
        if d_err > disc_anchor_tolerance:
            fail(
                "%s generated disc bbox centre is not on the compression centre (error %.6g m); "
                "wheel identity set is not valid" % (key, d_err)
            )
        if a_err > assembly_anchor_tolerance:
            fail(
                "%s source assembly bbox centre is not on its compression axle (error %.6g m); "
                "source assembly identity table is not valid" % (key, a_err)
            )
        if t_err > assembly_anchor_tolerance:
            fail("%s tyre bbox x centre is not on its compression centre (error %.6g m)" % (key, t_err))
        if not disc_y_sign:
            fail("%s generated disc is on the opposite side (y sign) from its wheel label" % key)

    comp_digest0 = hashlib.sha256(
        json.dumps(compression, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
    ).hexdigest()

    # ------------------------------------------------------------------
    # 5. Apply: translation only, one rigid delta per wheel
    # ------------------------------------------------------------------
    def rollback():
        try:
            for rec in recs:
                rec["obj"].matrix_world = rec["m0"]
            if relief_obj is not None:
                arr = relief_local0.astype(np.float32)
                relief_obj.data.vertices.foreach_set("co", arr.ravel())
                relief_obj.data.update()
            bpy.context.view_layer.update()
        except Exception:
            pass

    try:
        for rec in recs:
            m = rec["obj"].matrix_world.copy()
            d = delta[rec["key"]]
            m.translation.x += float(d[0])
            m.translation.y += float(d[1])
            rec["obj"].matrix_world = m

        if relief_obj is not None:
            arr = relief_local0.copy()
            rmat = np.asarray(relief_obj.matrix_world, dtype=np.float64)
            inv_linear = np.linalg.inv(rmat[:3, :3])
            for key in keys:
                idx = relief_idx.get(key)
                if idx is None or len(idx) == 0:
                    continue
                d_local = inv_linear @ np.asarray(delta[key], dtype=np.float64)
                arr[idx, :] += d_local
            relief_obj.data.vertices.foreach_set("co", arr.astype(np.float32).ravel())
            relief_obj.data.update()
        bpy.context.view_layer.update()
    except Exception:
        rollback()
        raise

    # ------------------------------------------------------------------
    # 6. Re-measure everything and verify scope, identity and invariants
    # ------------------------------------------------------------------
    try:
        objs1 = list(sc.objects)
        names1 = {o.name for o in objs1}
        if names1 != names0 or len(objs1) != len(objs0):
            fail("the scene object set changed during geometry calibration")
        obj_pass1 = {o.name: int(o.pass_index) for o in objs1}
        if obj_pass1 != obj_pass0:
            fail("an object pass_index changed during geometry calibration")
        mat_pass1 = {m.name: int(m.pass_index) for m in bpy.data.materials}
        if mat_pass1 != mat_pass0:
            fail("a material pass_index changed during geometry calibration")

        mw1 = {o.name: np.asarray(o.matrix_world, dtype=np.float64).copy() for o in objs1}
        world1 = {}
        for o in objs1:
            if o.type == "MESH":
                world1[o.name] = world_coords(o)

        body_matrix_drift = 0.0
        body_world_drift = 0.0
        for name in body_names:
            body_matrix_drift = max(body_matrix_drift, maxabs(mw1[name] - mw0[name]))
            if type0[name] == "MESH":
                body_world_drift = max(body_world_drift, maxabs(world1[name] - world0[name]))
        if body_matrix_drift > body_tolerance or body_world_drift > body_tolerance:
            fail(
                "non-wheel/body geometry changed: matrix drift %.9g m, world vertex drift %.9g m"
                % (body_matrix_drift, body_world_drift)
            )

        max_vertex_disp_error = 0.0
        max_z_drift = 0.0
        max_local_drift = 0.0
        max_linear_drift = 0.0
        per_wheel_max_vertex_error = {key: 0.0 for key in keys}
        per_wheel_max_z_drift = {key: 0.0 for key in keys}
        disp_sum = {key: np.zeros(3, dtype=np.float64) for key in keys}
        disp_count = {key: 0 for key in keys}
        part_positions = []

        def add_part_record(key, name, role, wb, wa, subset=False, extra=None):
            lo0 = wb.min(axis=0)
            hi0 = wb.max(axis=0)
            lo1 = wa.min(axis=0)
            hi1 = wa.max(axis=0)
            entry = {
                "wheel": key,
                "name": name,
                "role": role,
                "vertices": int(len(wb)),
                "subset_of_merged_mesh": bool(subset),
                "bbox_before_m": [lo0.tolist(), hi0.tolist()],
                "bbox_after_m": [lo1.tolist(), hi1.tolist()],
                "bbox_center_before_m": ((lo0 + hi0) * 0.5).tolist(),
                "bbox_center_after_m": ((lo1 + hi1) * 0.5).tolist(),
                "mean_displacement_m": np.mean(wa - wb, axis=0).tolist(),
                "max_displacement_error_m": float(np.max(np.abs((wa - wb) - np.asarray(delta[key])))),
            }
            if extra:
                entry.update(extra)
            part_positions.append(entry)

        for rec in recs:
            key = rec["key"]
            ob = rec["obj"]
            name = rec["name"]
            n = rec["n"]
            if shape_sig(ob) != rec["sig0"]:
                fail("topology/material-index/material-slot/pass identity changed for %r" % name)
            m_now = np.asarray(ob.matrix_world, dtype=np.float64)
            m_old = rec["mw0"]
            linear_drift = maxabs(m_now[:3, :3] - m_old[:3, :3])
            max_linear_drift = max(max_linear_drift, linear_drift)
            disp = world1[name] - rec["w0"]
            err = maxabs(disp - np.asarray(delta[key], dtype=np.float64)) if n else 0.0
            line = float(np.max(np.abs(disp[:, 2]))) if n else 0.0
            per_wheel_max_vertex_error[key] = max(per_wheel_max_vertex_error[key], err)
            per_wheel_max_z_drift[key] = max(per_wheel_max_z_drift[key], line)
            max_vertex_disp_error = max(max_vertex_disp_error, err)
            max_z_drift = max(max_z_drift, line)
            local_now = local_coords(ob.data)
            if local_now.shape != rec["local0"].shape:
                fail("vertex-count shape changed for %r" % name)
            max_local_drift = max(max_local_drift, maxabs(local_now - rec["local0"]))
            disp_sum[key] += disp.sum(axis=0)
            disp_count[key] += n
            add_part_record(key, name, rec["role"], rec["w0"], world1[name])

        # The shared merged mesh must retain topology/material identity while
        # only its indexed rubber vertices move by their own wheel delta.
        relief_check = None
        if relief_obj is not None:
            rname = relief_obj.name
            if shape_sig(relief_obj) != relief_sig0:
                fail("merged sidewall relief topology/material identity changed")
            max_linear_drift = max(max_linear_drift, maxabs(
                np.asarray(relief_obj.matrix_world, dtype=np.float64)[:3, :3]
                - mw0[rname][:3, :3]
            ))
            w1r = world1[rname]
            for key in keys:
                idx = relief_idx.get(key)
                if idx is None or len(idx) == 0:
                    continue
                disp = w1r[idx] - relief_world0[idx]
                err = maxabs(disp - np.asarray(delta[key], dtype=np.float64))
                line = float(np.max(np.abs(disp[:, 2])))
                per_wheel_max_vertex_error[key] = max(per_wheel_max_vertex_error[key], err)
                per_wheel_max_z_drift[key] = max(per_wheel_max_z_drift[key], line)
                max_vertex_disp_error = max(max_vertex_disp_error, err)
                max_z_drift = max(max_z_drift, line)
                disp_sum[key] += disp.sum(axis=0)
                disp_count[key] += int(len(idx))
                vm = relief_meta["vertex_partition_by_wheel"][key]
                add_part_record(
                    key, rname, "sidewall_relief_vertices",
                    relief_world0[idx], w1r[idx], subset=True,
                    extra={
                        "merged_vertex_index_min": vm["index_min"],
                        "merged_vertex_index_max": vm["index_max"],
                        "merged_vertex_indices_contiguous": vm["contiguous"],
                        "merged_vertex_index_sha256": vm["index_sha256"],
                    },
                )
            relief_check = True

        if any(count <= 0 for count in disp_count.values()):
            fail("no wheel-associated vertices were measured for one or more wheels")

        after_centers = {}
        center_error = {}
        for key in keys:
            mean_disp = disp_sum[key] / float(disp_count[key])
            after_centers[key] = [
                centres[key][i] + float(mean_disp[i]) for i in range(3)
            ]
            center_error[key] = float(max(
                abs(after_centers[key][i] - target[key][i]) for i in range(3)
            ))

        # Independent anchor checks on the translated geometry.
        anchor_after = {}
        for key in keys:
            dc = np.asarray(world1[groups[key]["disc"][0].name])
            dbc = bbox_center(dc)
            d_err = float(max(abs(dbc[0] - target[key][0]), abs(dbc[2] - target[key][2])))
            ac = np.asarray(world1[groups[key]["source_assembly"][0].name])
            abc = bbox_center(ac)
            a_err = float(max(abs(abc[0] - target[key][0]), abs(abc[2] - target[key][2])))
            tc = np.asarray(world1[groups[key]["tyre"][0].name])
            tbc = bbox_center(tc)
            t_err = float(abs(tbc[0] - target[key][0]))
            anchor_after[key] = {
                "disc_bbox_center_xz_after_m": [float(dbc[0]), float(dbc[2])],
                "disc_anchor_error_after_m": d_err,
                "assembly_bbox_center_xz_after_m": [float(abc[0]), float(abc[2])],
                "assembly_anchor_error_after_m": a_err,
                "tyre_bbox_center_x_after_m": float(tbc[0]),
                "tyre_anchor_error_after_m": t_err,
            }
            if d_err > disc_anchor_tolerance:
                fail("%s disc anchor after move is off by %.6g m" % (key, d_err))
            if a_err > assembly_anchor_tolerance:
                fail("%s assembly anchor after move is off by %.6g m" % (key, a_err))
            if t_err > assembly_anchor_tolerance:
                fail("%s tyre x anchor after move is off by %.6g m" % (key, t_err))

        after_wheelbase = (
            0.5 * (after_centers["front_left"][0] + after_centers["front_right"][0])
            - 0.5 * (after_centers["rear_left"][0] + after_centers["rear_right"][0])
        )
        after_track_front = after_centers["front_left"][1] - after_centers["front_right"][1]
        after_track_rear = after_centers["rear_left"][1] - after_centers["rear_right"][1]
        after_axle_mid_x = 0.5 * (
            0.5 * (after_centers["front_left"][0] + after_centers["front_right"][0])
            + 0.5 * (after_centers["rear_left"][0] + after_centers["rear_right"][0])
        )
        after_front_mid_y = 0.5 * (after_centers["front_left"][1] + after_centers["front_right"][1])
        after_rear_mid_y = 0.5 * (after_centers["rear_left"][1] + after_centers["rear_right"][1])

        comp_digest1 = hashlib.sha256(
            json.dumps(compression, sort_keys=True, separators=(",", ":"), allow_nan=False).encode("utf-8")
        ).hexdigest()
        if comp_digest1 != comp_digest0:
            fail("compression evidence dictionary changed during geometry calibration")

        wheelbase_error = abs(after_wheelbase - dims["wheelbase"])
        track_front_error = abs(after_track_front - dims["track_front"])
        track_rear_error = abs(after_track_rear - dims["track_rear"])
        axle_mid_drift = abs(after_axle_mid_x - axle_mid_x0)
        front_track_mid_drift = abs(after_front_mid_y - front_track_mid_y0)
        rear_track_mid_drift = abs(after_rear_mid_y - rear_track_mid_y0)

        if max(per_wheel_max_vertex_error.values()) > move_tolerance:
            fail(
                "a wheel vertex did not get its exact rigid translation (max error %.9g m)"
                % max(per_wheel_max_vertex_error.values())
            )
        if max(center_error.values()) > move_tolerance:
            fail("measured wheel centre differs from its target by %.9g m" % max(center_error.values()))
        if max_z_drift > z_tolerance:
            fail("z moved during xy calibration (max z drift %.9g m)" % max_z_drift)
        if max_linear_drift > 1.0e-5:
            fail("a target transform's rotation/scale changed (max %.9g)" % max_linear_drift)
        if max_local_drift > 1.0e-9:
            fail("local vertex data of a rigid-translated object changed (max %.9g m)" % max_local_drift)
        if max(wheelbase_error, track_front_error, track_rear_error) > move_tolerance:
            fail(
                "measured wheelbase/tracks do not match the request: %.9g/%.9g/%.9g m"
                % (wheelbase_error, track_front_error, track_rear_error)
            )
        if max(axle_mid_drift, front_track_mid_drift, rear_track_mid_drift) > move_tolerance:
            fail("axle/track midpoints were not preserved within tolerance")
    except Exception:
        rollback()
        raise

    # ------------------------------------------------------------------
    # 7. Assemble dest/geometry.json
    # ------------------------------------------------------------------
    included_by_wheel = {key: [] for key in keys}
    for rec in recs:
        included_by_wheel[rec["key"]].append({
            "name": rec["name"],
            "role": rec["role"],
            "vertices": rec["n"],
            "subset_of_merged_mesh": False,
        })
    if relief_obj is not None:
        for key in keys:
            vm = relief_meta["vertex_partition_by_wheel"][key]
            if vm["vertices"]:
                included_by_wheel[key].append({
                    "name": relief_obj.name,
                    "role": "sidewall_relief_vertices",
                    "vertices": vm["vertices"],
                    "subset_of_merged_mesh": True,
                    "index_min": vm["index_min"],
                    "index_max": vm["index_max"],
                    "contiguous": vm["contiguous"],
                })

    wheel_docs = {}
    for key in keys:
        wheel_docs[key] = {
            "label": labels[key],
            "before": vec(centres[key]),
            "target": vec(target[key]),
            "after": vec(after_centers[key]),
            "delta_target_minus_before": vec(delta[key]),
            "measured_mean_displacement": vec(
                (after_centers[key][i] - centres[key][i]) for i in range(3)
            ),
            "included_parts": included_by_wheel[key],
            "object_count": len(included_by_wheel[key]),
            "vertex_count": int(disp_count[key]),
            "unresolved": [],
            "errors": {
                "center_error_m": center_error[key],
                "center_error_mm": center_error[key] * 1000.0,
                "max_vertex_displacement_error_m": per_wheel_max_vertex_error[key],
                "max_vertex_displacement_error_mm": per_wheel_max_vertex_error[key] * 1000.0,
                "max_z_drift_m": per_wheel_max_z_drift[key],
                "disc_anchor_error_before_m": anchor_before[key]["disc_anchor_error_before_m"],
                "disc_anchor_error_after_m": anchor_after[key]["disc_anchor_error_after_m"],
                "assembly_anchor_error_before_m": anchor_before[key]["assembly_anchor_error_before_m"],
                "assembly_anchor_error_after_m": anchor_after[key]["assembly_anchor_error_after_m"],
                "tyre_x_anchor_error_before_m": anchor_before[key]["tyre_anchor_error_before_m"],
                "tyre_x_anchor_error_after_m": anchor_after[key]["tyre_anchor_error_after_m"],
            },
        }

    excluded_pass_collisions = sorted(
        name for name, ob in scene_objs.items()
        if ob.type == "MESH" and int(ob.pass_index) in pass_to_key
        and name not in seen and (relief_obj is None or name != relief_obj.name)
    )

    report = {
        "schema": "prism17.geometry.v1",
        "round": "2026-12-25-prism17",
        "applied": True,
        "units": "metres",
        "entry": "after scene11.py mould scripts, before world=sc.world=",
        "input": {
            "dimensions_path": str(dim_path),
            "dimensions_file_found": bool(dimensions_file_found),
            "dimensions_source": dimension_source,
            "dimensions": {k: float(dims[k]) for k in ("wheelbase", "track_front", "track_rear")},
            "old_center_source": "compression['wheels'][key]['loaded_center_world_m']",
        },
        "basis": {
            "old_wheelbase_m": float(old_wheelbase),
            "requested_wheelbase_m": float(dims["wheelbase"]),
            "old_track_front_m": float(old_track_front),
            "requested_track_front_m": float(dims["track_front"]),
            "old_track_rear_m": float(old_track_rear),
            "requested_track_rear_m": float(dims["track_rear"]),
            "old_front_axle_x_m": float(front_axle_x0),
            "old_rear_axle_x_m": float(rear_axle_x0),
            "new_front_axle_x_m": float(0.5 * (target["front_left"][0] + target["front_right"][0])),
            "new_rear_axle_x_m": float(0.5 * (target["rear_left"][0] + target["rear_right"][0])),
            "axle_midpoint_x_before_m": float(axle_mid_x0),
            "axle_midpoint_x_after_m": float(after_axle_mid_x),
            "front_track_midpoint_y_before_m": float(front_track_mid_y0),
            "front_track_midpoint_y_after_m": float(after_front_mid_y),
            "rear_track_midpoint_y_before_m": float(rear_track_mid_y0),
            "rear_track_midpoint_y_after_m": float(after_rear_mid_y),
            "half_wheelbase_change_x_m": float(half_wb_change),
            "half_track_front_change_y_m": float(half_front_track_change),
            "half_track_rear_change_y_m": float(half_rear_track_change),
            "moved_front_x_by_m": float(half_wb_change),
            "moved_rear_x_by_m": float(-half_wb_change),
            "moved_front_left_y_by_m": float(half_front_track_change),
            "moved_front_right_y_by_m": float(-half_front_track_change),
            "moved_rear_left_y_by_m": float(half_rear_track_change),
            "moved_rear_right_y_by_m": float(-half_rear_track_change),
        },
        "identity": {
            "tyre_meshes_from_compression": {
                key: str(wheel_evidence[key]["tyre_mesh"]) for key in keys
            },
            "source_wheel_assembly_fixed_map": dict(source_assembly),
            "assembly_material_marker_by_wheel": dict(assembly_marker),
            "generated_pass_index_map": {str(v): k for k, v in expected_pass.items()},
            "merged_sidewall_relief": relief_meta,
            "unselected_objects_sharing_wheel_pass_index": excluded_pass_collisions,
            "excluded_pass_index_collision_count": int(len(excluded_pass_collisions)),
        },
        "wheels": wheel_docs,
        "part_positions": part_positions,
        "anchor_confirmation": {
            "before": anchor_before,
            "after": anchor_after,
        },
        "counts_from_compression": rigid_count_evidence,
        "checks": {
            "used_only_identity_evidence": True,
            "positive_old_dimensions": True,
            "targets_reproduce_requested_dimensions": True,
            "targets_preserve_x_axle_midpoint": True,
            "compression_counts_match_association": True,
            "all_expected_roles_present": True,
            "lettering_present_three_per_wheel": bool(lettering_present),
            "merged_relief_vertices_uniquely_separated": bool(relief_obj is not None),
            "object_set_unchanged": True,
            "object_pass_index_unchanged": True,
            "material_pass_index_unchanged": True,
            "target_material_slots_and_polygon_material_indices_unchanged": True,
            "target_topology_unchanged": True,
            "target_local_vertices_unchanged_for_matrix_translated_parts": True,
            "target_transform_linear_parts_unchanged": True,
            "non_wheel_objects_transforms_unchanged": True,
            "non_wheel_world_vertices_unchanged": True,
            "z_unchanged": True,
            "compression_evidence_unchanged": True,
            "disc_bbox_anchor_before": True,
            "disc_bbox_anchor_after": True,
            "assembly_bbox_anchor_before": True,
            "assembly_bbox_anchor_after": True,
            "tyre_bbox_x_anchor_before": True,
            "tyre_bbox_x_anchor_after": True,
            "axle_and_track_midpoints_preserved": True,
        },
        "numeric_errors": {
            "max_center_error_m": float(max(center_error.values())),
            "max_center_error_mm": float(max(center_error.values()) * 1000.0),
            "max_vertex_displacement_error_m": float(max_vertex_disp_error),
            "max_vertex_displacement_error_mm": float(max_vertex_disp_error * 1000.0),
            "max_z_drift_m": float(max_z_drift),
            "max_target_transform_linear_drift": float(max_linear_drift),
            "max_local_vertex_drift_m_for_matrix_translated_parts": float(max_local_drift),
            "max_body_matrix_drift": float(body_matrix_drift),
            "max_body_world_vertex_drift_m": float(body_world_drift),
            "wheelbase_error_after_m": float(wheelbase_error),
            "track_front_error_after_m": float(track_front_error),
            "track_rear_error_after_m": float(track_rear_error),
            "axle_midpoint_x_drift_m": float(axle_mid_drift),
            "track_midpoint_front_drift_m": float(front_track_mid_drift),
            "track_midpoint_rear_drift_m": float(rear_track_mid_drift),
        },
        "unresolved": [],
        "assumptions": [
            "compression['wheels'][key]['loaded_center_world_m'] is the authoritative old centre baseline.",
            "wheelbase is mean front-axle x minus mean rear-axle x; track is left y minus right y; all values are world-space metres.",
            "The old axle midpoint in x and each axle's y midpoint are preserved; front/rear receive +/-(requested-old wheelbase)/2 and left/right receive +/-(requested-old track)/2.",
            "Only a rigid world X/Y translation is applied. Z, contact-load deformation/compression evidence, vertex topology, material slots, polygon material indices, material pass_index, object pass_index and all non-wheel objects are unchanged.",
            "Generated parts are associated by compression evidence names, the fixed source-assembly identity table plus measured material markers, generator pass_index 71-74, and embossed object names. The single merged P1R8 sidewall relief mesh is split by connected components whose radial annulus fits exactly one compression wheel centre; selection never uses nearest-centre heuristics.",
            "If here.parent/dimensions.json is missing, the three values stated in the task are used and the fallback is recorded in input.dimensions_source.",
        ],
        "limitations": [
            "Only the three supplied planar dimensions are calibrated. Camber, toe, scrub radius, steering/suspension kinematics and real vehicle homologation are not modelled.",
            "Wheels move relative to the unchanged body, so wheel-arch/brake clearance changes are intentional and not re-fitted here.",
            "The merged sidewall relief split relies on the observed sidewall.py strip construction. Every connected strip must lie in exactly one radial annulus 0.82R <= rho <= 1.00R; any ambiguity raises before mutation.",
            "The original assembly-to-wheel identity table is inherited from the prior parallax material-slot ray probe (log/caliper-rays.txt) and is checked against side-specific caliper material markers. If upstream replaces those meshes/materials the script raises instead of guessing by position.",
            "No Blender 4.5 run was available in the authoring session; this file was only compile-checked with Python builtin compile. The upstream run must execute it in the injected scene.",
        ],
        "blender_version": ".".join(str(v) for v in bpy.app.version),
        "elapsed_seconds": round(time.monotonic() - started, 3),
    }

    out_path = Path(dest) / "geometry.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=1, allow_nan=False) + "\n", encoding="utf-8")

    # One-shot marker.  This is scene state, not an exec-global.
    sc["prism17_geometry_applied"] = True
    sc["prism17_geometry_summary"] = (
        "wheels=4 wheelbase=%.6f front_track=%.6f rear_track=%.6f "
        "max_center_error_m=%.9g max_vertex_error_m=%.9g"
        % (after_wheelbase, after_track_front, after_track_rear,
           max(center_error.values()), max_vertex_disp_error)
    )

    print(
        "PRISM17-GEOMETRY applied: wheelbase=%.6f front_track=%.6f rear_track=%.6f "
        "max_center_error_m=%.3g max_vertex_error_m=%.3g z_drift_m=%.3g"
        % (after_wheelbase, after_track_front, after_track_rear,
           max(center_error.values()), max_vertex_disp_error, max_z_drift),
        flush=True,
    )
    return report


_prism17_geometry_run(compression, sc, bpy, np, here, dest, Vector, meshes)
del _prism17_geometry_run
