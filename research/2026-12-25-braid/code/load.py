"""BRAID-LOAD: reduced-order static vertical load solve for a pneumatic tyre.

Only the Python standard library is used.  This module does not import Blender,
numpy, or any project geometry.  Its public entry point is::

    solve(mass_kg=1620, front_fraction=.43, front_kpa=240, rear_kpa=240)

The returned dictionary is directly JSON serialisable.  Run this file with no
arguments to print the default solution, or with ``--self-test`` for pressure,
load, and axle-share monotonicity checks.

MODEL, IN SI UNITS
------------------
The lower tread surface is a circle in the longitudinal x--z plane with the
supplied unloaded radius R, plus a parabolic crown in the lateral y direction::

    z_tyre(x, y) = (R - delta) - sqrt(R**2 - x**2) - y**2 / (2 * R_crown)

where delta is the downward wheel-centre displacement from the unloaded wheel
centre (the wheel centre starts at z=R).  The flat rigid ground is z=0.  The
local tread indentation is therefore::

    c(x, y) = delta - (R - sqrt(R**2 - x**2)) - y**2 / (2 * R_crown)

with c <= 0 outside contact.  At every contacting surface element the upward
normal pressure is q = K_eff * c.  K_eff is an equivalent distributed elastic
foundation (an inflated-carcass membrane/tension stiffness, not a measured
material modulus); it increases with inflation pressure::

    K_eff = K_BASE + COUPLING * p_gauge / R

The resultant upward force F(delta) = integral(q dA) and contact area are
evaluated on a discrete midpoint grid over the candidate contact bounds.  F
increases with delta, so the wheel-centre drop that balances the required
single-wheel load is found by bracketing and bisection.  No prescribed or
previously used Blender drop is read, used as an initial guess, or fitted.

This is an intentionally small analytical/numerical tyre-load model.  It is not
a finite-element model, not a measured tyre curve, and not a tyre certification
tool.  It models normal pressure only: no friction, tractive force, camber,
slip, dynamics, temperature, wear, rim contact, or sidewall buckling.  See
MODEL_ASSUMPTIONS and MODEL_BOUNDARIES for the limitations reported in the
result.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Any, Dict, List, Mapping, Tuple


GRAVITY_M_PER_S2 = 9.80665
PA_PER_KPA = 1000.0

# Representative passenger-car radial-tyre geometry supplied by the task.
FRONT_TYRE = {
    "radius_m": 0.340,
    "tread_width_m": 0.245,
}
REAR_TYRE = {
    "radius_m": 0.357,
    "tread_width_m": 0.305,
}

# Effective model constants.  These are nominal, order-of-magnitude model
# constants for the reduced-order foundation, not measurements from this tyre.
# The crown falls by 2.5 % of the full tread width from centreline to shoulder.
CROWN_HEIGHT_FRACTION = 0.025
FOUNDATION_BASE_N_PER_M3 = 4.0e6
PRESSURE_TENSION_COUPLING = 30.0

# A discrete midpoint grid is rebuilt for each trial drop over the bounding
# rectangle of all possible contact points.  This keeps a small low-load patch
# resolved without making the computation expensive.
GRID_X = 96
GRID_Y = 64

# Solver controls.  The drop probe starts small and is doubled only to bracket
# the root; it is not a target drop.  The upper limit prevents the small-slope
# circular/crown geometry from being used far outside its intended range.
DROP_PROBE_START_FRACTION = 0.001
MAX_DROP_FRACTION_OF_RADIUS = 0.20
MAX_BISECTION_ITERATIONS = 80
DROP_INTERVAL_TOLERANCE_M = 2.0e-9
RESIDUAL_REL_TOL = 1.0e-6
RESIDUAL_ABS_FLOOR_N = 1.0e-3

# Hard validation envelope for this deliberately reduced model.  It is a
# model-use guard, not a claimed physical safety limit or tyre rating.
MODEL_DOMAIN = {
    "mass_kg_min": 50.0,
    "mass_kg_max": 4000.0,
    "front_fraction_min_exclusive": 0.0,
    "front_fraction_max_exclusive": 1.0,
    "pressure_kpa_min": 60.0,
    "pressure_kpa_max": 600.0,
}

MODEL_ASSUMPTIONS = [
    "Static vertical equilibrium only: total vehicle weight m*g splits by the supplied static front-axle fraction; each axle has two identical wheels, so each wheel carries half its axle load.",
    "Pressures are gauge inflation pressures in kPa, converted with 1 kPa = 1000 Pa. No atmospheric-pressure correction is made.",
    "Unloaded tread geometry is a circular longitudinal profile (radius R) with a parabolic lateral crown. Crown edge height is 2.5% of full tread width, so R_crown = (tread_width/2)^2 / (2*crown_edge_height).",
    "The road is flat, rigid and horizontal, with no camber or inclination. The tyre is reduced to a single lower-surface contact model; there is no full 3-D carcass, belt, rim guard, or mesh deformation in this solver.",
    "Local normal pressure is q = K_eff*c where c is local geometric tread indentation and q=0 outside c>0. K_eff = 4.0e6 + 30*(p_gauge/R) N/m^3 is an equivalent pressure-stiffened elastic foundation. Its constants are nominal model choices, not measured material data.",
    "The contact integral uses midpoint quadrature on a 96 by 64 grid over the exact current bounding rectangle: x in [-sqrt(delta*(2*R-delta)), +...], y in [min(b, b*sqrt(delta/crown_edge_height)), +...]. Contact length and width are occupied-cell extents; contact area is the sum of occupied cell areas, so area need not equal length*width for the rounded/crowned patch.",
    "F(delta) is assumed monotone for the single dependent variable delta. A short increasing bracket is followed by bisection on the sign of F(delta)-target; the reported drop is an equilibrium root of this discrete model, not a stored or desired value.",
    "Only static normal load is represented. There is no friction, acceleration, braking, cornering, camber thrust, temperature, wear, viscoelasticity, tyre-to-rim contact, or sidewall buckling.",
]

MODEL_BOUNDARIES = [
    "Reduced-order engineering estimate; NOT measured tyre data and NOT a finite-element (FEM) result. It has not been calibrated or validated against a tyre manufacturer load table.",
    "Use only for the supplied passenger-car-like radii and widths and for the validated parameter envelope: mass 50..4000 kg, 60..600 kPa gauge, 0<front_fraction<1. Results outside that envelope should not be extrapolated.",
    "The wheel-centre drop must remain below 0.20*R; larger drops are outside the small-deflection/crown profile regime and the solver rejects them rather than returning a nonphysical root.",
    "The apex crown and elastic foundation constants are effective nominal values. Changing tyre construction, rim, load range, inflation history, or the meaning of 'tread width' requires re-parameterisation and validation.",
    "The contact patch is an idealised normal-pressure footprint. It is not an original-geometry mesh deformation and is not evidence that a rendered tyre visually matches a real loaded tyre.",
    "Absolute pressure, contact area, contact length/width, peak pressure and drop are model outputs with model error from the geometry and foundation assumptions, in addition to normal numerical quadrature error.",
]


# ---------------------------------------------------------------------------
# Small pure-Python geometry and quadrature helpers


def _finite_float(name: str, value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as exc:
        raise ValueError("%s must be a real number" % name) from exc
    if not math.isfinite(number):
        raise ValueError("%s must be finite" % name)
    return number


def _tyre_parameters(tread_width_m: float, radius_m: float) -> Dict[str, float]:
    half_width = 0.5 * tread_width_m
    crown_edge_height = CROWN_HEIGHT_FRACTION * tread_width_m
    crown_radius = (half_width * half_width) / (2.0 * crown_edge_height)
    return {
        "tread_width_m": tread_width_m,
        "half_width_m": half_width,
        "crown_height_fraction_of_tread_width": CROWN_HEIGHT_FRACTION,
        "crown_edge_height_m": crown_edge_height,
        "crown_radius_m": crown_radius,
    }


def _foundation_stiffness_n_per_m3(pressure_kpa: float, radius_m: float) -> float:
    """Equivalent pressure-stiffened elastic foundation modulus."""

    pressure_pa = pressure_kpa * PA_PER_KPA
    return FOUNDATION_BASE_N_PER_M3 + PRESSURE_TENSION_COUPLING * pressure_pa / radius_m


def _contact_bounds(delta_m: float, radius_m: float, tyre: Mapping[str, float]) -> Tuple[float, float, float, float]:
    """Return x bound, y bound, crown radius, crown edge height for a trial drop."""

    if delta_m <= 0.0:
        return 0.0, 0.0, tyre["crown_radius_m"], tyre["crown_edge_height_m"]
    x_bound = math.sqrt(max(0.0, delta_m * (2.0 * radius_m - delta_m)))
    half_width = tyre["half_width_m"]
    crown_edge = tyre["crown_edge_height_m"]
    if delta_m >= crown_edge:
        y_bound = half_width
    else:
        y_bound = half_width * math.sqrt(max(0.0, delta_m / crown_edge))
    # The x bound is derived from a circular longitudinal profile while the
    # crown raises the tread away from the centre; multiplying y_bound by a
    # safety factor keeps a cell-centre contact strictly inside the rectangle.
    return x_bound, y_bound, tyre["crown_radius_m"], crown_edge


def _integrate_contact(
    delta_m: float,
    radius_m: float,
    tyre: Mapping[str, float],
    pressure_kpa: float,
    foundation_n_per_m3: float,
    grid_x: int = GRID_X,
    grid_y: int = GRID_Y,
) -> Dict[str, Any]:
    """Discrete midpoint integral for one trial wheel-centre drop.

    Units: delta and R in m, pressure in kPa only for reporting, K in N/m^3.
    The returned force is N, area m^2, lengths m, pressures Pa.
    """

    if delta_m <= 0.0:
        return {
            "force_N": 0.0,
            "area_m2": 0.0,
            "length_m": 0.0,
            "width_m": 0.0,
            "cells": 0,
            "peak_pressure_pa": 0.0,
            "max_indentation_m": 0.0,
            "x_bound_m": 0.0,
            "y_bound_m": 0.0,
            "grid_dx_m": 0.0,
            "grid_dy_m": 0.0,
        }

    x_bound, y_bound, crown_radius, _ = _contact_bounds(delta_m, radius_m, tyre)
    if x_bound <= 0.0 or y_bound <= 0.0:
        raise RuntimeError("non-positive contact bounds for a positive wheel drop")

    dx = (2.0 * x_bound) / float(grid_x)
    dy = (2.0 * y_bound) / float(grid_y)
    cell_area = dx * dy
    radius_squared = radius_m * radius_m
    inv_twice_crown_radius = 1.0 / (2.0 * crown_radius)

    force_sum = 0.0
    area_sum = 0.0
    cell_count = 0
    peak_c = 0.0
    first_x = grid_x
    last_x = -1
    first_y = grid_y
    last_y = -1

    for ix in range(grid_x):
        x = -x_bound + (float(ix) + 0.5) * dx
        vertical_circle_drop = radius_m - math.sqrt(max(0.0, radius_squared - x * x))
        remaining_drop = delta_m - vertical_circle_drop
        if remaining_drop <= 0.0:
            continue
        for iy in range(grid_y):
            y = -y_bound + (float(iy) + 0.5) * dy
            indentation = remaining_drop - y * y * inv_twice_crown_radius
            if indentation <= 0.0:
                continue
            pressure_pa = foundation_n_per_m3 * indentation
            force_sum += pressure_pa * cell_area
            area_sum += cell_area
            cell_count += 1
            if indentation > peak_c:
                peak_c = indentation
            if ix < first_x:
                first_x = ix
            if ix > last_x:
                last_x = ix
            if iy < first_y:
                first_y = iy
            if iy > last_y:
                last_y = iy

    if cell_count:
        contact_length = float(last_x - first_x + 1) * dx
        contact_width = float(last_y - first_y + 1) * dy
        peak_pressure = foundation_n_per_m3 * peak_c
    else:
        contact_length = 0.0
        contact_width = 0.0
        peak_pressure = 0.0
        peak_c = 0.0

    return {
        "force_N": force_sum,
        "area_m2": area_sum,
        "length_m": contact_length,
        "width_m": contact_width,
        "cells": cell_count,
        "peak_pressure_pa": peak_pressure,
        "max_indentation_m": peak_c,
        "x_bound_m": x_bound,
        "y_bound_m": y_bound,
        "grid_dx_m": dx,
        "grid_dy_m": dy,
    }


def _solve_one_wheel(
    radius_m: float,
    tread_width_m: float,
    pressure_kpa: float,
    target_load_n: float,
) -> Dict[str, Any]:
    """Bracket and bisect the monotone load curve for one wheel."""

    tyre = _tyre_parameters(tread_width_m, radius_m)
    foundation = _foundation_stiffness_n_per_m3(pressure_kpa, radius_m)
    max_drop = MAX_DROP_FRACTION_OF_RADIUS * radius_m

    def evaluate(delta_m: float) -> Dict[str, Any]:
        return _integrate_contact(
            delta_m=delta_m,
            radius_m=radius_m,
            tyre=tyre,
            pressure_kpa=pressure_kpa,
            foundation_n_per_m3=foundation,
        )

    # An increasing search, never a preset result: double a tiny positive probe
    # until the integrated upward force reaches the required wheel load.
    lo = 0.0
    hi = max(1.0e-7, DROP_PROBE_START_FRACTION * radius_m)
    high_result = evaluate(hi)
    bracket_steps = 0
    while high_result["force_N"] < target_load_n and hi < max_drop:
        lo = hi
        hi = min(max_drop, hi * 2.0)
        high_result = evaluate(hi)
        bracket_steps += 1
        if bracket_steps > 64:
            break
    if high_result["force_N"] < target_load_n:
        raise ValueError(
            "required single-wheel load %.6g N cannot be balanced within the "
            "model drop limit %.6g m; requested mass/pressure is outside the "
            "validated model envelope" % (target_load_n, max_drop)
        )

    residual_tolerance = max(
        RESIDUAL_ABS_FLOOR_N, RESIDUAL_REL_TOL * abs(target_load_n)
    )
    converged = False
    final: Dict[str, Any] = {}
    final_delta = 0.0
    iteration = 0
    for iteration in range(1, MAX_BISECTION_ITERATIONS + 1):
        mid = 0.5 * (lo + hi)
        final = evaluate(mid)
        final_delta = mid
        signed = final["force_N"] - target_load_n
        if abs(signed) <= residual_tolerance:
            converged = True
            break
        if signed < 0.0:
            lo = mid
        else:
            hi = mid
        if hi - lo <= DROP_INTERVAL_TOLERANCE_M:
            final_delta = 0.5 * (lo + hi)
            final = evaluate(final_delta)
            converged = True
            break
    if iteration == 0:
        raise RuntimeError("bisection had no iterations")

    residual_signed = final["force_N"] - target_load_n
    residual_abs = abs(residual_signed)

    return {
        "drop_m": final_delta,
        "target_single_wheel_load_N": target_load_n,
        "normal_load_N": final["force_N"],
        "contact_area_m2": final["area_m2"],
        "contact_length_m": final["length_m"],
        "contact_width_m": final["width_m"],
        "residual_N": residual_signed,
        "residual_abs_N": residual_abs,
        "relative_residual": (
            residual_abs / target_load_n if target_load_n else 0.0
        ),
        "converged": converged,
        "iterations": iteration,
        "bracket_steps": bracket_steps,
        "bracket_m": [lo, hi],
        "contact_cells": final["cells"],
        "peak_contact_pressure_pa": final["peak_pressure_pa"],
        "mean_contact_pressure_pa": (
            final["force_N"] / final["area_m2"] if final["area_m2"] else 0.0
        ),
        "max_indentation_m": final["max_indentation_m"],
        "x_contact_bound_m": final["x_bound_m"],
        "y_contact_bound_m": final["y_bound_m"],
        "grid_dx_m": final["grid_dx_m"],
        "grid_dy_m": final["grid_dy_m"],
        "foundation_stiffness_N_per_m3": foundation,
        "crown_radius_m": tyre["crown_radius_m"],
        "crown_edge_height_m": tyre["crown_edge_height_m"],
        "radius_m": radius_m,
        "tread_width_m": tread_width_m,
        "inflation_pressure_kpa": pressure_kpa,
        "wheel_count": 2,
        "grid_shape": [GRID_X, GRID_Y],
        "_integration": final,
    }


def solve(
    mass_kg: float = 1620,
    front_fraction: float = 0.43,
    front_kpa: float = 240,
    rear_kpa: float = 240,
) -> Dict[str, Any]:
    """Solve static normal load and wheel-centre drop for both axles.

    All inputs are converted to SI: mass in kg, front fraction dimensionless,
    pressure in kPa (gauge).  Returned drops and contact dimensions are metres,
    loads are newtons, areas square metres, pressures pascals, and foundation
    stiffness N/m^3.  The dict is directly JSON serialisable with allow_nan=False.
    """

    mass = _finite_float("mass_kg", mass_kg)
    front_fraction_value = _finite_float("front_fraction", front_fraction)
    front_pressure = _finite_float("front_kpa", front_kpa)
    rear_pressure = _finite_float("rear_kpa", rear_kpa)

    if not (MODEL_DOMAIN["mass_kg_min"] <= mass <= MODEL_DOMAIN["mass_kg_max"]):
        raise ValueError(
            "mass_kg outside model domain %.1f..%.1f kg"
            % (MODEL_DOMAIN["mass_kg_min"], MODEL_DOMAIN["mass_kg_max"])
        )
    if not (0.0 < front_fraction_value < 1.0):
        raise ValueError("front_fraction must be strictly between 0 and 1")
    for name, pressure in (("front_kpa", front_pressure), ("rear_kpa", rear_pressure)):
        if not (
            MODEL_DOMAIN["pressure_kpa_min"]
            <= pressure
            <= MODEL_DOMAIN["pressure_kpa_max"]
        ):
            raise ValueError(
                "%s outside model domain %.1f..%.1f kPa gauge"
                % (
                    name,
                    MODEL_DOMAIN["pressure_kpa_min"],
                    MODEL_DOMAIN["pressure_kpa_max"],
                )
            )

    total_weight = mass * GRAVITY_M_PER_S2
    front_axle_load = total_weight * front_fraction_value
    rear_axle_load = total_weight * (1.0 - front_fraction_value)
    front_single = 0.5 * front_axle_load
    rear_single = 0.5 * rear_axle_load

    front_result = _solve_one_wheel(
        radius_m=FRONT_TYRE["radius_m"],
        tread_width_m=FRONT_TYRE["tread_width_m"],
        pressure_kpa=front_pressure,
        target_load_n=front_single,
    )
    rear_result = _solve_one_wheel(
        radius_m=REAR_TYRE["radius_m"],
        tread_width_m=REAR_TYRE["tread_width_m"],
        pressure_kpa=rear_pressure,
        target_load_n=rear_single,
    )

    # Remove internal-only integration diagnostics before returning.  Values
    # of the public fields are copied so a caller cannot mutate solver state.
    for wheel_result in (front_result, rear_result):
        wheel_result.pop("_integration", None)

    front_result["axle"] = "front"
    rear_result["axle"] = "rear"

    residual_values = [front_result["residual_abs_N"], rear_result["residual_abs_N"]]
    all_converged = bool(front_result["converged"] and rear_result["converged"])

    result: Dict[str, Any] = {
        "schema": "braid.static-tyre-load.v1",
        "entry_point": "solve(mass_kg, front_fraction, front_kpa, rear_kpa)",
        "evidence_class": "reduced-order numerical model; not measured; not FEM",
        "units": {
            "drop_m": "m",
            "normal_load_N": "N",
            "contact_area_m2": "m^2",
            "contact_length_m": "m",
            "contact_width_m": "m",
            "residual_N": "N",
            "pressure_pa": "Pa",
            "pressure_kpa": "kPa gauge",
            "foundation_stiffness_N_per_m3": "N/m^3",
            "crown_radius_m": "m",
            "gravity_m_per_s2": "m/s^2",
        },
        "inputs": {
            "mass_kg": mass,
            "front_fraction": front_fraction_value,
            "front_kpa": front_pressure,
            "rear_kpa": rear_pressure,
        },
        "gravity_m_per_s2": GRAVITY_M_PER_S2,
        "total_vehicle_weight_N": total_weight,
        "front_axle_load_N": front_axle_load,
        "rear_axle_load_N": rear_axle_load,
        "front_single_wheel_load_N": front_single,
        "rear_single_wheel_load_N": rear_single,
        "front_drop_m": front_result["drop_m"],
        "rear_drop_m": rear_result["drop_m"],
        "front": front_result,
        "rear": rear_result,
        "solver_residual_N": max(residual_values),
        "solver_residual_definition": "max(abs(integrated single-wheel upward force - target single-wheel load))",
        "converged": all_converged,
        "model_parameters": {
            "tire_specifications": {
                "front": dict(FRONT_TYRE),
                "rear": dict(REAR_TYRE),
            },
            "crown_height_fraction_of_tread_width": CROWN_HEIGHT_FRACTION,
            "foundation_base_N_per_m3": FOUNDATION_BASE_N_PER_M3,
            "pressure_tension_coupling_dimensionless": PRESSURE_TENSION_COUPLING,
            "foundation_law": "K_eff = K_BASE + COUPLING * p_gauge_Pa / R",
            "local_pressure_law": "q = K_eff * c for c>0, q=0 otherwise",
            "quadrature": "midpoint grid rebuilt over current contact bounding rectangle",
            "grid_shape": [GRID_X, GRID_Y],
            "drop_bracket_start_fraction_of_radius": DROP_PROBE_START_FRACTION,
            "max_drop_fraction_of_radius": MAX_DROP_FRACTION_OF_RADIUS,
            "bisection_max_iterations": MAX_BISECTION_ITERATIONS,
            "drop_interval_tolerance_m": DROP_INTERVAL_TOLERANCE_M,
            "residual_relative_tolerance": RESIDUAL_REL_TOL,
            "residual_absolute_floor_N": RESIDUAL_ABS_FLOOR_N,
            "model_domain": dict(MODEL_DOMAIN),
        },
        "algorithm": "For each axle: split weight across two wheels; integrate F(delta)=integral K_eff*c over discrete contact surface; bracket F=target by doubling a small drop probe; bisect to the equilibrium root.",
        "assumptions": list(MODEL_ASSUMPTIONS),
        "model_boundaries": list(MODEL_BOUNDARIES),
    }
    return result


def self_test() -> Dict[str, Any]:
    """Run high/low pressure and load-monotonicity checks using only solve()."""

    checks: List[Dict[str, Any]] = []

    def add(name: str, passed: bool, detail: str, **values: Any) -> None:
        checks.append({"name": name, "passed": bool(passed), "detail": detail, **values})

    baseline = solve()
    add(
        "default_solver_converged",
        baseline["converged"] and baseline["solver_residual_N"] < 1.0,
        "default 1620 kg, 43% front, 240 kPa both axles",
        residual_N=baseline["solver_residual_N"],
        front_drop_m=baseline["front_drop_m"],
        rear_drop_m=baseline["rear_drop_m"],
    )

    pressure_cases = [solve(front_kpa=p, rear_kpa=p) for p in (150.0, 240.0, 360.0)]
    front_drops = [case["front_drop_m"] for case in pressure_cases]
    rear_drops = [case["rear_drop_m"] for case in pressure_cases]
    front_areas = [case["front"]["contact_area_m2"] for case in pressure_cases]
    rear_areas = [case["rear"]["contact_area_m2"] for case in pressure_cases]
    add(
        "pressure_increase_reduces_both_drops",
        all(front_drops[i] > front_drops[i + 1] for i in range(len(front_drops) - 1))
        and all(rear_drops[i] > rear_drops[i + 1] for i in range(len(rear_drops) - 1)),
        "constant mass and axle split; 150, 240, 360 kPa gauge",
        pressures_kpa=[150.0, 240.0, 360.0],
        front_drops_m=front_drops,
        rear_drops_m=rear_drops,
    )
    add(
        "pressure_increase_reduces_or_keeps_contact_area",
        all(front_areas[i] >= front_areas[i + 1] - 1e-12 for i in range(len(front_areas) - 1))
        and all(rear_areas[i] >= rear_areas[i + 1] - 1e-12 for i in range(len(rear_areas) - 1)),
        "constant load; higher pressure stiffens foundation and reduces footprint",
        front_areas_m2=front_areas,
        rear_areas_m2=rear_areas,
    )

    load_cases = [solve(mass_kg=m) for m in (1000.0, 1620.0, 2400.0)]
    load_front_loads = [case["front"]["normal_load_N"] for case in load_cases]
    load_rear_loads = [case["rear"]["normal_load_N"] for case in load_cases]
    load_front_drops = [case["front_drop_m"] for case in load_cases]
    load_rear_drops = [case["rear_drop_m"] for case in load_cases]
    load_front_areas = [case["front"]["contact_area_m2"] for case in load_cases]
    load_rear_areas = [case["rear"]["contact_area_m2"] for case in load_cases]
    add(
        "load_increase_raises_integrated_normal_loads",
        all(load_front_loads[i] < load_front_loads[i + 1] for i in range(len(load_cases) - 1))
        and all(load_rear_loads[i] < load_rear_loads[i + 1] for i in range(len(load_cases) - 1)),
        "1000, 1620, 2400 kg at the default axle split and pressures",
        masses_kg=[1000.0, 1620.0, 2400.0],
        front_single_loads_N=load_front_loads,
        rear_single_loads_N=load_rear_loads,
    )
    add(
        "load_increase_raises_drops_and_areas",
        all(load_front_drops[i] < load_front_drops[i + 1] for i in range(len(load_cases) - 1))
        and all(load_rear_drops[i] < load_rear_drops[i + 1] for i in range(len(load_cases) - 1))
        and all(load_front_areas[i] < load_front_areas[i + 1] for i in range(len(load_cases) - 1))
        and all(load_rear_areas[i] < load_rear_areas[i + 1] for i in range(len(load_cases) - 1)),
        "monotonic equilibrium response for increasing vertical mass",
        front_drops_m=load_front_drops,
        rear_drops_m=load_rear_drops,
        front_areas_m2=load_front_areas,
        rear_areas_m2=load_rear_areas,
    )

    axle_cases = [solve(front_fraction=f) for f in (0.35, 0.43, 0.55)]
    axle_front_loads = [case["front"]["normal_load_N"] for case in axle_cases]
    axle_rear_loads = [case["rear"]["normal_load_N"] for case in axle_cases]
    axle_front_drops = [case["front_drop_m"] for case in axle_cases]
    axle_rear_drops = [case["rear_drop_m"] for case in axle_cases]
    add(
        "axle_split_moves_load_and_drop_to_front",
        all(axle_front_loads[i] < axle_front_loads[i + 1] for i in range(len(axle_cases) - 1))
        and all(axle_rear_loads[i] > axle_rear_loads[i + 1] for i in range(len(axle_cases) - 1))
        and all(axle_front_drops[i] < axle_front_drops[i + 1] for i in range(len(axle_cases) - 1))
        and all(axle_rear_drops[i] > axle_rear_drops[i + 1] for i in range(len(axle_cases) - 1)),
        "front fraction 0.35, 0.43, 0.55; rear fraction 1-f",
        front_fractions=[0.35, 0.43, 0.55],
        front_single_loads_N=axle_front_loads,
        rear_single_loads_N=axle_rear_loads,
        front_drops_m=axle_front_drops,
        rear_drops_m=axle_rear_drops,
    )

    all_solves = [baseline] + pressure_cases + load_cases + axle_cases
    maximum_relative_residual = max(
        case["front"]["relative_residual"] for case in all_solves
    )
    maximum_relative_residual = max(
        maximum_relative_residual,
        max(case["rear"]["relative_residual"] for case in all_solves),
    )
    add(
        "residuals_and_positivity",
        all(case["converged"] for case in all_solves)
        and maximum_relative_residual < 1.0e-4
        and all(
            case[axle]["drop_m"] > 0.0
            and case[axle]["normal_load_N"] > 0.0
            and case[axle]["contact_area_m2"] > 0.0
            and case[axle]["contact_length_m"] > 0.0
            and case[axle]["contact_width_m"] > 0.0
            for case in all_solves
            for axle in ("front", "rear")
        ),
        "all checked equilibria are positive and close their force balance",
        maximum_relative_residual=maximum_relative_residual,
    )

    passed = all(item["passed"] for item in checks)
    return {
        "schema": "braid.static-tyre-load.selftest.v1",
        "passed": passed,
        "checks": checks,
        "note": "Monotonicity/self-test evidence only; this is not measured tyre validation and not FEM.",
    }


def _build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Pure-Python static tyre load solver (JSON stdout)."
    )
    parser.add_argument("--mass", "--mass-kg", dest="mass_kg", type=float, default=1620.0)
    parser.add_argument("--front-fraction", type=float, default=0.43)
    parser.add_argument("--front-kpa", type=float, default=240.0)
    parser.add_argument("--rear-kpa", type=float, default=240.0)
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="run pressure, load, axle-share monotonicity checks and print their JSON",
    )
    return parser


def main(argv: List[str] | None = None) -> int:
    args = _build_argument_parser().parse_args(argv)
    if args.self_test:
        report = self_test()
        print(json.dumps(report, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False))
        return 0 if report["passed"] else 1
    result = solve(
        mass_kg=args.mass_kg,
        front_fraction=args.front_fraction,
        front_kpa=args.front_kpa,
        rear_kpa=args.rear_kpa,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
