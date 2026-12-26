"""Measured two-region tyre contact solver for the optical51 wheels.

The scanned tyre is stored as two shells.  The sidewall region carries the
rim-to-shoulder geometry, while the crown region carries the tread and the
road-contacting surface.  Treating the sidewall as the whole tyre leaves the
given crown vertices above the road; treating the crown alone drops the
sidewall from the wheel.  This module deforms their union as one wheel.

Coordinates are the scene frame: +X forward, +Y left, +Z up.  The road is the
plane z=0.  The solver uses the measured triangles as a unilateral Winkler
bed: pressure is applied on the actual tread surface, and a linear carcass
term uses the same pressure-scaled stiffness as ``tyre.py``.  The three-point
triangle quadrature is only the force quadrature; all original vertices and
all original faces are kept, so the tread grooves and caps remain present.

The rim radius is fixed at 217 mm.  Wheel centres in Y and the centre-to-
centre track are taken from the sidewall scan and are never symmetrised or
rescaled.  Loaded vertices outside the rim are projected radially onto the
road plane; this preserves their circumferential angle and lateral detail,
puts every contact vertex exactly at z=0, and cannot leave a vertex below the
road.  Rim-radius vertices only ride the wheel translation.

The four static corner forces are the measured masses used by the scene.
Pressure is held at 240 kPa.  ``wheel_regions`` returns the complete updated
vertex array and four records compatible with the hub: ``center`` is the
unloaded scan centre, while the loaded centre height is
``measured_radius - sink`` (the hub's existing convention).
"""

from __future__ import annotations

import math

import numpy as np

__all__ = [
    "PRESSURE_KPA",
    "RIM_RADIUS",
    "WHEEL_SPECS",
    "CORNER_MASS_KG",
    "wheel_regions",
]

PRESSURE_KPA = 240.0
RIM_RADIUS = 0.217
CARCASS_STIFFNESS_FRACTION = 0.25
REFERENCE_STRAIN = 0.02
CONTACT_WIDTH_BINS = 16

# Sidewall id, crown id, measured static corner mass.  Keep the order used by
# the existing wheel_log so consumers that take the first two records still
# see a front and a rear datum.
WHEEL_SPECS = (
    (2000424, 2000425, 449.6),
    (2000483, 2000484, 282.2),
    (2000487, 2000488, 286.7),
    (2000491, 2000492, 440.5),
)
CORNER_MASS_KG = {side: mass for side, _crown, mass in WHEEL_SPECS}

_BARYCENTRIC = np.array(
    [[2.0 / 3.0, 1.0 / 6.0, 1.0 / 6.0],
     [1.0 / 6.0, 2.0 / 3.0, 1.0 / 6.0],
     [1.0 / 6.0, 1.0 / 6.0, 2.0 / 3.0]],
    dtype=np.float64,
)


def _part_vertices(lookup, faces, part_id):
    """Return the sorted global vertex ids used by one mesh part."""
    part = lookup[part_id]
    start = int(part["start"])
    return np.unique(faces[start:start + int(part["faces"])])


def _union_faces(faces, vertex_ids, part_ids, lookup):
    """Remap both parts into one local vertex array without merging shells."""
    local = np.full(faces.max() + 1 if faces.size else 0, -1, dtype=np.int64)
    local[vertex_ids] = np.arange(len(vertex_ids), dtype=np.int64)
    out = []
    for part_id in part_ids:
        part = lookup[part_id]
        start = int(part["start"])
        out.append(local[faces[start:start + int(part["faces"])]])
    return np.concatenate(out, axis=0)


def _bed(vertices, centre, local_faces):
    """Build the quadrature bed for the union's actual outer triangles."""
    triangles = vertices[local_faces].astype(np.float64, copy=False)
    area = 0.5 * np.linalg.norm(
        np.cross(triangles[:, 1] - triangles[:, 0],
                 triangles[:, 2] - triangles[:, 0]), axis=1)
    keep = area > 1e-14
    triangles = triangles[keep]
    area = area[keep]
    if not len(area):
        raise ValueError("tyre union has no nonzero-area triangles")

    points = np.einsum("qk,fkc->fqc", _BARYCENTRIC, triangles).reshape(-1, 3)
    weights = np.repeat(area / 3.0, 3)
    forward = points[:, 0] - centre[0]
    lateral = points[:, 1] - centre[1]
    up = points[:, 2] - centre[2]
    rho = np.hypot(forward, up)
    normal_up = -up / np.maximum(rho, 1e-15)
    lower = normal_up > 0.0
    return (forward[lower], lateral[lower], up[lower],
            normal_up[lower], weights[lower])


def _solve_height(bed, free_height, radius, force_n, rim):
    """Solve the actual-union normal reaction for a loaded axle height."""
    _forward, _lateral, up, normal_up, weights = bed
    pressure = PRESSURE_KPA * 1000.0
    stiffness = (CARCASS_STIFFNESS_FRACTION * pressure /
                 (REFERENCE_STRAIN * radius))

    def reaction(height):
        penetration = -(height + up)
        active = penetration > 0.0
        if not active.any():
            return 0.0
        stress = pressure + stiffness * penetration[active]
        return float(np.sum(stress * normal_up[active] * weights[active]))

    def state(height):
        penetration = -(height + up)
        active = penetration > 0.0
        area = float(np.sum(weights[active])) if active.any() else 0.0
        peak = pressure + stiffness * float(penetration[active].max()) if active.any() else 0.0
        return reaction(height), area, float(peak), int(active.sum())

    if force_n <= 0.0:
        return float(free_height), state(float(free_height))

    low = rim + 1e-9
    high = max(float(free_height), float(radius)) + 1e-8
    f_low = reaction(low)
    if f_low < force_n:
        raise ValueError(
            "requested force exceeds the measured tyre capacity before the "
            f"rim reaches the road ({f_low:.1f} N at {low:.4f} m)")
    if reaction(high) > force_n:
        raise ValueError("free tyre height still has a positive reaction")

    # Reaction decreases with axle height.  Bisection is deliberately on the
    # measured bed rather than on the smooth reduced-order crown model.
    for _ in range(80):
        middle = 0.5 * (low + high)
        if reaction(middle) > force_n:
            low = middle
        else:
            high = middle
    r_low = reaction(low)
    r_high = reaction(high)
    height = low if abs(r_low - force_n) <= abs(r_high - force_n) else high
    return float(height), state(float(height))


def _body_fit(centres, drops):
    """Least-squares heave/pitch recommendation in scene coordinates."""
    x = np.asarray([c[0] for c in centres], dtype=np.float64)
    d = np.asarray(drops, dtype=np.float64)
    design = np.column_stack((np.ones(len(x)), x))
    intercept, slope = np.linalg.lstsq(design, d, rcond=None)[0]
    residual = d - (intercept + slope * x)
    return float(intercept), float(slope), residual.astype(float)


def wheel_regions(x, f, parts, loaded):
    """Return a copy of all vertices with the measured two-shell tyres solved.

    Parameters
    ----------
    x, f, parts
        Vehicle vertices, triangles and the part table produced by the scene.
    loaded : bool
        Apply the measured static corner loads and 240 kPa when true.  When
        false the union is only translated so its lowest vertex is tangent to
        the road; no carcass compression is introduced.

    Returns
    -------
    ndarray, list
        The updated vertices and four wheel records.  Records retain the hub
        contract (``center``, ``measured_radius``, ``measured_width``,
        ``sink``) and add actual-vertex contact and body-offset diagnostics.
    """
    x = np.asarray(x)
    f = np.asarray(f)
    lookup = {int(part["id"]): part for part in parts}
    y = x.astype(np.float64, copy=True)
    pending = []

    for side_id, crown_id, mass in WHEEL_SPECS:
        side_ix = _part_vertices(lookup, f, side_id)
        crown_ix = _part_vertices(lookup, f, crown_id)
        vertex_ids = np.union1d(side_ix, crown_ix)
        side_vertices = x[side_ix].astype(np.float64, copy=False)
        union_vertices = x[vertex_ids].astype(np.float64, copy=False)

        # Keep the original sidewall bounding-box centre: it is the hub datum
        # and preserves the measured left/right centre spacing exactly.
        centre = 0.5 * (side_vertices.min(axis=0) + side_vertices.max(axis=0))
        radius = 0.5 * float(np.ptp(union_vertices[:, 2]))
        width = float(np.ptp(union_vertices[:, 1]))
        if not (RIM_RADIUS < radius):
            raise ValueError("measured tyre radius does not clear the rim")

        local_faces = _union_faces(f, vertex_ids, (side_id, crown_id), lookup)
        bed = _bed(union_vertices, centre, local_faces)
        free_height = float(centre[2] - union_vertices[:, 2].min())
        force_n = float(mass * 9.80665) if bool(loaded) else 0.0
        height, (reaction_n, active_area, peak_pressure, active_quads) = \
            _solve_height(bed, free_height, radius, force_n, RIM_RADIUS)
        if height <= RIM_RADIUS:
            raise ValueError("solved centre height leaves no rim clearance")

        # Move the whole union to the solved axle height.  Only points that
        # cross the road are compressed, and they are compressed along a
        # radius from the wheel centre.  Lateral coordinates and angles are
        # retained, so the scanned sidewall/tread pattern is not retopologised.
        forward = union_vertices[:, 0] - centre[0]
        upward = union_vertices[:, 2] - centre[2]
        rho = np.hypot(forward, upward)
        raw_z = height + upward
        contact = (raw_z < 0.0) & (rho > RIM_RADIUS)
        scale = np.ones(len(union_vertices), dtype=np.float64)
        scale[contact] = height / (-upward[contact])
        new_forward = forward * scale
        new_z = raw_z.copy()
        new_z[contact] = 0.0

        deformed = union_vertices.copy()
        deformed[:, 0] = centre[0] + new_forward
        deformed[:, 2] = new_z
        # y is already the lateral scan coordinate and is intentionally untouched.
        y[vertex_ids] = deformed

        # Contact diagnostics are counts/ranges of the original union vertices
        # which are actually on the road after the projection.
        contact |= np.abs(new_z) <= 1e-12
        contact &= rho > RIM_RADIUS
        points = int(np.count_nonzero(contact))
        in_sidewall = np.isin(vertex_ids, side_ix)
        side_contacts = int(np.count_nonzero(contact & in_sidewall))
        crown_contacts = int(np.count_nonzero(contact & ~in_sidewall))
        if points:
            contact_length = float(np.ptp(new_forward[contact]))
            contact_width = float(np.ptp(union_vertices[contact, 1]))
        else:
            contact_length = 0.0
            contact_width = 0.0
        bins = np.linspace(float(union_vertices[:, 1].min()),
                           float(union_vertices[:, 1].max()),
                           CONTACT_WIDTH_BINS + 1)
        counts = np.histogram(union_vertices[contact, 1], bins=bins)[0]
        sink = float(radius - height)
        body_drop = float(centre[2] - height)
        pending.append({
            "id": int(side_id),
            "region_ids": [int(side_id), int(crown_id)],
            "center": centre.tolist(),
            "measured_radius": float(radius),
            "measured_width": float(width),
            "measured_height": float(np.ptp(union_vertices[:, 2])),
            "measured_rim": float(RIM_RADIUS),
            "measured_mass_kg": float(mass),
            "measured_force_n": float(force_n),
            "measured_pressure_kpa": float(PRESSURE_KPA),
            "measured_contact_points": points,
            "measured_contact_length": contact_length,
            "measured_contact_width": contact_width,
            "measured_contact_bins_occupied": int(np.count_nonzero(counts)),
            "measured_contact_points_by_width": counts.astype(int).tolist(),
            "measured_contact_points_by_region": [side_contacts, crown_contacts],
            "measured_contact_points_sidewall": side_contacts,
            "measured_contact_points_crown": crown_contacts,
            "measured_body_height_m": float(height),
            "measured_body_drop_m": body_drop,
            # Compatibility with the former wheel log and hub/trim readers.
            "sink": sink,
            "force": float(force_n),
            "length": contact_length,
            "contact_length": contact_length,
            "contact_width": contact_width,
            "width": contact_width,
            "contact_points_by_width": counts.astype(int).tolist(),
            "contact_length_m": contact_length,
            "contact_width_m": contact_width,
            "contact_area": float(active_area),
            "points_on_road": points,
            "bottom": float(new_z.min()),
            "min_ground_clearance_m": float(new_z.min()),
            "max_ground_penetration_m": float(max(0.0, -new_z.min())),
            "force_reaction_n": float(reaction_n),
            "force_residual_n": float(reaction_n - force_n),
            "peak_contact_pressure_pa": float(peak_pressure),
            "mean_contact_pressure_pa": (
                float(force_n / active_area) if active_area > 0.0 else 0.0),
            "active_quadrature_points": int(active_quads),
            "loaded_radius": float(height),
            "loaded_center_height_m": float(height),
            "ground_clearance": float(height - RIM_RADIUS),
            "body_drop_m": body_drop,
            "body_z_offset_m": -body_drop,
            "body_height_m": float(height),
            "radius": float(radius),
            "width_section": float(width),
            "width_unloaded": float(width),
            "pressure_kpa": float(PRESSURE_KPA),
            "pressure_pa": float(PRESSURE_KPA * 1000.0),
            "rim": float(RIM_RADIUS),
            "rim_rigid": True,
            "model": "measured-union-winkler-v1",
        })

    centres = [record["center"] for record in pending]
    drops = [record["body_drop_m"] for record in pending]
    intercept, slope, residual = _body_fit(centres, drops)
    mean_drop = float(np.mean(drops))

    # Report the measured tracks without using them to change geometry.
    for i, record in enumerate(pending):
        cy = float(record["center"][1])
        cx = float(record["center"][0])
        peers = [j for j, other in enumerate(pending)
                 if j != i and other["center"][1] * cy < 0.0]
        if peers:
            j = min(peers, key=lambda q: abs(pending[q]["center"][0] - cx))
            record["track_m"] = float(abs(cy - float(pending[j]["center"][1])))
        record["body_drop_mean_m"] = mean_drop
        record["body_drop_at_origin_m"] = intercept
        record["body_drop_slope_m_per_m"] = slope
        record["body_drop_fit_residual_m"] = float(residual[i])
        record["body_reference_height_m"] = float(record["loaded_center_height_m"])
        record["body_drop_recommended_m"] = float(intercept + slope * cx)
        record["body_z_offset_recommended_m"] = -float(
            intercept + slope * cx)
        record["trim_drop_recommended_m"] = float(
            intercept + slope * cx)

    return y, pending
