#!/usr/bin/env python3
"""Reduced-order static tyre contact geometry for wheel-local coordinates.

Coordinate convention
---------------------
The origin is the wheel centre, +x points toward the front of the car, +y is
the wheel axle, and +z is up.  Lengths are metres.  ``solve`` takes newtons
and kPa.  ``deform`` consumes the *undeformed* wheel-local point and returns
the deformed point in the same frame.

The loaded road plane is ``z = -loaded_radius``.  The wheel centre stays at
the origin while the bottom of the tyre rises by ``deflection``; equivalently
the whole wheel would drop by the same amount over a road at z = -radius.

Model scope
-----------
This is a small analytic/reduced-order contact model, not finite-element
analysis, a tyre test, or a calibrated prediction.  It flattens the lower
ray-aligned tyre envelope onto the road while leaving the rim unchanged.  A
smooth lateral shoulder bulge is added.  The model is intended for modest
static load, camber-free, low-speed geometry work.  Carcass construction,
temperature, viscoelasticity, friction, camber, dynamic effects, and real
load-transfer history are outside its scope.
"""

from __future__ import annotations

import argparse
import math

__all__ = ["solve", "deform"]


# A rounded-rectangle (superellipse) footprint is used to relate the two
# footprint half-axes to area.  K = area / (4*a*b).
_FOOTPRINT_EXPONENT = 4.0
_FOOTPRINT_SHAPE_FACTOR = (
    math.gamma(1.0 + 1.0 / _FOOTPRINT_EXPONENT) ** 2
    / math.gamma(1.0 + 2.0 / _FOOTPRINT_EXPONENT)
)

# The rim is not an input, so infer a plausible low-profile sidewall height
# from section width.  The clamps keep the geometric model well-conditioned.
_SIDEWALL_WIDTH_RATIO = 0.32
_SIDEWALL_MIN_RADIUS_RATIO = 0.18
_SIDEWALL_MAX_RADIUS_RATIO = 0.36

# Limiting functions keep extreme finite inputs bounded.  The deflection limit
# leaves a substantial, non-deforming band above the rim.
_DEFLECTION_LIMIT_FRACTION = 0.60
_CONTACT_WIDTH_FRACTION = 0.92


def _finite_float(value, name):
    """Convert to a finite Python float or raise a clear ValueError."""
    try:
        result = float(value)
    except (TypeError, ValueError):
        raise ValueError("%s must be a finite number" % name) from None
    if not math.isfinite(result):
        raise ValueError("%s must be finite" % name)
    return result


def _rim_radius(radius, width):
    """Infer the rim radius used by both solve() and deform()."""
    sidewall = min(
        _SIDEWALL_MAX_RADIUS_RATIO * radius,
        max(_SIDEWALL_MIN_RADIUS_RATIO * radius,
            _SIDEWALL_WIDTH_RATIO * width),
    )
    return radius - sidewall


def _shoulder_bulge(radius, width, deflection):
    """Peak outward shoulder displacement for the reduced-order model."""
    candidate = 0.34 * deflection * (
        1.0 + 0.40 * width / radius
    )
    # Avoid implausible section-width growth at the saturated extreme.
    return min(candidate, 0.10 * (0.5 * width))


def solve(radius, width, load_n, pressure_kpa):
    """Return a finite static-roll geometry state for a wheel-local tyre.

    Parameters
    ----------
    radius : float
        Unloaded outer radius, metres.
    width : float
        Nominal section width, metres.
    load_n : float
        Vertical wheel load, newtons.  Zero is allowed.
    pressure_kpa : float
        Cold inflation pressure, kPa.

    Returns
    -------
    dict
        Contains ``loaded_radius``, ``half_length``, ``contact_area``,
        ``deflection``, ``rim_radius``, ``shoulder_bulge``, and supporting
        dimensions.  The result contains only JSON-compatible scalar values.

    Notes
    -----
    The vertical stiffness is a lumped inflation-pressure estimate.  The
    contact footprint is a superellipse with x half-length set by the
    circular-chord intersection.  Its y half-width is chosen so the footprint
    area is ``load / pressure`` while that is compatible with the section
    width; otherwise the width is capped and the reported area and contact
    pressure reflect the capped footprint.  No result is a finite-element
    result or a measurement.
    """
    r = _finite_float(radius, "radius")
    w = _finite_float(width, "width")
    load = _finite_float(load_n, "load_n")
    pressure = _finite_float(pressure_kpa, "pressure_kpa")

    if r <= 0.0:
        raise ValueError("radius must be greater than zero")
    if w <= 0.0:
        raise ValueError("width must be greater than zero")
    if load < 0.0:
        raise ValueError("load_n must be non-negative")
    if pressure <= 0.0:
        raise ValueError("pressure_kpa must be greater than zero")

    pressure_pa = pressure * 1000.0
    if not math.isfinite(pressure_pa):
        raise ValueError("pressure_kpa is outside the finite numeric range")

    rim = _rim_radius(r, w)
    sidewall = r - rim
    aspect = sidewall / r

    # Lumped vertical tyre stiffness [N/m].  Low-profile tyres and higher
    # inflation pressure are stiffer in this estimate.
    stiffness_factor = 2.4 + 1.05 / aspect
    stiffness = pressure_pa * w * stiffness_factor
    if not math.isfinite(stiffness) or stiffness <= 0.0:
        raise ValueError("inputs are outside the supported finite scale")

    deflection_limit = _DEFLECTION_LIMIT_FRACTION * sidewall
    if load == 0.0:
        deflection = 0.0
    else:
        try:
            linear_deflection = load / stiffness
        except ZeroDivisionError:
            linear_deflection = math.inf
        if not math.isfinite(linear_deflection):
            deflection = deflection_limit
        else:
            ratio = linear_deflection / deflection_limit
            if ratio == 0.0:
                deflection = 0.0
            else:
                # Rational saturation: tangent stiffness at zero is the
                # lumped stiffness and deflection approaches its limit.
                deflection = deflection_limit * ratio / (1.0 + ratio)

    if not math.isfinite(deflection):
        deflection = deflection_limit
    loaded_radius = r - deflection
    if loaded_radius <= rim:
        # This is only reachable through extreme round-off/inputs; keep the
        # loaded tyre strictly outside the rigid rim.
        deflection = max(0.0, 0.999 * sidewall)
        loaded_radius = r - deflection

    half_length = math.sqrt(max(0.0, deflection * (2.0 * r - deflection)))

    area = 0.0
    half_width = 0.0
    width_capped = False
    if load > 0.0 and half_length > 0.0:
        desired_area = load / pressure_pa
        needed_half_width = desired_area / (
            4.0 * _FOOTPRINT_SHAPE_FACTOR * half_length
        )
        width_cap = 0.5 * _CONTACT_WIDTH_FRACTION * w
        if needed_half_width <= width_cap:
            half_width = needed_half_width
            area = desired_area
        else:
            width_capped = True
            half_width = width_cap
            area = (
                4.0 * _FOOTPRINT_SHAPE_FACTOR * half_length * half_width
            )

    contact_pressure = load / area if area > 0.0 else 0.0
    bulge = _shoulder_bulge(r, w, deflection)

    state = {
        "model": (
            "reduced-order analytic radial-flattening model; "
            "not finite-element analysis and not a measurement"
        ),
        "radius": r,
        "width": w,
        "load_n": load,
        "pressure_kpa": pressure,
        "pressure_pa": pressure_pa,
        "rim_radius": rim,
        "sidewall_height": sidewall,
        "loaded_radius": loaded_radius,
        "deflection": deflection,
        "half_length": half_length,
        "contact_area": area,
        "contact_half_width": half_width,
        "contact_width": 2.0 * half_width,
        "contact_pressure_pa": contact_pressure,
        "contact_width_capped": width_capped,
        "footprint_exponent": _FOOTPRINT_EXPONENT,
        "footprint_shape_factor": _FOOTPRINT_SHAPE_FACTOR,
        "shoulder_bulge": bulge,
        "vertical_stiffness_n_per_m": stiffness,
        "deflection_limit": deflection_limit,
        "ground_z": -loaded_radius,
    }
    return state


def _state_float(state, name):
    try:
        value = state[name]
    except (KeyError, TypeError):
        raise ValueError("state is missing %r" % name) from None
    return _finite_float(value, "state[%r]" % name)


def deform(x, y, z, state):
    """Deform one undeformed wheel-local tyre point using a solve() state.

    The inlet point is in metres, relative to the wheel centre (+x front,
    +y axle, +z up).  The returned tuple uses the same frame and axes.
    Deformation is radial in the x-z plane and is blended to zero at
    ``state['rim_radius']``.  Outside the unloaded outer radius the point is
    left in place, except for the final ground-plane clamp, which guarantees
    that no returned point lies below z = -loaded_radius.

    A smooth, lateral shoulder bulge increases |y| continuously from the rim
    toward the tread edge.  Points on the axis or at y=0 do not move in y.
    """
    xf = _finite_float(x, "x")
    yf = _finite_float(y, "y")
    zf = _finite_float(z, "z")

    if not isinstance(state, dict):
        raise TypeError("state must be the dict returned by solve()")
    r = _state_float(state, "radius")
    w = _state_float(state, "width")
    loaded = _state_float(state, "loaded_radius")
    if "rim_radius" in state:
        rim = _state_float(state, "rim_radius")
    else:
        rim = _rim_radius(r, w)
    if r <= 0.0 or w <= 0.0:
        raise ValueError("state radius and width must be positive")
    if not (0.0 < loaded <= r):
        raise ValueError("state loaded_radius must satisfy 0 < loaded_radius <= radius")
    if not (0.0 <= rim < loaded):
        raise ValueError("state rim_radius must satisfy 0 <= rim_radius < loaded_radius")

    if "shoulder_bulge" in state:
        bulge = _state_float(state, "shoulder_bulge")
        if bulge < 0.0:
            raise ValueError("state shoulder_bulge must be non-negative")
    else:
        bulge = _shoulder_bulge(r, w, r - loaded)

    ground = -loaded
    rho = math.hypot(xf, zf)

    # The rigid rim and hub are bit-for-bit unchanged.
    if rho <= rim:
        return (xf, yf, zf)

    x_out, y_out, z_out = xf, yf, zf

    # Transform the modelled envelope.  A tiny relative guard avoids
    # treating an exactly-on-envelope vertex as outside because of hypot
    # round-off.
    if rho <= r * (1.0 + 1e-12):
        radial_fraction = (rho - rim) / (r - rim)
        radial_fraction = min(1.0, max(0.0, radial_fraction))

        downward = -zf / rho
        downward = min(1.0, max(-1.0, downward))

        # The circular ray reaches the loaded road plane at radius
        # loaded/cos(theta), provided that radius is not beyond the tyre.
        boundary = r
        if downward > 0.0 and downward * r >= loaded:
            boundary = min(r, loaded / downward)

        new_rho = rim + radial_fraction * (boundary - rim)
        scale = new_rho / rho
        x_out = xf * scale
        z_out = zf * scale

        # Smooth radial and angular activation, zero at the rim and on the
        # axle plane.  The y term pushes each side outward while preserving
        # its sign and is faded out just beyond the nominal section width.
        if bulge > 0.0 and yf != 0.0:
            smooth_s = radial_fraction * radial_fraction * (
                3.0 - 2.0 * radial_fraction
            )
            smooth_angle = downward * downward
            q = abs(yf) / (0.5 * w)
            if q <= 1.0:
                lateral_weight = q
            elif q < 1.25:
                taper = (1.25 - q) / 0.25
                lateral_weight = taper * taper * (3.0 - 2.0 * taper)
            else:
                lateral_weight = 0.0
            displacement = (
                bulge * smooth_s * smooth_angle * lateral_weight
            )
            if displacement:
                y_out = yf + math.copysign(displacement, yf)

    # Defensive road constraint, including points outside the modelled
    # envelope.  For an in-envelope point this clamp is inactive (within
    # round-off); it makes the no-penetration contract unconditional.
    if z_out < ground:
        z_out = ground

    return (float(x_out), float(y_out), float(z_out))


def _self_test():
    """Small dependency-free contract tests; no files are written."""
    import json

    r, w, load, pressure = 0.34, 0.265, 4000.0, 220.0
    state = solve(r, w, load, pressure)

    expected = (
        "loaded_radius", "half_length", "contact_area", "deflection",
        "rim_radius", "shoulder_bulge",
    )
    for key in expected:
        value = state[key]
        assert isinstance(value, (int, float)) and math.isfinite(value)
    assert 0.0 < state["deflection"] < state["deflection_limit"]
    assert math.isclose(
        state["loaded_radius"], r - state["deflection"], abs_tol=1e-14
    )
    assert math.isclose(
        state["half_length"],
        math.sqrt(r * r - state["loaded_radius"] ** 2),
        rel_tol=2e-12,
        abs_tol=1e-12,
    )
    assert state["contact_area"] > 0.0
    assert state["contact_half_width"] <= 0.5 * w
    assert math.isclose(
        state["contact_area"],
        4.0 * state["footprint_shape_factor"]
        * state["half_length"] * state["contact_half_width"],
        rel_tol=2e-12,
    )
    assert math.isclose(
        state["contact_area"], load / (pressure * 1000.0), rel_tol=2e-12
    )
    json.dumps(state, allow_nan=False)

    # Load and pressure monotonicity in the ordinary (non-capped) regime.
    light = solve(r, w, 2200.0, pressure)
    heavy = solve(r, w, 4400.0, pressure)
    soft = solve(r, w, 3000.0, 180.0)
    stiff = solve(r, w, 3000.0, 260.0)
    assert heavy["deflection"] > light["deflection"]
    assert heavy["half_length"] >= light["half_length"]
    assert heavy["loaded_radius"] < light["loaded_radius"]
    assert stiff["deflection"] < soft["deflection"]
    assert stiff["contact_area"] <= soft["contact_area"]

    # Zero load is a useful boundary case, not a singularity.
    zero = solve(r, w, 0.0, pressure)
    assert zero["deflection"] == 0.0 and zero["contact_area"] == 0.0
    assert zero["half_length"] == 0.0
    assert abs(deform(0.0, 0.0, -r, zero)[2] + r) < 1e-12

    # Centre tread touches the road plane.
    bottom = deform(0.0, 0.0, -r, state)
    assert abs(bottom[0]) < 1e-12 and abs(bottom[1]) < 1e-12
    assert math.isclose(
        bottom[2], -state["loaded_radius"], rel_tol=0.0, abs_tol=1e-12
    )

    # The rigid rim and hub remain unchanged, including lateral orientation.
    rim = state["rim_radius"]
    for k in range(16):
        angle = 2.0 * math.pi * k / 16.0
        for yy in (-0.5 * w, 0.0, 0.5 * w):
            point = (
                rim * math.cos(angle), yy, rim * math.sin(angle)
            )
            got = deform(*point, state)
            for before, after in zip(point, got):
                assert abs(after - before) < 1e-12
    for point in ((0.0, 0.0, 0.0), (0.05, 0.0, 0.1), (0.0, 0.1, 0.0)):
        assert deform(*point, state) == point

    # Sample the complete envelope: no returned point may be below the road.
    for k in range(48):
        angle = 2.0 * math.pi * k / 48.0
        for fraction in (0.0, 0.35, 0.7, 1.0):
            rr = rim + fraction * (r - rim)
            for yy in (-0.5 * w, -0.25 * w, 0.0, 0.25 * w, 0.5 * w):
                point = (
                    rr * math.sin(angle), yy, -rr * math.cos(angle)
                )
                assert math.isfinite(deform(*point, state)[2])
                assert deform(*point, state)[2] >= -state["loaded_radius"] - 1e-12

    # The lower shoulder bulges outward continuously, away from the rim.
    shoulder = deform(0.3 * r, 0.5 * w, -0.86 * r, state)
    assert shoulder[1] > 0.5 * w + 1e-4
    assert deform(0.3 * r, -0.5 * w, -0.86 * r, state)[1] < -0.5 * w - 1e-4
    assert deform(0.3 * r, 0.0, -0.86 * r, state)[1] == 0.0

    # Higher finite load remains finite and still obeys the road constraint.
    extreme = solve(r, w, 15000.0, pressure)
    assert all(
        math.isfinite(extreme[key])
        for key in ("loaded_radius", "deflection", "half_length", "contact_area")
    )
    assert extreme["loaded_radius"] > extreme["rim_radius"]
    assert deform(0.0, 0.0, -r, extreme)[2] >= -extreme["loaded_radius"] - 1e-12

    # Invalid physical inputs fail clearly rather than producing NaNs.
    for bad in (
        (0.0, w, load, pressure),
        (r, -1.0, load, pressure),
        (r, w, -1.0, pressure),
        (r, w, load, 0.0),
        (float("nan"), w, load, pressure),
    ):
        try:
            solve(*bad)
        except ValueError:
            pass
        else:
            raise AssertionError("invalid solve input was accepted")


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Static reduced-order tyre contact geometry (not FEA)."
    )
    parser.add_argument(
        "--self-test", action="store_true",
        help="run dependency-free geometry and contract checks",
    )
    args = parser.parse_args(argv)
    if args.self_test:
        _self_test()
        print("wheelstate self-test: OK")
        return 0
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
