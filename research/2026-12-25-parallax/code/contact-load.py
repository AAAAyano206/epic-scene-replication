"""Parallax static tyre contact load.

Executed after finish.py and before the world is built.  This module only
defines helpers and apply_static_load(); the caller invokes the function once.
All coordinates are world-space metres (wheel axes are world Y).
"""

import math as _parallax_math
import time as _parallax_time

import numpy as _parallax_np


# ----- tunable model constants -------------------------------------------------
_PARALLAX_CLEARANCE_M = 0.0005        # final minimum tyre z above the z=0 ground
_PARALLAX_BULGE_RATIO = 0.32           # max outward sidewall shift = ratio * drop
_PARALLAX_BULGE_TOP_FRACTION = 0.35    # bulge fades out by this fraction of radius
_PARALLAX_Z_TOP_CAP_M = 0.032          # upper edge of the vertical squash band
_PARALLAX_GUARD_MARGIN_M = 0.012       # rim radius -> radial deformation guard
_PARALLAX_GUARD_LIMIT_INSET_M = 0.012  # guard must stay this far inside the tyre
_PARALLAX_RADIAL_FULL_INSET_M = 0.010  # radial bulge ramp ends at r - this
_PARALLAX_RADIAL_MIN_RAMP_M = 0.004
_PARALLAX_Z_GUARD_MARGIN_M = 0.003     # z_top stays this far below protected geometry
_PARALLAX_APPLIED_PROP = "_parallax_static_load_v1"

# Scene constants from the Helios finish.py / parts.py entry point.
_PARALLAX_WHEELS = (
    {"key": "front_left",  "front": True,  "label": "Front L",
     "center": ( 1.1792,  0.816, 0.340), "radius": 0.340},
    {"key": "front_right", "front": True,  "label": "Front R",
     "center": ( 1.1792, -0.816, 0.340), "radius": 0.340},
    {"key": "rear_left",   "front": False, "label": "Rear L",
     "center": (-1.4535,  0.823, 0.357), "radius": 0.357},
    {"key": "rear_right",  "front": False, "label": "Rear R",
     "center": (-1.4535, -0.823, 0.357), "radius": 0.357},
)
_PARALLAX_WHEEL_BY_KEY = {w["key"]: w for w in _PARALLAX_WHEELS}

# Original GLB wheel meshes (children of VehicleRig).
_PARALLAX_ORIGINAL_TYRES = frozenset(
    ("Object_255001", "Object_257", "Object_259001", "Object_261")
)
_PARALLAX_ORIGINAL_WHEEL_ASSEMBLIES = frozenset(
    ("Object_183", "Object_185", "Object_255", "Object_257002")
)

# Program-generated, world-space wheel parts are recognisable by these labels.
_PARALLAX_LABEL_PREFIX = (
    ("Front L ", "front_left"),
    ("Front R ", "front_right"),
    ("Rear L ", "rear_left"),
    ("Rear R ", "rear_right"),
)

_PARALLAX_ASSUMPTIONS = (
    "Wheel centres and radii are the Helios finish.py constants: front (1.1792, +-0.816, 0.340) r=0.340; rear (-1.4535, +-0.823, 0.357) r=0.357; axes are world Y.",
    "The supplied front/rear drops are prescribed static axle loads (metres), not a contact-force solve. No inflation, elasticity or mass model is used.",
    "Rigid vehicle rig/body children drop by mean(front_drop, rear_drop). Original wheel assemblies are rig children and receive only the extra (mean-drop) world-Z translation; program-generated world-space wheel parts receive the full axle drop. Each part is moved once.",
    "Protected tyre vertices inside the rim guard (computed from the actual rigid wheel geometry) are left exactly at their wheel-centre-translated position; rim, brake and hub meshes are never vertex-deformed or scaled.",
    "The vertical squash maps z<=0 to 0.5 mm clearance, then blends with a C1 cubic Hermite band to identity at z_top. The radial guard and z_top are placed below rigid/protected geometry.",
    "Sidewall bulge is a smooth lateral y scaling of the lower tyre sidewall only (zero at the rim guard and fading out by 0.35*radius above ground). It conserves neither volume nor sidewall thickness and is not calibrated against measured tyre data.",
    "Geometry checks below are based on vertices of the deformed meshes, plus an evaluated (modifier-applied) minimum-z check. No render/visual check or real Blender 4.5 execution was available while authoring this file.",
)


# ----- pure math helpers (no bpy) ----------------------------------------------
def _parallax_smooth01_array(value):
    p = _parallax_np.clip(_parallax_np.asarray(value, dtype=float), 0.0, 1.0)
    return p * p * (3.0 - 2.0 * p)


def _parallax_smooth01_scalar(value):
    p = min(1.0, max(0.0, float(value)))
    return p * p * (3.0 - 2.0 * p)


def _parallax_squeeze_z_array(z, clearance, z_top):
    """C1 vertical squash: z<=0 -> clearance, z>=z_top -> z, monotone between."""
    z = _parallax_np.asarray(z, dtype=float)
    t = _parallax_np.clip(z / z_top, 0.0, 1.0)
    ramp = (clearance
            + (z_top - clearance) * (3.0 * t * t - 2.0 * t * t * t)
            + z_top * (t * t * t - t * t))
    return _parallax_np.where(z <= 0.0, clearance,
                              _parallax_np.where(z >= z_top, z, ramp))


def _parallax_squeeze_z_scalar(z, clearance, z_top):
    z = float(z)
    if z <= 0.0:
        return float(clearance)
    if z >= z_top:
        return z
    t = z / z_top
    return float(clearance + (z_top - clearance) * (3.0 * t * t - 2.0 * t * t * t)
                 + z_top * (t * t * t - t * t))


def _parallax_deform_points(points, center_xy, loaded_center_z, drop,
                            half_width, guard_radius, full_radius, z_top,
                            clearance=_PARALLAX_CLEARANCE_M,
                            bulge_ratio=_PARALLAX_BULGE_RATIO,
                            bulge_top=None):
    """Return deformed world points and their pre-deform radial distance.

    ``points`` are already at the loaded wheel centre (the axle has been moved
    down by ``drop``).  Only rubber vertices are passed in; rim geometry is kept
    out by the caller and by the radial guard.
    """
    p = _parallax_np.asarray(points, dtype=float).copy()
    cx, cy = float(center_xy[0]), float(center_xy[1])
    dz = p[:, 2] - float(loaded_center_z)
    rho = _parallax_np.hypot(p[:, 0] - cx, dz)

    z_new = _parallax_squeeze_z_array(p[:, 2], float(clearance), float(z_top))
    # Bulge only the lower sidewall, fading smoothly to zero at bulge_top.
    if bulge_top is None:
        bulge_top = z_top
    w_low = 1.0 - _parallax_smooth01_array(p[:, 2] / float(bulge_top))
    w_rad = _parallax_smooth01_array(
        (rho - float(guard_radius)) / float(full_radius - guard_radius)
    )
    factor = 1.0 + (float(bulge_ratio) * float(drop) / float(half_width)) * w_low * w_rad
    out = p.copy()
    out[:, 1] = cy + (p[:, 1] - cy) * factor
    out[:, 2] = z_new
    return out, rho


def _parallax_nearest_wheel(point, wheels):
    best_key = None
    best_d2 = None
    px, py, pz = float(point[0]), float(point[1]), float(point[2])
    for w in wheels:
        cx, cy, cz = w["center"]
        d2 = (px - cx) ** 2 + (py - cy) ** 2 + (pz - cz) ** 2
        if best_d2 is None or d2 < best_d2:
            best_d2 = d2
            best_key = w["key"]
    return best_key


def _parallax_label_wheel(name):
    for prefix, key in _PARALLAX_LABEL_PREFIX:
        if name.startswith(prefix):
            return key
    return None


# ----- Blender data helpers ----------------------------------------------------
def _parallax_local_points(obj):
    mesh = obj.data
    count = len(mesh.vertices)
    buf = _parallax_np.empty(count * 3, dtype=_parallax_np.float32)
    mesh.vertices.foreach_get("co", buf)
    return _parallax_np.asarray(buf.reshape(count, 3), dtype=float)


def _parallax_world_points(obj):
    local = _parallax_local_points(obj)
    matrix = _parallax_np.asarray(obj.matrix_world, dtype=float)
    return local @ matrix[:3, :3].T + matrix[:3, 3]


def _parallax_bbox_center(obj):
    pts = _parallax_world_points(obj)
    lo = pts.min(axis=0)
    hi = pts.max(axis=0)
    return (lo + hi) * 0.5


def _parallax_world_centroid(obj):
    pts = _parallax_world_points(obj)
    return pts.mean(axis=0)


def _parallax_translate_world_z(obj, delta):
    matrix = obj.matrix_world.copy()
    matrix.translation.z += float(delta)
    obj.matrix_world = matrix


def _parallax_f(value, digits=9):
    return round(float(value), int(digits))


# ----- public entry point ------------------------------------------------------
def apply_static_load(front_drop, rear_drop):
    """Apply one static load state to the current Helios-v2 Blender scene.

    Call once after finish.py has run and before the world/ground exists.
    Returns a fully JSON-serialisable per-wheel geometry evidence dictionary.
    """
    import bpy

    started = _parallax_time.monotonic()
    front_drop = float(front_drop)
    rear_drop = float(rear_drop)
    if not (_parallax_math.isfinite(front_drop) and _parallax_math.isfinite(rear_drop)):
        raise ValueError("front_drop and rear_drop must be finite metres")
    if front_drop <= 0.0 or rear_drop <= 0.0:
        raise ValueError("front_drop and rear_drop must both be positive metres")

    scene = sc
    if bool(scene.get(_PARALLAX_APPLIED_PROP, False)):
        raise RuntimeError("apply_static_load was already applied to this Blender scene")
    vehicle_rig = rig
    clear = float(_PARALLAX_CLEARANCE_M)

    wheels = []
    for spec in _PARALLAX_WHEELS:
        w = dict(spec)
        w["drop"] = front_drop if spec["front"] else rear_drop
        w["loaded_center_z"] = w["center"][2] - w["drop"]
        wheels.append(w)
    drops = {w["key"]: w["drop"] for w in wheels}
    mean_drop = 0.5 * (front_drop + rear_drop)
    all_keys = [w["key"] for w in wheels]

    def fetch(name):
        obj = bpy.data.objects.get(name)
        if obj is None or obj.type != "MESH":
            raise RuntimeError("expected original wheel mesh %r was not found" % name)
        return obj

    rig_pointer = vehicle_rig.as_pointer()

    def parent_is_rig(obj):
        return obj.parent is not None and obj.parent.as_pointer() == rig_pointer

    # Assign original GLB wheel objects to the nearest of the four wheel centres.
    original_tyres = {}
    for name in sorted(_PARALLAX_ORIGINAL_TYRES):
        obj = fetch(name)
        if not parent_is_rig(obj):
            raise RuntimeError("original tyre %s is not a direct VehicleRig child" % name)
        key = _parallax_nearest_wheel(_parallax_bbox_center(obj), wheels)
        if key in original_tyres:
            raise RuntimeError("two original tyre meshes resolved to %s" % key)
        original_tyres[key] = obj
    original_rigid = {k: [] for k in all_keys}
    for name in sorted(_PARALLAX_ORIGINAL_WHEEL_ASSEMBLIES):
        obj = fetch(name)
        if not parent_is_rig(obj):
            raise RuntimeError("original wheel assembly %s is not a direct VehicleRig child" % name)
        key = _parallax_nearest_wheel(_parallax_bbox_center(obj), wheels)
        original_rigid[key].append(obj)
    if any(k not in original_tyres for k in all_keys):
        raise RuntimeError("could not assign one original tyre mesh to every wheel")

    # All program-generated parts are world-space objects (not rig children).
    generated = [o for o in scene.objects
                 if o.type == "MESH" and not parent_is_rig(o)]
    shoulders = {k: [] for k in all_keys}
    beads = {k: [] for k in all_keys}
    generated_rigid = {k: [] for k in all_keys}
    world_body = []
    for obj in generated:
        if obj.parent is not None:
            raise RuntimeError("unexpected parent on generated world part %s" % obj.name)
        name = obj.name
        if name.startswith("Tyre shoulder blocks"):
            key = _parallax_nearest_wheel(_parallax_world_centroid(obj), wheels)
            shoulders[key].append(obj)
        elif "sidewall bead" in name:
            key = _parallax_label_wheel(name)
            if key is None:
                key = _parallax_nearest_wheel(_parallax_world_centroid(obj), wheels)
            beads[key].append(obj)
        elif name.startswith("Center shield"):
            key = _parallax_nearest_wheel(_parallax_world_centroid(obj), wheels)
            generated_rigid[key].append(obj)
        else:
            key = _parallax_label_wheel(name)
            if key is not None:
                generated_rigid[key].append(obj)
            else:
                world_body.append(obj)
    for key in all_keys:
        if not shoulders[key]:
            raise RuntimeError("no 'Tyre shoulder blocks' mesh found for %s" % key)
        if not beads[key]:
            raise RuntimeError("no 'sidewall bead' mesh found for %s" % key)

    deform_generated = {k: shoulders[k] + beads[k] for k in all_keys}
    deform_all = {k: [original_tyres[k]] + deform_generated[k] for k in all_keys}
    rigid_all = {k: original_rigid[k] + generated_rigid[k] for k in all_keys}

    # Snapshot rigid wheel geometry / linear transforms, and compute guard radii.
    rigid_local_before = {}
    rigid_linear_before = {}
    for key in all_keys:
        for obj in rigid_all[key]:
            rigid_local_before[obj.name] = (obj, _parallax_local_points(obj).copy())
            rigid_linear_before[obj.name] = _parallax_np.asarray(
                obj.matrix_world, dtype=float
            )[:3, :3].copy()
    rigid_linear_before["__rig__"] = _parallax_np.asarray(
        vehicle_rig.matrix_world, dtype=float
    )[:3, :3].copy()

    for w in wheels:
        key = w["key"]
        cx, cy, cz = w["center"]
        radial_max = 0.0
        rigid_rest_min = float("inf")
        rigid_vertex_count = 0
        for obj in rigid_all[key]:
            pts = _parallax_world_points(obj)
            if len(pts):
                radius = _parallax_np.hypot(pts[:, 0] - cx, pts[:, 2] - cz)
                radial_max = max(radial_max, float(radius.max()))
                rigid_rest_min = min(rigid_rest_min, float(pts[:, 2].min()))
                rigid_vertex_count += int(len(pts))
        if not _parallax_math.isfinite(rigid_rest_min) or radial_max <= 0.0:
            raise RuntimeError("no rigid wheel geometry found for %s" % key)
        guard = min(radial_max + _PARALLAX_GUARD_MARGIN_M,
                    w["radius"] - _PARALLAX_GUARD_LIMIT_INSET_M)
        full = max(guard + _PARALLAX_RADIAL_MIN_RAMP_M,
                   w["radius"] - _PARALLAX_RADIAL_FULL_INSET_M)
        if not (0.0 < guard < full < w["radius"]):
            raise RuntimeError("invalid radial deformation band for %s" % key)
        # Rigid geometry must stay above ground after the axle drop.
        if rigid_rest_min - w["drop"] <= clear + _PARALLAX_Z_GUARD_MARGIN_M:
            raise ValueError(
                "%s drop %.6f m would put the rigid rim too close to or below the ground"
                % (key, w["drop"])
            )
        w["rim_max_radius"] = radial_max
        w["guard_radius"] = guard
        w["full_radius"] = full
        w["rigid_rest_min_z"] = rigid_rest_min
        w["rigid_vertex_count"] = rigid_vertex_count

    # --- move the hierarchy exactly once --------------------------------------
    vehicle_rig.location.z -= mean_drop
    bpy.context.view_layer.update()

    # Original rig children: rig already applied -mean; add (mean - axle drop).
    for w in wheels:
        extra = mean_drop - w["drop"]
        if abs(extra) > 1e-15:
            for obj in [original_tyres[w["key"]]] + original_rigid[w["key"]]:
                _parallax_translate_world_z(obj, extra)

    # World-generated wheel parts do not inherit rig motion: apply full axle drop.
    for key in all_keys:
        for obj in generated_rigid[key] + deform_generated[key]:
            _parallax_translate_world_z(obj, drops[key])
    # World-generated non-wheel parts (exhaust collectors etc.) follow the body.
    for obj in world_body:
        _parallax_translate_world_z(obj, mean_drop)

    # Unshare any deformed mesh datablock before per-vertex edits.
    for key in all_keys:
        for obj in deform_all[key]:
            if obj.data.users > 1:
                obj.data = obj.data.copy()
    bpy.context.view_layer.update()

    # --- deform tyres, shoulder blocks and sidewall beads ---------------------
    after_by_key = {}
    before_by_key = {}
    params_by_key = {}
    obj_points_by_key = {}

    for w in wheels:
        key = w["key"]
        cx, cy, cz = w["center"]
        objs = deform_all[key]
        arrays = []
        for obj in objs:
            arrays.append(_parallax_world_points(obj).copy())
        before = _parallax_np.vstack(arrays)
        before_by_key[key] = before
        obj_points_by_key[key] = arrays

        half_width = float(_parallax_np.abs(before[:, 1] - cy).max())
        if half_width <= 0.0:
            raise RuntimeError("zero tyre half-width for %s" % key)
        rho = _parallax_np.hypot(before[:, 0] - cx, before[:, 2] - w["loaded_center_z"])
        protected = rho <= w["guard_radius"]
        protected_min_z = (float(before[protected, 2].min())
                           if bool(_parallax_np.any(protected)) else float("inf"))

        rigid_loaded_min = float("inf")
        for obj in rigid_all[key]:
            pts = _parallax_world_points(obj)
            if len(pts):
                rigid_loaded_min = min(rigid_loaded_min, float(pts[:, 2].min()))

        # Keep the whole vertical band below every guard-protected and rigid vertex.
        z_top = min(float(_PARALLAX_Z_TOP_CAP_M),
                    protected_min_z - _PARALLAX_Z_GUARD_MARGIN_M,
                    rigid_loaded_min - _PARALLAX_Z_GUARD_MARGIN_M)
        if z_top <= clear + 0.002:
            raise RuntimeError("no room for a vertical squash band at %s" % key)
        w["half_width"] = half_width
        w["z_top"] = float(z_top)
        w["bulge_top"] = max(float(z_top), float(_PARALLAX_BULGE_TOP_FRACTION) * w["radius"])
        w["protected_vertex_count"] = int(protected.sum())
        w["rigid_loaded_min_z"] = rigid_loaded_min
        params_by_key[key] = {
            "half_width": half_width, "z_top": float(z_top), "bulge_top": w["bulge_top"],
            "protected": protected, "protected_min_z": protected_min_z,
        }

        out, _ = _parallax_deform_points(
            before, (cx, cy), w["loaded_center_z"], w["drop"], half_width,
            w["guard_radius"], w["full_radius"], float(z_top), clear,
            _PARALLAX_BULGE_RATIO, w["bulge_top"],
        )
        after_by_key[key] = out

        offset = 0
        for obj, old_arr in zip(objs, arrays):
            n = int(len(old_arr))
            new_arr = out[offset:offset + n]
            offset += n
            matrix = _parallax_np.asarray(obj.matrix_world, dtype=float)
            inv_linear = _parallax_np.linalg.inv(matrix[:3, :3])
            local_new = (new_arr - matrix[:3, 3]) @ inv_linear.T
            mesh = obj.data
            mesh.vertices.foreach_set("co", _parallax_np.asarray(local_new, dtype=_parallax_np.float32).ravel())
            mesh.update()
        if offset != len(out):
            raise RuntimeError("vertex slice mismatch for %s" % key)

    bpy.context.view_layer.update()

    # --- evidence --------------------------------------------------------------
    wheel_evidence = {}
    total_contact = 0
    global_min_after = float("inf")
    global_min_before = float("inf")
    max_protected_disp = 0.0
    min_rigid_loaded = float("inf")

    for w in wheels:
        key = w["key"]
        cx, cy, cz = w["center"]
        before = before_by_key[key]
        after = after_by_key[key]
        p = params_by_key[key]
        half_width = p["half_width"]

        contact = after[:, 2] <= clear + 1e-6
        contact_count = int(contact.sum())
        if contact_count:
            cxmin = float(after[contact, 0].min()); cxmax = float(after[contact, 0].max())
            cymin = float(after[contact, 1].min()); cymax = float(after[contact, 1].max())
            extent_x = cxmax - cxmin
            extent_y = cymax - cymin
            center_x = 0.5 * (cxmin + cxmax)
        else:
            extent_x = extent_y = center_x = 0.0

        protected = p["protected"]
        protected_disp = (float(_parallax_np.abs(after[protected] - before[protected]).max())
                          if bool(_parallax_np.any(protected)) else 0.0)

        max_half_before = float(_parallax_np.abs(before[:, 1] - cy).max())
        max_half_after = float(_parallax_np.abs(after[:, 1] - cy).max())
        bulge_max = float((_parallax_np.abs(after[:, 1] - cy)
                           - _parallax_np.abs(before[:, 1] - cy)).max())

        min_after = float(after[:, 2].min())
        min_before = float(before[:, 2].min())
        total_contact += contact_count
        global_min_after = min(global_min_after, min_after)
        global_min_before = min(global_min_before, min_before)
        max_protected_disp = max(max_protected_disp, protected_disp)
        min_rigid_loaded = min(min_rigid_loaded, w["rigid_loaded_min_z"])

        wheel_evidence[key] = {
            "label": w["label"],
            "rest_center_world_m": [float(cx), float(cy), float(cz)],
            "loaded_center_world_m": [_parallax_f(cx), _parallax_f(cy), _parallax_f(w["loaded_center_z"])],
            "drop_m": _parallax_f(w["drop"]),
            "tyre_radius_m": _parallax_f(w["radius"]),
            "tyre_mesh": original_tyres[key].name,
            "shoulder_block_objects": [str(o.name) for o in shoulders[key]],
            "sidewall_bead_objects": [str(o.name) for o in beads[key]],
            "deform_vertex_count": int(len(after)),
            "deform_min_z_before_deform_m": _parallax_f(min_before),
            "deform_min_z_after_m": _parallax_f(min_after),
            "vertices_below_ground_after": int((after[:, 2] < 0.0).sum()),
            "contact_vertex_count": contact_count,
            "contact_patch_extent_x_m": _parallax_f(extent_x),
            "contact_patch_extent_y_m": _parallax_f(extent_y),
            "contact_patch_center_x_m": _parallax_f(center_x),
            "max_half_width_before_m": _parallax_f(max_half_before),
            "max_half_width_after_m": _parallax_f(max_half_after),
            "max_lateral_bulge_increase_m": _parallax_f(bulge_max),
            "rim_max_radius_m": _parallax_f(w["rim_max_radius"]),
            "rim_guard_radius_m": _parallax_f(w["guard_radius"]),
            "radial_ramp_outer_radius_m": _parallax_f(w["full_radius"]),
            "vertical_squash_top_z_m": _parallax_f(w["z_top"]),
            "sidewall_bulge_top_z_m": _parallax_f(w["bulge_top"]),
            "protected_vertex_count": int(w["protected_vertex_count"]),
            "protected_min_z_loaded_m": (
                _parallax_f(p["protected_min_z"])
                if _parallax_math.isfinite(p["protected_min_z"]) else None
            ),
            "protected_max_displacement_from_rigid_translation_m": _parallax_f(protected_disp),
            "rigid_object_count": int(len(rigid_all[key])),
            "rigid_vertex_count": int(w["rigid_vertex_count"]),
            "rigid_rest_min_z_m": _parallax_f(w["rigid_rest_min_z"]),
            "rigid_loaded_min_z_m": _parallax_f(w["rigid_loaded_min_z"]),
        }

    # Rigid-data and linear-transform checks.
    rigid_vertex_data_unchanged = True
    for name, (obj, local_before) in rigid_local_before.items():
        if len(obj.data.vertices) != len(local_before):
            rigid_vertex_data_unchanged = False
            break
        local_after = _parallax_local_points(obj)
        if not _parallax_np.array_equal(local_before, local_after):
            rigid_vertex_data_unchanged = False
            break
    rigid_linear_deviation = 0.0
    rig_linear_deviation = 0.0
    for name, before_linear in rigid_linear_before.items():
        obj = vehicle_rig if name == "__rig__" else bpy.data.objects.get(name)
        if obj is None:
            rigid_linear_deviation = float("inf")
            break
        linear_after = _parallax_np.asarray(obj.matrix_world, dtype=float)[:3, :3]
        deviation = float(_parallax_np.abs(linear_after - before_linear).max())
        if name == "__rig__":
            rig_linear_deviation = deviation
        else:
            rigid_linear_deviation = max(rigid_linear_deviation, deviation)

    # Evaluated (modifier-applied) minimum z: SUBSURF limit surfaces stay in the
    # convex hull of control points, so this should not go below the clearance.
    depsgraph = bpy.context.evaluated_depsgraph_get()
    depsgraph.update()
    evaluated_min_z = float("inf")
    evaluated_vertex_count = 0
    for key in all_keys:
        for obj in deform_all[key]:
            evaluated_obj = obj.evaluated_get(depsgraph)
            evaluated_mesh = evaluated_obj.to_mesh()
            try:
                n = len(evaluated_mesh.vertices)
                if n:
                    buf = _parallax_np.empty(n * 3, dtype=_parallax_np.float32)
                    evaluated_mesh.vertices.foreach_get("co", buf)
                    local = _parallax_np.asarray(buf.reshape(n, 3), dtype=float)
                    matrix = _parallax_np.asarray(evaluated_obj.matrix_world, dtype=float)
                    z = local @ matrix[2, :3] + matrix[2, 3]
                    evaluated_min_z = min(evaluated_min_z, float(z.min()))
                    evaluated_vertex_count += int(n)
            finally:
                evaluated_obj.to_mesh_clear()

    checks = {
        "min_deform_z_after_m": _parallax_f(global_min_after),
        "min_deform_z_before_deform_m": _parallax_f(global_min_before),
        "min_deform_z_at_or_above_clearance": bool(global_min_after >= clear - 1e-7),
        "no_deform_vertex_below_ground": bool(global_min_after >= 0.0),
        "all_contact_vertex_counts_positive": bool(all(
            wheel_evidence[k]["contact_vertex_count"] > 0 for k in all_keys)),
        "max_protected_displacement_m": _parallax_f(max_protected_disp),
        "protected_vertices_rigid": bool(max_protected_disp <= 1e-8),
        "min_rigid_wheel_z_loaded_m": _parallax_f(min_rigid_loaded),
        "rigid_wheels_above_ground": bool(min_rigid_loaded > 0.0),
        "rigid_vertex_data_unchanged": bool(rigid_vertex_data_unchanged),
        "rigid_linear_transform_max_deviation": _parallax_f(rigid_linear_deviation),
        "rigid_wheels_translation_only": bool(rigid_linear_deviation <= 1e-6),
        "rig_body_translation_only": bool(rig_linear_deviation <= 1e-6),
        "evaluated_min_z_after_m": _parallax_f(evaluated_min_z),
        "evaluated_vertices_checked": int(evaluated_vertex_count),
        "evaluated_min_z_at_or_above_clearance": bool(evaluated_min_z >= clear - 1e-6),
    }

    hierarchy = {
        "rig_drop_z_m": _parallax_f(mean_drop),
        "original_wheel_extra_world_z_m": {
            k: _parallax_f(mean_drop - drops[k]) for k in all_keys
        },
        "world_generated_wheel_drop_z_m": {k: _parallax_f(drops[k]) for k in all_keys},
        "world_generated_body_drop_z_m": _parallax_f(mean_drop),
        "world_generated_body_objects": [str(o.name) for o in world_body],
        "rig_linear_transform_max_deviation": _parallax_f(rig_linear_deviation),
    }

    evidence = {
        "schema": "parallax.contact-load.v1",
        "applied": True,
        "units": "metres",
        "entry": "after finish.py, before world creation; same exec globals",
        "parameters": {
            "front_drop": _parallax_f(front_drop),
            "rear_drop": _parallax_f(rear_drop),
            "body_drop_mean": _parallax_f(mean_drop),
        },
        "model": {
            "clearance_m": clear,
            "bulge_ratio_of_drop": _PARALLAX_BULGE_RATIO,
            "bulge_top_fraction_of_radius": _PARALLAX_BULGE_TOP_FRACTION,
            "z_top_cap_m": _PARALLAX_Z_TOP_CAP_M,
            "guard_margin_m": _PARALLAX_GUARD_MARGIN_M,
            "radial_full_inset_m": _PARALLAX_RADIAL_FULL_INSET_M,
            "z_guard_margin_m": _PARALLAX_Z_GUARD_MARGIN_M,
            "vertical_map": "z<=0 -> clearance; 0<z<z_top -> C1 cubic Hermite; z>=z_top -> z",
            "lateral_map": "y' = cy + (y-cy)*(1 + ratio*drop/half_width*w_low*w_radial); w_low fades from 1 at z<=0 to 0 at 0.35*radius; only rho>rim_guard",
        },
        "assumptions": list(_PARALLAX_ASSUMPTIONS),
        "hierarchy": hierarchy,
        "wheels": wheel_evidence,
        "checks": checks,
        "totals": {
            "deform_vertex_count": int(sum(wheel_evidence[k]["deform_vertex_count"] for k in all_keys)),
            "contact_vertex_count": int(total_contact),
            "rigid_wheel_vertex_count": int(sum(wheel_evidence[k]["rigid_vertex_count"] for k in all_keys)),
        },
        "blender_version": ".".join(str(v) for v in bpy.app.version),
        "elapsed_seconds_in_apply": round(_parallax_time.monotonic() - started, 3),
    }

    # JSON round-trip with NaN/Inf forbidden (no numpy scalars leak into evidence).
    import json as _parallax_json
    _parallax_json.dumps(evidence, allow_nan=False)
    scene[_PARALLAX_APPLIED_PROP] = True
    return evidence
