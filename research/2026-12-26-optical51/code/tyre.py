"""Quasi-static reduced-order tyre model for a single statically loaded wheel.

Frame and units
---------------
Local vehicle coordinates are right-handed metres: X lateral (the axle is
parallel to X), Y up, Z forward.  ``center`` passed to :func:`deform` is the
*unloaded* wheel centre; the road is the horizontal plane tangent to the
undeformed tread, i.e. it passes through ``center - (0, radius, 0)``.

Model
-----
The carcass is a ring of radial (Winkler) springs, sampled around the
circumference and across the tread by lateral strips (Gauss-Legendre nodes).
For a wheel centre sink ``s`` the centre height above the road is
``h = radius - s`` and a spring at circumferential angle ``theta`` (0 at the
bottom, positive towards +Z) and lateral position ``x`` has unloaded outer
radius

    r_out(x) = radius - x**2 / (2 * crown_radius).

The parabolic crown gives the lateral crown drop ``0.03 * width`` at the
shoulders.  The vertical penetration of a node is

    delta_v = max(0, r_out(x) * cos(theta) - h).

Every penetrating spring carries the internal-pressure contact stress plus a
carcass spring stress,

    sigma = pressure + k_carcass * delta_v,

with ``k_carcass = 0.25 * pressure / (0.02 * radius)`` (inflation-scaled
areal stiffness).  The unilateral contact set is exactly the region with
``delta_v > 0``.  For each lateral strip the circumferential spring law is
integrated in closed form between ``+/- theta_c(x)``; the width integral is
done by Gauss-Legendre quadrature.  (That is the continuum limit of the
circumferential discrete-spring ring and avoids the small force jump that a
coarse active set would produce.  A separate ``n_theta x n_x`` discrete bed
is evaluated at equilibrium for the active-spring diagnostics.)

The vertical resultant

    F(s) = integral of sigma * cos(theta) over the contact patch

is monotone in ``s``; the equilibrium sink is found by bisection so that
``F(s) == force_n``.  The rim is a rigid body: it only translates down by
``s``.  Contact length is the fore-aft chord at the wheel centre plane,
contact width is the lateral extent at the bottom, and the lateral bulge is
the growth of the section width produced by the loaded sidewalls.  The latter
is a capped power-law reduced model (sink / sidewall height, weak pressure
dependence) rather than a membrane solution.

Coordinate mapping of :func:`deform`
------------------------------------
For every point we form its lateral offset ``dx = x - center_x``, its radial
distance ``rho`` from the axle in the Y-Z plane and its angle ``theta``.
Points with ``rho <= rim`` (rim, hub, spokes) receive only the rigid sink
translation.  Points between the rim and the outer surface receive a radial
compression that is linear from zero at the rim to the solved tread
compression at the outer surface; angle and lateral offset are preserved.
The outer surface in the contact region lands on the road.  In addition the
lateral offset is scaled by ``1 + (bulge/width) * cos(theta)**2 * t``, where
``t`` is the through-thickness fraction (0 on the rim, 1 at the tread), so
the section widens at the bottom while the rim is untouched.  The mapping is
symmetric fore-aft and left-right and returns a new float64 array.

Boundary of validity
--------------------
This is a quasi-static, vertical-load-only, reduced-order model.  It has no
dynamics, rolling, slip, lateral/shear force, camber, toe, temperature,
viscoelasticity, tread pattern, pressure rise with volume change, rim
compliance, or pressure distribution smoothing.  The radial springs are
linear and the crown is parabolic; the three coefficients above are
illustrative and are not calibrated to a particular tyre.  The model stops
when the sink reaches the rim radius minus the rim clearance, because the rim
must not touch or be flattened.  Use it for load-dependent shape changes and
clearance estimates in a scene, not as a tyre design or certification tool.

Validation (run this file): a 0.32 m radius, 0.225 m wide tyre at 220 and
250 kPa, with axle loads 12 kN and 16 kN split over four wheels.  Sink rises
with load and falls with pressure; patch length/width rise monotonically;
the rim stays rigid and the deformed tread never crosses the road.
"""
from __future__ import annotations

import math
from collections.abc import Mapping

import numpy as np

__all__ = ["load_curve", "deform"]

MODEL = "circumferential-winkler-v1"

N_THETA = 1024                 # circumferential stations of the diagnostic bed
N_X = 256                      # lateral Gauss nodes / diagnostic bed strips
CROWN_DROP_FRACTION = 0.03     # shoulder crown drop as a fraction of width
CARCASS_STIFFNESS_FRACTION = 0.25
REFERENCE_STRAIN = 0.02        # reference compression as a fraction of radius
DEFAULT_RIM_FRACTION = 0.68
BULGE_COEFFICIENT = 0.35
BULGE_EXPONENT = 0.75
BULGE_PRESSURE_EXPONENT = 0.15
BULGE_CAP_FRACTION = 0.08
PRESSURE_REFERENCE_KPA = 200.0


def _crown_radius(width: float) -> float:
    """Radius of the parabolic tread crown for a section width."""
    return width / (8.0 * CROWN_DROP_FRACTION)


def _lateral_bulge(radius: float, width: float, rim: float, pressure_kpa: float,
                   sink: float) -> float:
    """Total section-width increase (both sidewalls), a capped reduced law."""
    if sink <= 0.0:
        return 0.0
    sidewall = max(radius - rim, 1e-9)
    ratio = min(sink / sidewall, 1.0)
    p_ratio = max(pressure_kpa, 1e-6) / PRESSURE_REFERENCE_KPA
    value = BULGE_COEFFICIENT * width * ratio ** BULGE_EXPONENT * p_ratio ** BULGE_PRESSURE_EXPONENT
    return float(min(value, BULGE_CAP_FRACTION * width))


def _field(solution, name, default=None):
    if isinstance(solution, Mapping):
        return solution.get(name, default)
    return getattr(solution, name, default)


def _finite(name: str, value: float) -> float:
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite")
    return value


def load_curve(radius, width, pressure_kpa, force_n, *, rim=None,
               crown_radius=None, n_theta=N_THETA, n_x=N_X):
    """Return the static equilibrium of a tyre under a vertical wheel load.

    Parameters
    ----------
    radius, width : float
        Undeformed outer radius and section width in metres.
    pressure_kpa : float
        Cold internal inflation pressure in kPa, applied uniformly as contact
        pressure (the pressure is constant for the whole solve).
    force_n : float
        Vertical wheel load in newtons.  This is the axle load share carried
        by this one wheel.
    rim, crown_radius, n_theta, n_x : optional
        Rigid rim radius, tread crown radius and spring-grid resolution.
        ``rim`` defaults to 0.68 * radius; it is stored in the solution and
        also bounds the allowed sink (the rim must stay off the road).

    Returns
    -------
    dict
        Mandatory entries: ``sink`` (m, wheel-centre descent with respect to
        the unloaded wheel), ``force`` (applied N) and ``length`` (m,
        fore-aft contact length at the centre plane).  The remaining entries
        are diagnostics: ``width``/``contact_width``, ``contact_length``,
        ``deformation``, ``loaded_radius``, ``ground_clearance``,
        (``ground_clearance`` is the minimum rim-to-road distance
        ``radius - sink - rim``),
        ``lateral_bulge``, ``lateral_bulge_per_side``, ``loaded_section_width``,
        ``contact_area``, ``mean_contact_pressure_pa``,
        ``peak_contact_pressure_pa``, ``vertical_stiffness_n_per_m``,
        ``theta_contact``, ``crown_radius``, ``carcass_stiffness_pa_per_m``,
        ``force_reaction_n``, ``force_residual`` and the grid/parameters.
        The same dict can be passed as ``solution`` to :func:`deform`.
    """
    R = _finite("radius", radius)
    W = _finite("width", width)
    p_kpa = _finite("pressure_kpa", pressure_kpa)
    F = _finite("force_n", force_n)
    if R <= 0.0 or W <= 0.0:
        raise ValueError("radius and width must be positive")
    if p_kpa <= 0.0:
        raise ValueError("pressure_kpa must be positive")
    if F < 0.0:
        raise ValueError("force_n must be non-negative")

    if rim is None:
        rim = DEFAULT_RIM_FRACTION * R
    rim = _finite("rim", rim)
    if not (0.0 < rim < R):
        raise ValueError("rim must lie strictly between 0 and radius")
    if crown_radius is None:
        crown_radius = _crown_radius(W)
    crown_radius = _finite("crown_radius", crown_radius)
    if crown_radius <= 0.0 or crown_radius < (0.5 * W) ** 2 / (2.0 * R):
        raise ValueError("crown_radius is too small: shoulder radius must stay positive")
    if int(n_theta) < 8 or int(n_x) < 2:
        raise ValueError("grid needs n_theta >= 8 and n_x >= 2")
    n_theta, n_x = int(n_theta), int(n_x)

    pressure = p_kpa * 1000.0
    k_carcass = CARCASS_STIFFNESS_FRACTION * pressure / (REFERENCE_STRAIN * R)

    sink_max = R - rim

    # Width quadrature of the laterally continuous spring bed.  For every
    # lateral strip the circumferential springs from -theta_c to +theta_c are
    # integrated in closed form (the continuum limit of a discrete ring).
    gx, gw = np.polynomial.legendre.leggauss(n_x)
    xs = 0.5 * W * gx
    wx = 0.5 * W * gw
    rout_strip = R - xs * xs / (2.0 * crown_radius)

    def strip_fields(s):
        h = R - s
        u = np.clip(h / rout_strip, -1.0, 1.0)
        theta_c = np.arccos(u)
        sin_c = np.sqrt(np.maximum(1.0 - u * u, 0.0))
        # pressure contribution, then the radial carcass-spring contribution
        f_p = pressure * 2.0 * rout_strip * sin_c
        f_k = k_carcass * rout_strip * (
            rout_strip * (theta_c + sin_c * u) - 2.0 * h * sin_c
        )
        area_density = 2.0 * rout_strip * theta_c
        return f_p + f_k, area_density

    def reaction(s):
        f, _ = strip_fields(s)
        return float(np.dot(wx, f))

    if F == 0.0:
        sink = 0.0
        reaction_n = 0.0
    else:
        f_hi = reaction(sink_max)
        if F > f_hi:
            raise ValueError(
                "requested force exceeds the static capacity before the rim "
                f"reaches the road ({f_hi:.1f} N at sink {sink_max:.4f} m)"
            )
        lo, hi = 0.0, sink_max
        for _ in range(72):
            mid = 0.5 * (lo + hi)
            if reaction(mid) < F:
                lo = mid
            else:
                hi = mid
        sink = 0.5 * (lo + hi)
        reaction_n = reaction(sink)

    h = R - sink
    cos_c = min(1.0, max(-1.0, h / R))
    theta_c = math.acos(cos_c)
    length = 2.0 * R * math.sin(theta_c)
    half_width = math.sqrt(max(0.0, 2.0 * crown_radius * sink))
    contact_width = float(min(W, 2.0 * half_width))

    _, area_density = strip_fields(sink)
    contact_area = float(np.dot(wx, area_density))
    bulge = _lateral_bulge(R, W, rim, p_kpa, sink)
    ground_clearance = R - sink - rim
    peak_pressure = pressure + k_carcass * max(sink, 0.0)

    # Independent discrete spring bed, used only for a contact-node diagnostic
    # and as a cross-check of the continuous circumferential integration.
    dtheta = 2.0 * math.pi / n_theta
    dx = W / n_x
    theta = (np.arange(n_theta, dtype=np.float64) + 0.5) * dtheta - math.pi
    x = (np.arange(n_x, dtype=np.float64) + 0.5) * dx - 0.5 * W
    th, xx = np.meshgrid(theta, x, indexing="ij")
    cos_bed = np.cos(th)
    rout_bed = R - xx * xx / (2.0 * crown_radius)
    area_bed = rout_bed * dtheta * dx
    delta_bed = rout_bed * cos_bed - h
    active_bed = delta_bed > 0.0
    if active_bed.any():
        sigma_bed = pressure + k_carcass * delta_bed[active_bed]
        force_bed = float(np.sum(sigma_bed * cos_bed[active_bed] * area_bed[active_bed]))
        area_bed_active = float(np.sum(area_bed[active_bed]))
    else:
        force_bed = 0.0
        area_bed_active = 0.0

    eps = max(1e-6, 1e-3 * max(sink, 1e-4))
    s1 = max(0.0, sink - eps)
    s2 = min(sink_max, sink + eps)
    stiffness = (reaction(s2) - reaction(s1)) / (s2 - s1) if s2 > s1 else float("nan")

    return {
        # required contract entries
        "sink": float(sink),
        "force": float(F),
        "length": float(length),
        # geometry of the contact patch
        "width": contact_width,
        "contact_length": float(length),
        "contact_width": contact_width,
        "contact_area": contact_area,
        "theta_contact": float(theta_c),
        "lateral_bulge": float(bulge),
        "lateral_bulge_per_side": float(0.5 * bulge),
        "loaded_section_width": float(W + bulge),
        "deformation": float(sink),
        "max_radial_compression": float(sink),
        "loaded_radius": float(h),
        "ground_clearance": float(ground_clearance),
        # force diagnostics
        "force_reaction_n": float(reaction_n),
        "force_residual": float(reaction_n - F),
        "force_check": float(reaction_n),
        "discrete_spring_force_n": force_bed,
        "discrete_contact_area": area_bed_active,
        "active_springs": int(active_bed.sum()),
        "spring_count": int(n_theta * n_x),
        "mean_contact_pressure_pa": float(F / contact_area) if contact_area > 0.0 else 0.0,
        "peak_contact_pressure_pa": float(peak_pressure),
        "vertical_stiffness_n_per_m": float(stiffness),
        # model parameters and discretisation
        "radius": float(R),
        "width_section": float(W),
        "width_unloaded": float(W),
        "pressure_kpa": float(p_kpa),
        "pressure_pa": float(pressure),
        "rim": float(rim),
        "crown_radius": float(crown_radius),
        "carcass_stiffness_pa_per_m": float(k_carcass),
        "carcass_stiffness_fraction": float(CARCASS_STIFFNESS_FRACTION),
        "reference_strain": float(REFERENCE_STRAIN),
        "crown_drop_fraction": float(CROWN_DROP_FRACTION),
        "bulge_coefficient": float(BULGE_COEFFICIENT),
        "bulge_exponent": float(BULGE_EXPONENT),
        "bulge_cap_fraction": float(BULGE_CAP_FRACTION),
        "n_theta": n_theta,
        "n_x": n_x,
        "rim_contact": False,
        "model": MODEL,
    }


def deform(xyz, center, radius, width, rim, solution):
    """Deform points of one wheel for a solved static equilibrium.

    Parameters
    ----------
    xyz : array_like, shape (N, 3)
        Points of this single wheel only, in the local vehicle frame.
    center : array_like, shape (3,)
        Unloaded wheel centre.  The wheel axis is parallel to X.
    radius, width, rim : float
        Undeformed outer radius, section width and rigid rim radius (m).
    solution : dict or object
        Result of :func:`load_curve` (or any mapping with at least ``sink``;
        ``pressure_kpa``, ``crown_radius`` and ``lateral_bulge`` are used
        when present, otherwise the model defaults are used).

    Returns
    -------
    numpy.ndarray, shape (N, 3), float64
        New coordinates with the rim translated rigidly down by ``sink`` and
        the carcass compressed / widened between the rim and the tread.
    """
    pts = np.asarray(xyz, dtype=np.float64)
    if pts.ndim != 2 or pts.shape[1] != 3:
        raise ValueError("xyz must have shape (N, 3)")
    if not np.all(np.isfinite(pts)):
        raise ValueError("xyz must be finite")
    c = np.asarray(center, dtype=np.float64).reshape(3)
    if not np.all(np.isfinite(c)):
        raise ValueError("center must be finite")
    R = _finite("radius", radius)
    W = _finite("width", width)
    rr = _finite("rim", rim)
    if R <= 0.0 or W <= 0.0:
        raise ValueError("radius and width must be positive")
    if not (0.0 < rr < R):
        raise ValueError("rim must lie strictly between 0 and radius")

    if solution is None:
        raise ValueError("solution is required")
    sink = _field(solution, "sink")
    if sink is None:
        raise ValueError("solution needs a 'sink' entry")
    sink = _finite("solution['sink']", sink)
    if sink < 0.0:
        raise ValueError("solution['sink'] must be non-negative")
    if sink >= R - rr:
        raise ValueError("sink reaches the rim clearance; the rim would touch the road")

    pressure_kpa = _field(solution, "pressure_kpa", PRESSURE_REFERENCE_KPA)
    pressure_kpa = _finite("solution['pressure_kpa']", pressure_kpa)
    crown_radius = _field(solution, "crown_radius", None)
    if crown_radius is None:
        crown_radius = _crown_radius(W)
    crown_radius = _finite("crown_radius", crown_radius)
    if crown_radius <= 0.0:
        raise ValueError("crown_radius must be positive")
    bulge = _field(solution, "lateral_bulge", None)
    if bulge is None:
        bulge = _lateral_bulge(R, W, rr, pressure_kpa, sink)
    bulge = _finite("solution['lateral_bulge']", bulge)
    bulge = max(0.0, bulge)

    # Offsets from the unloaded wheel centre.
    dx = pts[:, 0] - c[0]
    dy = pts[:, 1] - c[1]
    dz = pts[:, 2] - c[2]
    rho = np.hypot(dy, dz)
    theta = np.arctan2(dz, -dy)          # 0 at the bottom, + toward +Z
    cos = np.cos(theta)
    sin = np.sin(theta)

    x_eff = np.clip(dx, -0.5 * W, 0.5 * W)
    rout = R - x_eff * x_eff / (2.0 * crown_radius)
    rout = np.maximum(rout, rr + 1e-9)
    t = np.clip((rho - rr) / (rout - rr), 0.0, 1.0)

    h = R - sink
    safe_cos = np.maximum(cos, 1e-12)
    compression = np.where(cos > 0.0,
                           np.maximum(rout * cos - h, 0.0) / safe_cos,
                           0.0)
    rho_new = rho - compression * t
    # Never let any point (including outer-surface noise) go below the road.
    rho_new = np.where(cos > 0.0, np.minimum(rho_new, h / safe_cos), rho_new)
    rho_new = np.maximum(rho_new, 0.0)

    bulge_ratio = bulge / W
    weight = np.maximum(cos, 0.0) ** 2
    x_new = c[0] + dx * (1.0 + bulge_ratio * weight * t)
    y_new = c[1] - sink - rho_new * cos
    z_new = c[2] + rho_new * sin

    return np.stack((x_new, y_new, z_new), axis=1)


def _selftest():
    """Run a small two-load, two-pressure validation and print the results."""
    R, W = 0.32, 0.225
    rim = 0.68 * R
    print("R=%.3f m  width=%.3f m  rim=%.3f m" % (R, W, rim))
    print("axle_N  kPa   sink_mm  len_mm  wid_mm  bulge_mm  clearance_mm  residual_N")
    rows = []
    for axle in (12000.0, 16000.0):
        for p in (220.0, 250.0):
            s = load_curve(R, W, p, axle / 4.0, rim=rim)
            rows.append(s)
            print("%6.0f  %3.0f   %7.3f  %6.1f  %6.1f   %7.3f        %7.2f  %+11.2e" % (
                axle, p, s["sink"] * 1000.0, s["length"] * 1000.0,
                s["width"] * 1000.0, s["lateral_bulge"] * 1000.0,
                s["ground_clearance"] * 1000.0, s["force_residual"]))
            assert s["force_residual"] < 1e-6
            assert abs(s["discrete_spring_force_n"] - s["force"]) < 0.01 * max(s["force"], 1.0)
            assert s["sink"] > 0.0
            assert s["length"] > 0.0 and s["width"] > 0.0
            assert abs(s["force"] - axle / 4.0) < 1e-6

    # Load and pressure monotonicity across the four cases.
    by = {(i, j): rows[2 * i + j] for i in range(2) for j in range(2)}
    for j in range(2):
        assert by[(1, j)]["sink"] > by[(0, j)]["sink"]
        assert by[(1, j)]["length"] > by[(0, j)]["length"]
        assert by[(1, j)]["contact_width"] >= by[(0, j)]["contact_width"]
        assert by[(1, j)]["lateral_bulge"] > by[(0, j)]["lateral_bulge"]
    for i in range(2):
        assert by[(i, 1)]["sink"] < by[(i, 0)]["sink"]
        assert by[(i, 1)]["length"] < by[(i, 0)]["length"]
        assert by[(i, 1)]["contact_width"] < by[(i, 0)]["contact_width"]
        assert by[(i, 1)]["lateral_bulge"] < by[(i, 0)]["lateral_bulge"]

    # Rigid rim and non-penetration checks.
    sol = by[(0, 0)]
    th = np.linspace(0.0, 2.0 * math.pi, 64, endpoint=False)
    rim_pts = np.stack([np.full_like(th, 0.03), 0.32 + rim * np.cos(th),
                        rim * np.sin(th)], axis=1)
    out_rim = deform(rim_pts, (0.0, 0.32, 0.0), R, W, rim, sol)
    expect = rim_pts.copy()
    expect[:, 1] -= sol["sink"]
    assert np.allclose(out_rim, expect, atol=1e-12), "rim must only translate"

    tread = np.stack([np.zeros_like(th), 0.32 + R * np.cos(th),
                      R * np.sin(th)], axis=1)
    out = deform(tread, (0.0, 0.32, 0.0), R, W, rim, sol)
    assert np.all(out[:, 1] >= -1e-12), "tread must stay above the road"
    assert abs(out[:, 1].min()) < 1e-12, "tread should touch the road"
    assert abs(out[:, 1].max() - (2 * R - sol["sink"])) < 1e-9
    assert out.shape == tread.shape
    assert np.allclose(tread, np.stack([np.zeros_like(th), 0.32 + R * np.cos(th),
                                       R * np.sin(th)], axis=1))

    # Lateral probes: the widest section grows by the reported bulge and the
    # edge of the contact patch lies exactly on the road.
    shoulder_r = R - W * W / (8.0 * sol["crown_radius"])
    shoulder = np.array([[0.5 * W, 0.32 - shoulder_r, 0.0]])
    out_shoulder = deform(shoulder, (0.0, 0.32, 0.0), R, W, rim, sol)
    assert np.isclose(out_shoulder[0, 0], 0.5 * W + 0.5 * sol["lateral_bulge"],
                      atol=1e-12)
    edge_x = 0.5 * sol["contact_width"]
    edge = np.array([[edge_x, 0.32 - (R - sol["sink"]), 0.0]])
    out_edge = deform(edge, (0.0, 0.32, 0.0), R, W, rim, sol)
    assert abs(out_edge[0, 1]) < 1e-12
    # Points at and inside the rim radius only move with the rigid sink.
    for frac in (1.0, 0.5, 0.0):
        rim_probe = np.stack([np.zeros_like(th),
                              0.32 + frac * rim * np.cos(th),
                              frac * rim * np.sin(th)], axis=1)
        moved = deform(rim_probe, (0.0, 0.32, 0.0), R, W, rim, sol)
        expected = rim_probe.copy()
        expected[:, 1] -= sol["sink"]
        assert np.allclose(moved, expected, atol=1e-12)
        assert np.isclose(np.linalg.norm(moved - np.array([0.0, 0.32 - sol["sink"], 0.0]),
                                         axis=1).max(), frac * rim, atol=1e-12)
    # The caller's arrays are not modified and the arithmetic is float64.
    before = tread.copy()
    deform(tread, (0.0, 0.32, 0.0), R, W, rim, sol)
    assert np.array_equal(before, tread) and out.dtype == np.float64
    print("selftest ok: rim rigid, no road penetration, sink/force monotone")


if __name__ == "__main__":
    _selftest()
