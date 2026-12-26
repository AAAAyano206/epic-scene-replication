"""Volume-compensating sidewall swell for the measured CCSA wheel union.

The CCSA casing solver compresses the two scanned tyre shells onto the road.
That projection removes a small amount of enclosed volume.  This module adds
the smallest physically plausible response that a mesh-only model can carry:
a smooth, purely lateral sidewall bulge, driven independently by each wheel's
own measured compression.  The bulge is solved so that the capped mesh volume
returns to the free-state value when ``gain == 1``.

What is held exactly (bit-for-bit) by construction:

* every vertex height (and, as a side effect, every X coordinate);
* all vertices of the road-contact set, the rim set and the open bead-boundary
  loops (so contact xyz, rim xyz and the cap topology are unchanged);
* every vertex outside the wheel regions named by the loaded wheel log;
* the wheel-centre datum from the log (it is only read, never rewritten).

The model is deliberately approximate.  It is not a membrane, pressure,
contact or viscoelastic solve: it distributes a lateral shoulder bulge around
the loaded contact azimuth until a capped signed-volume proxy matches the
per-wheel rest-to-loaded deficit.  See ``LIMITATIONS`` and the returned report
for the full list of assumptions.
"""

from __future__ import annotations

import math

import numpy as np

__all__ = ["swell", "MODEL", "LIMITATIONS"]

MODEL = "ccsa-volume-swell-v1"

# Small numerical guards.  All distances are in metres, angles in radians.
CONTACT_EPS = 1e-9
RIM_EPS = 1e-9
DEFAULT_RIM_RADIUS = 0.217

# Shape of the lateral bulge.  These are model choices, not fitted constants.
LATERAL_POWER = 2.0
ANGULAR_SIGMA_FACTOR = 2.5
ANGULAR_SIGMA_MIN = 0.25
ANGULAR_SIGMA_MAX = 0.75
HEIGHT_GATE_FRACTION = 0.25
HEIGHT_GATE_MIN = 1e-4
RIM_TAPER_FRACTION = 0.45

LIMITATIONS = [
    "Geometric proxy only: no tyre pressure, carcass membrane, friction, "
    "temperature or viscoelastic solve is introduced.",
    "Volume is a signed tetrahedral volume of the two scanned shells closed "
    "with centroid fans across their open bead-boundary loops, not a "
    "watertight material volume.",
    "Only the lateral (Y) coordinate of eligible vertices changes; X and Z "
    "stay exactly loaded.  The contact patch size and wheel silhouette in "
    "the XZ plane are therefore intentionally unchanged.",
    "The bulge is a smooth axisymmetric-in-tilt Gaussian band around the "
    "contact azimuth, tapered to zero at the contact, rim and bead boundary; "
    "sidewall wrinkles and local tread-groove distortion are not modelled.",
    "Amplitude is solved independently per wheel from that wheel's own "
    "rest/loaded capped-volume deficit.  No load transfer or suspension "
    "coupling between wheels is included.",
    "gain scales the recovered fraction of the per-wheel proxy deficit.  "
    "gain != 1 does not conserve the proxy volume; very large gains leave "
    "the small-bulge regime and may be rejected.",
    "The input must be a matched rest/loaded pair with identical topology "
    "and wheel records describing the loaded array; rest is not re-solved.",
]


def _part_lookup(parts):
    """Return an id -> part record mapping from ``stats['areas']``."""
    if isinstance(parts, dict) and "areas" in parts:
        parts = parts["areas"]
    lookup = {}
    for part in parts:
        lookup[int(part["id"])] = part
    return lookup


def _wheel_faces(wheel, lookup, faces, n_vertices):
    """Collect the union faces and sorted vertex ids of one wheel."""
    region_ids = wheel.get("region_ids")
    if region_ids is None:
        # Compatibility with the former wheel log, whose sidewall part id is
        # followed by the crown part id.
        base = int(wheel["id"])
        region_ids = (base, base + 1)
    region_ids = [int(pid) for pid in region_ids]

    blocks = []
    for pid in region_ids:
        part = lookup.get(pid)
        if part is None:
            raise ValueError(
                "wheel %r references part %d, which is not in parts" %
                (wheel.get("id"), pid))
        start = int(part["start"])
        count = int(part["faces"])
        if count > 0:
            blocks.append(np.asarray(faces[start:start + count], dtype=np.int64))
    if not blocks:
        raise ValueError("wheel %r has no non-empty face blocks" %
                         (wheel.get("id"),))
    wheel_faces = np.concatenate(blocks, axis=0)
    ids = np.unique(wheel_faces)
    if ids.size == 0:
        raise ValueError("wheel %r has no vertices" % (wheel.get("id"),))
    if ids[0] < 0 or ids[-1] >= n_vertices:
        raise ValueError("wheel faces contain out-of-range vertex ids")
    return region_ids, wheel_faces, ids


def _capped_topology(local_faces, n_vertices):
    """Close every open boundary loop with a one-centroid triangle fan.

    Returns ``(extended_faces, boundary_vertex_ids, loops)``.  Triangle
    orientation follows the original face winding: a boundary edge a->b is
    closed by the cap triangle (b, a, centroid).
    """
    tri = np.asarray(local_faces, dtype=np.int64)
    edges = np.concatenate(
        (tri[:, [0, 1]], tri[:, [1, 2]], tri[:, [2, 0]]), axis=0)
    undirected = np.sort(edges, axis=1)
    _, inverse, counts = np.unique(
        undirected, axis=0, return_inverse=True, return_counts=True)
    boundary = edges[counts[inverse] == 1]
    if boundary.size == 0:
        return tri.copy(), np.empty(0, dtype=np.int64), []

    successor = {}
    for edge in boundary:
        a = int(edge[0])
        if a in successor:
            raise ValueError(
                "non-manifold open boundary: vertex %d has two outgoing "
                "boundary edges" % a)
        successor[a] = int(edge[1])

    loops = []
    limit = len(boundary) + 1
    while successor:
        start = next(iter(successor))
        current = start
        loop = []
        while True:
            if current not in successor:
                raise ValueError("open boundary chain does not close")
            nxt = successor.pop(current)
            loop.append(current)
            current = nxt
            if current == start:
                break
            if len(loop) > limit:
                raise ValueError("boundary loop walk did not terminate")
        loops.append(np.asarray(loop, dtype=np.int64))

    cap_blocks = []
    next_id = int(n_vertices)
    for loop in loops:
        centroid = np.full(len(loop), next_id, dtype=np.int64)
        cap_blocks.append(np.column_stack((np.roll(loop, -1), loop, centroid)))
        next_id += 1
    extended = tri if not cap_blocks else np.concatenate(
        [tri] + cap_blocks, axis=0)
    return extended, np.unique(boundary.reshape(-1)), loops


def _cap_centroids(points, loops):
    """One mean-point per open boundary loop, in loop order."""
    if not loops:
        return np.empty((0, 3), dtype=np.float64)
    return np.asarray([points[loop].mean(axis=0) for loop in loops],
                      dtype=np.float64)


def _closed_volume(points, extra, extended_faces, anchor):
    """Signed volume of the capped mesh, anchored for cancellation control."""
    shifted = np.concatenate((points, extra), axis=0) - anchor
    a = shifted[extended_faces[:, 0]]
    b = shifted[extended_faces[:, 1]]
    c = shifted[extended_faces[:, 2]]
    return float(np.einsum("ij,ij->i", a, np.cross(b, c)).sum() / 6.0)


def _smoothstep(x):
    t = np.clip(x, 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def _solve_amplitude(volume_at, v_loaded, target, half_width, wheel_id):
    """Bisect the lateral amplitude that reaches the capped-volume target."""
    span = target - v_loaded
    if span <= 0.0:
        return 0.0, 0

    probe = 1e-4
    v_probe = volume_at(probe)
    if not np.isfinite(v_probe) or v_probe <= v_loaded:
        raise ValueError(
            "wheel %r: the lateral bulge does not increase the capped volume "
            "proxy" % (wheel_id,))
    slope = (v_probe - v_loaded) / probe
    high = 1.25 * span / slope
    if not np.isfinite(high) or high <= 0.0:
        raise ValueError(
            "wheel %r: invalid lateral amplitude bracket" % (wheel_id,))
    if high > half_width:
        raise ValueError(
            "wheel %r: requested gain needs a bulge wider than the tyre; "
            "refusing the small-bulge approximation" % (wheel_id,))
    v_high = volume_at(high)
    for _ in range(48):
        if v_high >= target:
            break
        high *= 2.0
        if high > half_width:
            raise ValueError(
                "wheel %r: requested gain needs a bulge wider than the tyre; "
                "refusing the small-bulge approximation" % (wheel_id,))
        v_high = volume_at(high)
    else:
        raise ValueError(
            "wheel %r: could not bracket the capped-volume target" %
            (wheel_id,))

    low = 0.0
    for iteration in range(1, 81):
        middle = 0.5 * (low + high)
        if volume_at(middle) < target:
            low = middle
        else:
            high = middle
        if high - low <= 1e-13 * max(1.0, high):
            return 0.5 * (low + high), iteration
    return 0.5 * (low + high), 80


def swell(loaded, rest, f, parts, wheels, gain=1.0):
    """Add a small, volume-compensating lateral bulge to loaded tyres.

    Parameters
    ----------
    loaded : (N, 3) array_like
        Full vertex array returned by ``casing.wheel_regions(..., loaded=True)``.
    rest : (N, 3) array_like
        Free/original vertex array in the same scene frame (the scanned
        coordinates with the scene X offset already applied).
    f : (M, 3) array_like
        Global triangle index array.
    parts : list of dict
        ``stats['areas']``: records with ``id``, ``start`` and ``faces``.
    wheels : list of dict
        Loaded wheel log.  Each record supplies ``center``,
        ``measured_radius``, ``measured_rim``, ``loaded_center_height_m`` and
        optionally ``region_ids`` and the logged sink/contact diagnostics.
    gain : float or sequence of float, optional
        Recovered fraction of each wheel's own capped-volume deficit.  One
        scalar applies to every wheel; a length-``len(wheels)`` sequence
        applies independently.  Gain 0 leaves the loaded state untouched.

    Returns
    -------
    updated : (N, 3) ndarray
        Float64 copy of ``loaded`` with only eligible lateral Y coordinates
        changed.  X, Z and every protected vertex are bit-identical.
    report : dict
        JSON-serialisable diagnostics: per-wheel compression, bulge amplitude,
        volume proxy before/target/after, frozen counts and invariant checks.
    """
    loaded_arr = np.asarray(loaded, dtype=np.float64)
    rest_arr = np.asarray(rest, dtype=np.float64)
    faces = np.asarray(f)
    if loaded_arr.ndim != 2 or loaded_arr.shape[1] != 3:
        raise ValueError("loaded must be an Nx3 array")
    if rest_arr.shape != loaded_arr.shape:
        raise ValueError("rest and loaded must have the same Nx3 shape")
    if faces.ndim != 2 or faces.shape[1] != 3:
        raise ValueError("f must be a triangle index array")
    n_vertices = loaded_arr.shape[0]
    if faces.size and (int(faces.min()) < 0 or int(faces.max()) >= n_vertices):
        raise ValueError("f contains out-of-range vertex indices")
    if not np.isfinite(loaded_arr).all() or not np.isfinite(rest_arr).all():
        raise ValueError("loaded and rest must be finite")

    wheels = list(wheels)
    if np.isscalar(gain):
        gains = np.full(len(wheels), float(gain), dtype=np.float64)
    else:
        gains = np.asarray(gain, dtype=np.float64).reshape(-1)
        if gains.size != len(wheels):
            raise ValueError("gain sequence must have one value per wheel")
    if not np.isfinite(gains).all() or np.any(gains < 0.0):
        raise ValueError("gain must be finite and non-negative")
    gain_report = (float(gain) if np.isscalar(gain) else gains.tolist())

    lookup = _part_lookup(parts)
    updated = loaded_arr.copy()
    seen = np.zeros(n_vertices, dtype=bool)
    contact_global = np.zeros(n_vertices, dtype=bool)
    rim_global = np.zeros(n_vertices, dtype=bool)
    boundary_global = np.zeros(n_vertices, dtype=bool)

    wheel_reports = []
    warnings = []

    for wheel_index, wheel in enumerate(wheels):
        region_ids, wheel_faces, ids = _wheel_faces(
            wheel, lookup, faces, n_vertices)
        if seen[ids].any():
            raise ValueError(
                "wheel regions overlap (wheel %r)" % (wheel.get("id"),))
        seen[ids] = True

        local_faces = np.searchsorted(ids, wheel_faces).astype(np.int64)
        points = loaded_arr[ids].copy()
        free_points = rest_arr[ids]

        center = np.asarray(wheel["center"], dtype=np.float64).reshape(3)
        if "loaded_center_height_m" in wheel:
            centre_height = float(wheel["loaded_center_height_m"])
        elif "measured_body_height_m" in wheel:
            centre_height = float(wheel["measured_body_height_m"])
        elif "body_drop_m" in wheel:
            centre_height = float(center[2] - float(wheel["body_drop_m"]))
        else:
            raise ValueError(
                "wheel %r needs loaded_center_height_m or body_drop_m" %
                (wheel.get("id"),))

        radius = wheel.get("measured_radius", wheel.get("radius"))
        if radius is None:
            radius = 0.5 * float(np.ptp(free_points[:, 2]))
        radius = float(radius)
        rim = wheel.get("measured_rim", wheel.get("rim", DEFAULT_RIM_RADIUS))
        rim = float(rim)
        if not (rim > 0.0 and radius > rim):
            raise ValueError("wheel %r has an invalid rim/radius" %
                             (wheel.get("id"),))
        width = wheel.get("measured_width", wheel.get("width_unloaded"))
        if width is None:
            width = float(np.ptp(free_points[:, 1]))
        half_width = 0.5 * float(width)
        if half_width <= 0.0:
            raise ValueError("wheel %r has a non-positive width" %
                             (wheel.get("id"),))

        compression = max(0.0, radius - centre_height)
        logged_sink = wheel.get("sink")
        if logged_sink is not None:
            logged_sink = float(logged_sink)

        dx = points[:, 0] - center[0]
        dz = points[:, 2] - centre_height
        rho = np.hypot(dx, dz)
        contact = points[:, 2] <= CONTACT_EPS
        rim_mask = rho <= rim + RIM_EPS

        extended_faces, boundary_ids, loops = _capped_topology(
            local_faces, ids.size)
        boundary_mask = np.zeros(ids.size, dtype=bool)
        boundary_mask[boundary_ids] = True

        extra_loaded = _cap_centroids(points, loops)
        extra_rest = _cap_centroids(free_points, loops)
        anchor = np.asarray([center[0], center[1], centre_height],
                            dtype=np.float64)
        v_loaded = _closed_volume(points, extra_loaded, extended_faces, anchor)
        v_rest = _closed_volume(
            free_points, extra_rest, extended_faces, anchor)
        deficit = v_rest - v_loaded

        # Lateral profile: |u|^p puts the bulge on the shoulders, not the tread
        # centreline.  The angular Gaussian is centred on the contact edge and
        # widens with the measured compression.  The height and rim ramps
        # vanish smoothly before the protected contact / rim / bead sets.
        lateral = np.clip((points[:, 1] - center[1]) / half_width, -1.0, 1.0)
        psi = np.arccos(np.clip(-dz / np.maximum(rho, 1e-15), -1.0, 1.0))
        alpha = math.acos(max(-1.0, min(1.0, 1.0 - compression / radius)))
        sigma = float(np.clip(
            ANGULAR_SIGMA_FACTOR * alpha, ANGULAR_SIGMA_MIN, ANGULAR_SIGMA_MAX))
        angular = np.exp(-0.5 * ((psi - alpha) / sigma) ** 2)
        gate_scale = max(HEIGHT_GATE_FRACTION * compression, HEIGHT_GATE_MIN)
        height_gate = _smoothstep(points[:, 2] / gate_scale)
        taper_scale = max(RIM_TAPER_FRACTION * (radius - rim), 1e-6)
        rim_taper = _smoothstep((rho - rim) / taper_scale)
        weight = (np.abs(lateral) ** LATERAL_POWER) * angular
        weight *= height_gate * rim_taper
        weight[contact | rim_mask | boundary_mask] = 0.0
        sign = np.sign(points[:, 1] - center[1])
        signed_weight = sign * weight

        v_target = v_loaded + float(gains[wheel_index]) * deficit
        amplitude = 0.0
        iterations = 0
        if v_target > v_loaded and compression > 0.0 and np.any(weight > 0.0):
            def volume_at(amp):
                trial = points.copy()
                trial[:, 1] = points[:, 1] + amp * signed_weight
                return _closed_volume(
                    trial, extra_loaded, extended_faces, anchor)

            amplitude, iterations = _solve_amplitude(
                volume_at, v_loaded, v_target, half_width, wheel.get("id"))
        elif v_target > v_loaded:
            warnings.append(
                "wheel %r: no eligible bulge or compression; volume target "
                "was not changed" % (wheel.get("id"),))

        before_width = float(np.ptp(points[:, 1]))
        new_y = points[:, 1].copy()
        active = weight > 0.0
        if amplitude > 0.0:
            new_y[active] = points[active, 1] + amplitude * signed_weight[active]
        updated[ids, 1] = new_y

        if amplitude > 0.0:
            trial = points.copy()
            trial[:, 1] = new_y
            v_after = _closed_volume(
                trial, extra_loaded, extended_faces, anchor)
        else:
            v_after = v_loaded
        after_width = float(np.ptp(new_y))

        contact_count = int(np.count_nonzero(contact & (rho > rim)))
        logged_contact = wheel.get("measured_contact_points")
        if logged_contact is not None:
            logged_contact = int(logged_contact)
        max_displacement = float(np.max(np.abs(new_y - points[:, 1])))
        moved = int(np.count_nonzero(new_y != points[:, 1]))
        recovered = v_after - v_loaded
        recovery_fraction = float(recovered / deficit) if deficit != 0.0 else 0.0

        if logged_sink is not None and abs(logged_sink - compression) > 1e-7:
            warnings.append(
                "wheel %r: geometric sink %.9g differs from logged sink %.9g" %
                (wheel.get("id"), compression, logged_sink))
        if logged_contact is not None and logged_contact != contact_count:
            warnings.append(
                "wheel %r: frozen contact count %d differs from logged %d" %
                (wheel.get("id"), contact_count, logged_contact))

        contact_global[ids] = contact
        rim_global[ids] = rim_mask
        boundary_global[ids] = boundary_mask

        wheel_reports.append({
            "index": int(wheel_index),
            "id": int(wheel.get("id")),
            "region_ids": [int(v) for v in region_ids],
            "center": center.tolist(),
            "loaded_center": [float(center[0]), float(center[1]),
                              float(centre_height)],
            "center_loaded": [float(center[0]), float(center[1]),
                              float(centre_height)],
            "wheel_center_unchanged": True,
            "loaded_center_height_m": float(centre_height),
            "measured_radius_m": radius,
            "rim_radius_m": rim,
            "measured_width_m": float(width),
            "lateral_half_width_m": half_width,
            "compression_m": float(compression),
            "sink_m": float(compression),
            "logged_sink_m": logged_sink,
            "compression_fraction": float(compression / radius),
            "compression_source": "measured_radius - loaded_center_height",
            "gain": float(gains[wheel_index]),
            "contact_points": contact_count,
            "contact_points_logged": logged_contact,
            "contact_points_match_log": (
                bool(contact_count == logged_contact)
                if logged_contact is not None else None),
            "rim_vertices_frozen": int(rim_mask.sum()),
            "contact_vertices_frozen": int(contact.sum()),
            "bead_boundary_vertices_frozen": int(boundary_mask.sum()),
            "frozen_vertices": int(
                np.count_nonzero(contact | rim_mask | boundary_mask)),
            "eligible_vertices": int(np.count_nonzero(weight > 0.0)),
            "moved_vertices": moved,
            "max_shape_weight": float(weight.max()) if weight.size else 0.0,
            "bulge_amplitude_m": float(amplitude),
            "max_lateral_displacement_m": max_displacement,
            "width_before_m": before_width,
            "width_after_m": after_width,
            "width_increase_m": float(after_width - before_width),
            "width_increase_fraction": float(
                (after_width - before_width) / before_width),
            "contact_half_angle_rad": float(alpha),
            "angular_sigma_rad": sigma,
            "height_gate_m": float(gate_scale),
            "rim_taper_end_radius_m": float(rim + taper_scale),
            "lateral_power": float(LATERAL_POWER),
            "volume_loaded_proxy_m3": float(v_loaded),
            "volume_rest_proxy_m3": float(v_rest),
            "volume_deficit_m3": float(deficit),
            "volume_target_m3": float(v_target),
            "volume_after_proxy_m3": float(v_after),
            "volume_recovered_m3": float(recovered),
            "volume_recovery_fraction": recovery_fraction,
            "volume_residual_to_target_m3": float(v_after - v_target),
            "volume_residual_to_rest_m3": float(v_after - v_rest),
            "volume_iterations": int(iterations),
            "volume_proxy": "cap-closed signed tetrahedral volume",
        })

    delta = updated - loaded_arr
    moved_total = int(np.count_nonzero(
        np.any(delta != 0.0, axis=1))) if n_vertices else 0
    checks = {
        "shape_preserved": bool(updated.shape == loaded_arr.shape),
        "finite": bool(np.isfinite(updated).all()),
        "x_unchanged": bool(np.array_equal(updated[:, 0], loaded_arr[:, 0])),
        "z_heights_unchanged": bool(
            np.array_equal(updated[:, 2], loaded_arr[:, 2])),
        "contact_xyz_unchanged": bool(np.array_equal(
            updated[contact_global], loaded_arr[contact_global])),
        "contact_point_set_unchanged": bool(np.array_equal(
            updated[:, 2] <= CONTACT_EPS, loaded_arr[:, 2] <= CONTACT_EPS)),
        "rim_xyz_unchanged": bool(np.array_equal(
            updated[rim_global], loaded_arr[rim_global])),
        "bead_boundary_xyz_unchanged": bool(np.array_equal(
            updated[boundary_global], loaded_arr[boundary_global])),
        "non_wheel_vertices_unchanged": bool(np.array_equal(
            updated[~seen], loaded_arr[~seen])),
        "wheel_centres_not_modified": True,
    }
    failed = [name for name, ok in checks.items() if not ok]
    if failed:
        raise RuntimeError("swell invariant failure: %s" % ", ".join(failed))

    totals = {
        "vertices": int(n_vertices),
        "faces": int(faces.shape[0]),
        "wheel_vertices": int(seen.sum()),
        "moved_vertices": moved_total,
        "contact_vertices": int(contact_global.sum()),
        "rim_vertices": int(rim_global.sum()),
        "bead_boundary_vertices": int(boundary_global.sum()),
        "max_abs_delta_x_m": float(np.max(np.abs(delta[:, 0])))
        if n_vertices else 0.0,
        "max_abs_delta_y_m": float(np.max(np.abs(delta[:, 1])))
        if n_vertices else 0.0,
        "max_abs_delta_z_m": float(np.max(np.abs(delta[:, 2])))
        if n_vertices else 0.0,
        "max_lateral_displacement_m": float(np.max(np.abs(delta[:, 1])))
        if n_vertices else 0.0,
        "max_bulge_amplitude_m": float(max(
            (w["bulge_amplitude_m"] for w in wheel_reports), default=0.0)),
        "volume_loaded_proxy_m3": float(sum(
            w["volume_loaded_proxy_m3"] for w in wheel_reports)),
        "volume_rest_proxy_m3": float(sum(
            w["volume_rest_proxy_m3"] for w in wheel_reports)),
        "volume_deficit_m3": float(sum(
            w["volume_deficit_m3"] for w in wheel_reports)),
        "volume_target_m3": float(sum(
            w["volume_target_m3"] for w in wheel_reports)),
        "volume_after_proxy_m3": float(sum(
            w["volume_after_proxy_m3"] for w in wheel_reports)),
        "volume_recovered_m3": float(sum(
            w["volume_recovered_m3"] for w in wheel_reports)),
        "volume_residual_to_target_m3": float(sum(
            w["volume_residual_to_target_m3"] for w in wheel_reports)),
        "volume_residual_to_rest_m3": float(sum(
            w["volume_residual_to_rest_m3"] for w in wheel_reports)),
    }
    total_deficit = totals["volume_deficit_m3"]
    totals["volume_recovery_fraction"] = (
        float(totals["volume_recovered_m3"] / total_deficit)
        if total_deficit != 0.0 else 0.0)

    report = {
        "model": MODEL,
        "units": "m",
        "gain": gain_report,
        "gains": gains.tolist(),
        "wheel_count": int(len(wheel_reports)),
        "wheels": wheel_reports,
        "totals": totals,
        "checks": checks,
        "all_checks_passed": bool(all(checks.values())),
        "warnings": warnings,
        "limitations": list(LIMITATIONS),
        "volume_proxy": {
            "name": "cap-closed signed tetrahedral volume of the two-shell "
                    "wheel union",
            "closure": "one centroid fan per open bead-boundary loop",
            "is_material_volume": False,
            "orientation": "original triangle winding, caps reverse the "
                           "directed boundary edge",
        },
        "shape": {
            "lateral_power": float(LATERAL_POWER),
            "angular_sigma_factor": float(ANGULAR_SIGMA_FACTOR),
            "angular_sigma_min_rad": float(ANGULAR_SIGMA_MIN),
            "angular_sigma_max_rad": float(ANGULAR_SIGMA_MAX),
            "height_gate_fraction": float(HEIGHT_GATE_FRACTION),
            "height_gate_min_m": float(HEIGHT_GATE_MIN),
            "rim_taper_fraction": float(RIM_TAPER_FRACTION),
        },
    }
    return updated, report
