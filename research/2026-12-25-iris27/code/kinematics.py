#!/usr/bin/env python3
"""Pure-stdlib, analytic planar wheel kinematics (IRIS-MOTION P1 R27-R32).

This is P2 technical preparation only.  It computes instantaneous analytic
values; it does not run dynamics, render, or emit a frame sequence.

Conventions
-----------
* Coordinates are a planar ground plane: +X, +Y.  ``heading_rad`` is the
  counter-clockwise angle from +X toward +Y.  Image-axis direction and camera
  projection are deliberately outside this module.
* ``signed_speed_mps`` is along the heading: positive is forward, negative is
  reverse, and zero is at rest.  The heading stays fixed in this ideal model.
* Wheel phase is continuous and increases in the forward-roll sense:
  delta_phase_rad = delta_signed_path_m / radius_m.  Thus forward travel
  increases phase, reverse travel decreases it, and rest leaves it unchanged.
  For heading +X in the usual x-right/y-up view, forward phase is clockwise.
* No-slip means the road contact point has zero velocity in the ground frame.
  This is a kinematic identity here, not a time integration or contact solver.
* Angles marked "wrapped" are in [0, 2*pi); turns are in [0, 1).

Run ``python3 kinematics.py --help`` for the CLI, or
``python3 -B kinematics.py --self-test`` for deterministic analytic tests.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict, dataclass
import json
import math
import sys
from typing import Optional, Sequence
import unittest


TAU = 2.0 * math.pi
FULL_SHUTTER_DEG = 360.0

__all__ = [
    "WheelPhase",
    "RollingState",
    "MotionVectorUnits",
    "wrap_angle_rad",
    "wrap_angle_turns",
    "wrapped_angle_delta_rad",
    "rotation_step_is_ambiguous",
    "rotation_sampling_is_ambiguous",
    "wheel_phase",
    "rolling_state",
    "exposure_seconds",
    "motion_vector_units",
    "rolling_motion_vector",
]


def _finite(value: float, name: str) -> float:
    """Return a finite float, rejecting booleans and non-real values."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{name} must be a real number, not {type(value).__name__}")
    try:
        result = float(value)
    except OverflowError as exc:
        raise ValueError(f"{name} is too large to represent as a finite float") from exc
    if not math.isfinite(result):
        raise ValueError(f"{name} must be finite")
    return result


def _positive(value: float, name: str) -> float:
    result = _finite(value, name)
    if result <= 0.0:
        raise ValueError(f"{name} must be greater than zero")
    return result


def _nonnegative(value: float, name: str) -> float:
    result = _finite(value, name)
    if result < 0.0:
        raise ValueError(f"{name} must be nonnegative")
    return result


def _positive_int(value: int, name: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an integer")
    if value <= 0:
        raise ValueError(f"{name} must be greater than zero")
    return value


def _checked(value: float, name: str) -> float:
    """Reject a finite-input computation that overflowed to infinity."""
    result = float(value)
    if not math.isfinite(result):
        raise OverflowError(f"{name} is not finite for these inputs")
    return result


def wrap_angle_rad(angle_rad: float) -> float:
    """Map an angle to [0, 2*pi) using floor-free range reduction."""
    angle = _finite(angle_rad, "angle_rad")
    wrapped = math.fmod(angle, TAU)
    if wrapped < 0.0:
        wrapped += TAU
    if wrapped >= TAU or wrapped == 0.0:
        return 0.0
    return wrapped


def wrap_angle_turns(turns: float) -> float:
    """Map turns to [0, 1)."""
    value = _finite(turns, "turns")
    wrapped = math.fmod(value, 1.0)
    if wrapped < 0.0:
        wrapped += 1.0
    if wrapped >= 1.0 or wrapped == 0.0:
        return 0.0
    return wrapped


def wrapped_angle_delta_rad(previous_rad: float, current_rad: float) -> float:
    """Return the principal signed orientation change in [-pi, pi).

    Positive means the numeric phase advanced.  A reverse crossing of the
    0/2*pi seam therefore has a negative result.  The half-turn tie maps to
    -pi and cannot distinguish forward from reverse; use
    ``rotation_step_is_ambiguous`` on the known actual step before relying on
    wrapped samples.  This function never recovers skipped whole turns.
    """
    previous = wrap_angle_rad(previous_rad)
    current = wrap_angle_rad(current_rad)
    delta = current - previous
    if delta >= math.pi:
        delta -= TAU
    elif delta < -math.pi:
        delta += TAU
    if delta == 0.0:
        return 0.0
    return delta


def rotation_step_is_ambiguous(step_rad: float) -> bool:
    """Whether a true signed angular step is ambiguous from wrapped samples.

    The wrapped orientation determines a step uniquely only for
    abs(step_rad) < pi.  Equality is the forward/reverse half-turn tie, and
    larger magnitudes have indistinguishably aliased whole-turn counts.
    """
    step = _finite(step_rad, "step_rad")
    return abs(step) >= math.pi


def rotation_sampling_is_ambiguous(
    angular_speed_rad_s: float, sampling_hz: float
) -> bool:
    """Apply the wrapped-orientation ambiguity rule at a sampling frequency."""
    omega = _finite(angular_speed_rad_s, "angular_speed_rad_s")
    sample_rate = _positive(sampling_hz, "sampling_hz")
    return abs(omega) / sample_rate >= math.pi


@dataclass(frozen=True)
class WheelPhase:
    """Phase and signed rotation at one time for a constant-speed wheel."""

    radius_m: float
    signed_speed_mps: float
    time_s: float
    angle_rad: float
    angle_wrapped_rad: float
    turns: float
    turns_wrapped: float
    angular_velocity_rad_s: float
    signed_revolution_rate_hz: float


@dataclass(frozen=True)
class RollingState:
    """Instantaneous ideal rolling state on a fixed-heading planar path.

    ``center_x_m`` and ``center_y_m`` are ground-plane coordinates (the
    wheel-center projection), not screen pixels.  Speed is constant and no
    acceleration, steering, deformation, or slip is represented.
    """

    time_s: float
    radius_m: float
    signed_speed_mps: float
    heading_rad: float
    angular_velocity_rad_s: float
    signed_revolution_rate_hz: float
    signed_path_displacement_m: float
    travel_distance_m: float
    velocity_x_mps: float
    velocity_y_mps: float
    center_x_m: float
    center_y_m: float
    wheel_angle_rad: float
    wheel_angle_wrapped_rad: float
    wheel_turns: float
    wheel_turns_wrapped: float
    contact_point_velocity_x_mps: float
    contact_point_velocity_y_mps: float


@dataclass(frozen=True)
class MotionVectorUnits:
    """Linear motion-vector unit conversions at one fixed image resolution.

    Pixel displacement uses ``pixels_per_meter`` on both axes.  Fractions are
    displacement_x / width and displacement_y / height, respectively; they are
    not a single isotropic normalized coordinate.  No lens, perspective, depth,
    camera motion, or shutter-sampling model is implied.
    """

    exposure_s: float
    pixel_width: int
    pixel_height: int
    pixels_per_meter: float
    velocity_x_mps: float
    velocity_y_mps: float
    velocity_x_px_per_s: float
    velocity_y_px_per_s: float
    displacement_x_m: float
    displacement_y_m: float
    displacement_x_px: float
    displacement_y_px: float
    displacement_x_width_fraction: float
    displacement_y_height_fraction: float


def wheel_phase(
    radius_m: float,
    signed_speed_mps: float,
    time_s: float,
    initial_phase_rad: float = 0.0,
) -> WheelPhase:
    """Return analytic constant-speed wheel phase at ``time_s``.

    Speed is signed along the forward heading.  Phase is unwrapped for the
    analytical answer; wrapped fields are supplied for display only.
    """
    radius = _positive(radius_m, "radius_m")
    speed = _finite(signed_speed_mps, "signed_speed_mps")
    time = _nonnegative(time_s, "time_s")
    initial = _finite(initial_phase_rad, "initial_phase_rad")
    path = _checked(speed * time, "signed path displacement")
    delta = _checked(path / radius, "wheel phase change")
    angle = _checked(initial + delta, "wheel angle")
    turns = _checked(angle / TAU, "wheel turns")
    angular_velocity = _checked(speed / radius, "angular velocity")
    revolution_rate = _checked(angular_velocity / TAU, "revolution rate")
    return WheelPhase(
        radius_m=radius,
        signed_speed_mps=speed,
        time_s=time,
        angle_rad=angle,
        angle_wrapped_rad=wrap_angle_rad(angle),
        turns=turns,
        turns_wrapped=wrap_angle_turns(turns),
        angular_velocity_rad_s=angular_velocity,
        signed_revolution_rate_hz=revolution_rate,
    )


def rolling_state(
    radius_m: float,
    signed_speed_mps: float,
    time_s: float,
    *,
    heading_rad: float = 0.0,
    initial_center_x_m: float = 0.0,
    initial_center_y_m: float = 0.0,
    initial_phase_rad: float = 0.0,
) -> RollingState:
    """Return ideal no-slip, constant-velocity rolling values at one time.

    The signed path since t=0 is speed*time.  Position advances along
    ``heading_rad`` and phase advances by signed_path/radius.  In this ideal
    model the contact-point velocity is identically (0, 0) for forward,
    reverse, and zero speed; no acceleration or steering transition exists.
    """
    radius = _positive(radius_m, "radius_m")
    speed = _finite(signed_speed_mps, "signed_speed_mps")
    time = _nonnegative(time_s, "time_s")
    heading = wrap_angle_rad(heading_rad)
    initial_x = _finite(initial_center_x_m, "initial_center_x_m")
    initial_y = _finite(initial_center_y_m, "initial_center_y_m")
    initial_phase = _finite(initial_phase_rad, "initial_phase_rad")
    phase = wheel_phase(radius, speed, time, initial_phase)
    path = _checked(speed * time, "signed path displacement")
    direction_x = math.cos(heading)
    direction_y = math.sin(heading)
    velocity_x = _checked(speed * direction_x, "velocity_x_mps")
    velocity_y = _checked(speed * direction_y, "velocity_y_mps")
    center_x = _checked(initial_x + path * direction_x, "center_x_m")
    center_y = _checked(initial_y + path * direction_y, "center_y_m")
    return RollingState(
        time_s=time,
        radius_m=radius,
        signed_speed_mps=speed,
        heading_rad=heading,
        angular_velocity_rad_s=phase.angular_velocity_rad_s,
        signed_revolution_rate_hz=phase.signed_revolution_rate_hz,
        signed_path_displacement_m=path,
        travel_distance_m=abs(path),
        velocity_x_mps=velocity_x,
        velocity_y_mps=velocity_y,
        center_x_m=center_x,
        center_y_m=center_y,
        wheel_angle_rad=phase.angle_rad,
        wheel_angle_wrapped_rad=phase.angle_wrapped_rad,
        wheel_turns=phase.turns,
        wheel_turns_wrapped=phase.turns_wrapped,
        contact_point_velocity_x_mps=0.0,
        contact_point_velocity_y_mps=0.0,
    )


def exposure_seconds(frame_rate_hz: float, shutter_angle_deg: float) -> float:
    """Return ideal exposure duration: shutter_angle/360 / frame_rate.

    Shutter angle is in [0, 360] degrees.  Zero denotes a closed shutter and
    360 an ideal full-frame exposure.  The exposure interval starts at the
    frame timestamp and lasts exactly this many seconds.  This is a global,
    instantaneous-readout model (no rolling shutter).
    """
    frame_rate = _positive(frame_rate_hz, "frame_rate_hz")
    shutter_angle = _finite(shutter_angle_deg, "shutter_angle_deg")
    if shutter_angle < 0.0 or shutter_angle > FULL_SHUTTER_DEG:
        raise ValueError("shutter_angle_deg must be in [0, 360]")
    return _checked(
        (shutter_angle / FULL_SHUTTER_DEG) / frame_rate,
        "exposure duration",
    )


def motion_vector_units(
    velocity_x_mps: float,
    velocity_y_mps: float,
    exposure_s: float,
    pixels_per_meter: float,
    width_px: int,
    height_px: int,
) -> MotionVectorUnits:
    """Convert a planar velocity to pixel-displacement vector units.

    The supplied x/y velocity components use the camera's chosen image-plane
    axes; this module does not rotate ground heading into image axes.  Pixel
    displacement over the exposure is velocity * exposure * pixels_per_meter.
    Width and height are fixed integer resolutions for unit normalization only.
    """
    velocity_x = _finite(velocity_x_mps, "velocity_x_mps")
    velocity_y = _finite(velocity_y_mps, "velocity_y_mps")
    exposure = _nonnegative(exposure_s, "exposure_s")
    scale = _positive(pixels_per_meter, "pixels_per_meter")
    width = _positive_int(width_px, "width_px")
    height = _positive_int(height_px, "height_px")
    velocity_x_px = _checked(velocity_x * scale, "velocity_x_px_per_s")
    velocity_y_px = _checked(velocity_y * scale, "velocity_y_px_per_s")
    displacement_x_m = _checked(velocity_x * exposure, "displacement_x_m")
    displacement_y_m = _checked(velocity_y * exposure, "displacement_y_m")
    displacement_x_px = _checked(
        displacement_x_m * scale, "displacement_x_px"
    )
    displacement_y_px = _checked(
        displacement_y_m * scale, "displacement_y_px"
    )
    return MotionVectorUnits(
        exposure_s=exposure,
        pixel_width=width,
        pixel_height=height,
        pixels_per_meter=scale,
        velocity_x_mps=velocity_x,
        velocity_y_mps=velocity_y,
        velocity_x_px_per_s=velocity_x_px,
        velocity_y_px_per_s=velocity_y_px,
        displacement_x_m=displacement_x_m,
        displacement_y_m=displacement_y_m,
        displacement_x_px=displacement_x_px,
        displacement_y_px=displacement_y_px,
        displacement_x_width_fraction=_checked(
            displacement_x_px / width, "displacement_x_width_fraction"
        ),
        displacement_y_height_fraction=_checked(
            displacement_y_px / height, "displacement_y_height_fraction"
        ),
    )


def rolling_motion_vector(
    radius_m: float,
    signed_speed_mps: float,
    heading_rad: float,
    frame_rate_hz: float,
    shutter_angle_deg: float,
    pixels_per_meter: float,
    width_px: int,
    height_px: int,
    *,
    time_s: float = 0.0,
    initial_phase_rad: float = 0.0,
) -> MotionVectorUnits:
    """Compose ideal rolling velocity, exposure, and pixel-unit conversion.

    Only the wheel-center translational velocity is converted.  The planar X/Y
    axes are used directly as the image-plane axes: no camera orientation,
    spinning rim point, camera motion, or scene depth is modeled.  For another
    camera basis, use ``rolling_state`` and ``motion_vector_units`` directly.
    """
    state = rolling_state(
        radius_m,
        signed_speed_mps,
        time_s,
        heading_rad=heading_rad,
        initial_phase_rad=initial_phase_rad,
    )
    exposure = exposure_seconds(frame_rate_hz, shutter_angle_deg)
    return motion_vector_units(
        state.velocity_x_mps,
        state.velocity_y_mps,
        exposure,
        pixels_per_meter,
        width_px,
        height_px,
    )


class _KinematicsTests(unittest.TestCase):
    """Analytic, deterministic tests; no files, randomness, or frame data."""

    def test_forward_wheel_phase(self) -> None:
        phase = wheel_phase(0.5, 2.0, 1.25, initial_phase_rad=1.0)
        self.assertAlmostEqual(phase.angle_rad, 6.0, places=14)
        self.assertAlmostEqual(phase.angle_wrapped_rad, 6.0, places=14)
        self.assertAlmostEqual(phase.turns, 6.0 / TAU, places=14)
        self.assertAlmostEqual(phase.angular_velocity_rad_s, 4.0, places=14)
        self.assertAlmostEqual(
            phase.signed_revolution_rate_hz, 4.0 / TAU, places=14
        )

    def test_reverse_phase_is_negative_and_wraps_forward(self) -> None:
        phase = wheel_phase(1.0, -2.0, 0.75, initial_phase_rad=0.25)
        self.assertAlmostEqual(phase.angle_rad, -1.25, places=14)
        self.assertAlmostEqual(phase.angle_wrapped_rad, TAU - 1.25, places=14)
        self.assertLess(phase.turns, 0.0)
        self.assertAlmostEqual(phase.angular_velocity_rad_s, -2.0, places=14)
        self.assertAlmostEqual(
            phase.angle_wrapped_rad, wrap_angle_rad(phase.angle_rad), places=14
        )

    def test_zero_speed_holds_phase_and_position(self) -> None:
        phase = wheel_phase(0.4, 0.0, 1000.0, initial_phase_rad=3.5)
        self.assertEqual(phase.angle_rad, 3.5)
        self.assertEqual(phase.angular_velocity_rad_s, 0.0)
        state = rolling_state(
            0.4,
            0.0,
            1000.0,
            heading_rad=1.1,
            initial_center_x_m=7.0,
            initial_center_y_m=-3.0,
            initial_phase_rad=3.5,
        )
        self.assertEqual((state.center_x_m, state.center_y_m), (7.0, -3.0))
        self.assertEqual((state.velocity_x_mps, state.velocity_y_mps), (0.0, 0.0))
        self.assertEqual(state.signed_path_displacement_m, 0.0)
        self.assertEqual(state.wheel_angle_rad, 3.5)

    def test_static_no_slip_analytic_quantities(self) -> None:
        radius = 0.3
        speed = -1.2
        time = 2.5
        heading = math.pi / 3.0
        state = rolling_state(
            radius,
            speed,
            time,
            heading_rad=heading,
            initial_center_x_m=4.0,
            initial_center_y_m=-2.0,
            initial_phase_rad=0.2,
        )
        path = speed * time
        delta_phase = path / radius
        self.assertAlmostEqual(state.signed_path_displacement_m, -3.0, places=14)
        self.assertAlmostEqual(state.travel_distance_m, 3.0, places=14)
        self.assertAlmostEqual(state.wheel_angle_rad, 0.2 + delta_phase, places=13)
        self.assertAlmostEqual(state.wheel_turns, (0.2 + delta_phase) / TAU, places=13)
        self.assertAlmostEqual(state.angular_velocity_rad_s, -4.0, places=14)
        self.assertAlmostEqual(state.velocity_x_mps, -0.6, places=14)
        self.assertAlmostEqual(
            state.velocity_y_mps, -1.2 * math.sqrt(3.0) / 2.0, places=14
        )
        self.assertAlmostEqual(state.center_x_m, 2.5, places=14)
        self.assertAlmostEqual(state.center_y_m, -2.0 - 1.5 * math.sqrt(3.0), places=14)
        self.assertEqual(state.contact_point_velocity_x_mps, 0.0)
        self.assertEqual(state.contact_point_velocity_y_mps, 0.0)
        self.assertAlmostEqual(
            math.hypot(state.velocity_x_mps, state.velocity_y_mps), 1.2, places=14
        )

    def test_contact_velocity_is_zero_for_signed_speeds(self) -> None:
        for speed in (2.0, -2.0, 0.0):
            state = rolling_state(0.25, speed, 0.5, heading_rad=-0.7)
            self.assertEqual(state.contact_point_velocity_x_mps, 0.0)
            self.assertEqual(state.contact_point_velocity_y_mps, 0.0)
            self.assertAlmostEqual(
                state.wheel_angle_rad,
                speed * 0.5 / 0.25,
                places=14,
            )

    def test_angle_wrapping_boundaries(self) -> None:
        cases = (
            (0.0, 0.0),
            (TAU, 0.0),
            (-TAU, 0.0),
            (TAU + 0.25, 0.25),
            (-0.25, TAU - 0.25),
            (3.0 * math.pi / 2.0, 3.0 * math.pi / 2.0),
        )
        for angle, expected in cases:
            wrapped = wrap_angle_rad(angle)
            self.assertAlmostEqual(wrapped, expected, places=14)
            self.assertGreaterEqual(wrapped, 0.0)
            self.assertLess(wrapped, TAU)
            self.assertNotEqual(math.copysign(1.0, wrapped), -1.0)
        self.assertEqual(wrap_angle_turns(1.0), 0.0)
        self.assertAlmostEqual(wrap_angle_turns(1.25), 0.25, places=14)
        self.assertAlmostEqual(wrap_angle_turns(-0.25), 0.75, places=14)
        self.assertEqual(wrap_angle_turns(-1.0), 0.0)

    def test_principal_delta_across_wrap_seam(self) -> None:
        forward_cross = wrapped_angle_delta_rad(TAU - 0.1, 0.1)
        reverse_cross = wrapped_angle_delta_rad(0.1, TAU - 0.1)
        self.assertAlmostEqual(forward_cross, 0.2, places=14)
        self.assertAlmostEqual(reverse_cross, -0.2, places=14)
        self.assertEqual(wrapped_angle_delta_rad(1.0, 1.0), 0.0)
        self.assertEqual(wrapped_angle_delta_rad(TAU, 0.0), 0.0)
        half_turn = wrapped_angle_delta_rad(0.0, math.pi)
        self.assertAlmostEqual(half_turn, -math.pi, places=14)
        self.assertTrue(rotation_step_is_ambiguous(half_turn))

    def test_rotation_sampling_frequency_and_aliasing(self) -> None:
        omega = TAU
        for sampling_hz in (8.0, 4.0):
            self.assertFalse(rotation_sampling_is_ambiguous(omega, sampling_hz))
        self.assertTrue(rotation_sampling_is_ambiguous(omega, 2.0))
        self.assertTrue(rotation_sampling_is_ambiguous(omega, 1.0))
        self.assertTrue(rotation_sampling_is_ambiguous(-omega, 2.0))
        self.assertFalse(rotation_sampling_is_ambiguous(0.0, 24.0))

        fast = TAU * 12.0
        for sampling_hz in (30.0, 60.0, 240.0):
            self.assertFalse(rotation_sampling_is_ambiguous(fast, sampling_hz))
            start = wrap_angle_rad(0.2)
            end = wrap_angle_rad(0.2 + fast / sampling_hz)
            self.assertAlmostEqual(
                wrapped_angle_delta_rad(start, end),
                fast / sampling_hz,
                places=13,
            )
        self.assertTrue(rotation_sampling_is_ambiguous(fast, 24.0))
        start = wrap_angle_rad(0.2)
        end = wrap_angle_rad(0.2 + fast / 24.0)
        self.assertAlmostEqual(
            wrapped_angle_delta_rad(start, end), -math.pi, places=13
        )
        self.assertTrue(rotation_step_is_ambiguous(fast / 24.0))
        for step in (0.0, math.pi / 2.0, -math.pi / 2.0):
            self.assertFalse(rotation_step_is_ambiguous(step))
        for step in (math.pi, -math.pi, 3.0 * math.pi, -TAU):
            self.assertTrue(rotation_step_is_ambiguous(step))

    def test_exposure_at_fixed_frame_rates(self) -> None:
        cases = (
            (24.0, 180.0, 1.0 / 48.0),
            (24.0, 360.0, 1.0 / 24.0),
            (30.0, 180.0, 1.0 / 60.0),
            (60.0, 90.0, 1.0 / 240.0),
            (120.0, 45.0, 1.0 / 960.0),
            (48.0, 360.0, 1.0 / 48.0),
            (24000.0, 180.0, 1.0 / 48000.0),
        )
        for frame_rate, angle, expected in cases:
            self.assertAlmostEqual(
                exposure_seconds(frame_rate, angle), expected, places=15
            )
        self.assertEqual(exposure_seconds(24.0, 0.0), 0.0)
        self.assertAlmostEqual(
            exposure_seconds(60.0, 360.0), 1.0 / 60.0, places=15
        )

    def test_motion_vector_units_at_fixed_resolutions(self) -> None:
        vx = 1.5
        vy = -0.75
        exposure = 0.01
        scale = 100.0
        resolutions = ((1280, 720), (1920, 1080), (3840, 2160))
        for width, height in resolutions:
            units = motion_vector_units(vx, vy, exposure, scale, width, height)
            self.assertAlmostEqual(units.displacement_x_m, 0.015, places=15)
            self.assertAlmostEqual(units.displacement_y_m, -0.0075, places=15)
            self.assertAlmostEqual(units.displacement_x_px, 1.5, places=14)
            self.assertAlmostEqual(units.displacement_y_px, -0.75, places=14)
            self.assertAlmostEqual(units.velocity_x_px_per_s, 150.0, places=13)
            self.assertAlmostEqual(units.velocity_y_px_per_s, -75.0, places=13)
            self.assertAlmostEqual(
                units.displacement_x_width_fraction, 1.5 / width, places=15
            )
            self.assertAlmostEqual(
                units.displacement_y_height_fraction, -0.75 / height, places=15
            )
            self.assertEqual(units.pixel_width, width)
            self.assertEqual(units.pixel_height, height)

    def test_motion_vector_zero_exposure_and_zero_velocity(self) -> None:
        closed = motion_vector_units(2.0, -3.0, 0.0, 50.0, 1920, 1080)
        self.assertEqual(closed.displacement_x_px, 0.0)
        self.assertEqual(closed.displacement_y_px, 0.0)
        self.assertEqual(closed.displacement_x_width_fraction, 0.0)
        self.assertEqual(closed.displacement_y_height_fraction, 0.0)
        self.assertEqual(closed.velocity_x_px_per_s, 100.0)
        rest = motion_vector_units(0.0, 0.0, 0.02, 50.0, 1280, 720)
        self.assertEqual(rest.displacement_x_px, 0.0)
        self.assertEqual(rest.displacement_y_px, 0.0)
        self.assertEqual(rest.velocity_x_px_per_s, 0.0)
        self.assertEqual(rest.velocity_y_px_per_s, 0.0)

    def test_rolling_motion_vector_composition_and_reverse(self) -> None:
        forward = rolling_motion_vector(
            0.5, 1.0, 0.0, 24.0, 180.0, 80.0, 1920, 1080
        )
        reverse = rolling_motion_vector(
            0.5, -1.0, 0.0, 24.0, 180.0, 80.0, 1920, 1080
        )
        self.assertAlmostEqual(forward.exposure_s, 1.0 / 48.0, places=15)
        self.assertAlmostEqual(forward.displacement_x_m, 1.0 / 48.0, places=15)
        self.assertAlmostEqual(
            forward.displacement_x_px, 80.0 / 48.0, places=14
        )
        self.assertAlmostEqual(reverse.displacement_x_px, -80.0 / 48.0, places=14)
        self.assertEqual(forward.displacement_y_px, 0.0)
        self.assertEqual(reverse.displacement_y_px, 0.0)

    def test_bad_phase_inputs_are_rejected(self) -> None:
        for bad_radius in (0.0, -0.1, float("nan"), float("inf"), -float("inf"), True, "1"):
            with self.subTest(radius=bad_radius):
                with self.assertRaises((ValueError, TypeError)):
                    wheel_phase(bad_radius, 1.0, 1.0)
        for bad_speed in (float("nan"), float("inf"), -float("inf"), True, "1"):
            with self.subTest(speed=bad_speed):
                with self.assertRaises((ValueError, TypeError)):
                    wheel_phase(0.5, bad_speed, 1.0)
        for bad_time in (-0.001, float("nan"), float("inf"), True, "1"):
            with self.subTest(time=bad_time):
                with self.assertRaises((ValueError, TypeError)):
                    wheel_phase(0.5, 1.0, bad_time)
        with self.assertRaises((ValueError, TypeError)):
            wheel_phase(0.5, 1.0, 1.0, initial_phase_rad=float("nan"))
        with self.assertRaises((ValueError, TypeError)):
            rolling_state(0.5, 1.0, 1.0, heading_rad=float("inf"))

    def test_bad_exposure_inputs_are_rejected(self) -> None:
        for bad_rate in (0.0, -1.0, 24.0e-999, float("nan"), float("inf"), -float("inf"), True, "24"):
            with self.subTest(frame_rate=bad_rate):
                with self.assertRaises((ValueError, TypeError)):
                    exposure_seconds(bad_rate, 180.0)
        for bad_angle in (-0.0001, 360.0001, float("nan"), float("inf"), -float("inf"), True, "180"):
            with self.subTest(shutter_angle=bad_angle):
                with self.assertRaises((ValueError, TypeError)):
                    exposure_seconds(24.0, bad_angle)

    def test_bad_motion_vector_inputs_are_rejected(self) -> None:
        bad_numbers = (float("nan"), float("inf"), -float("inf"), True, "1")
        for bad in bad_numbers:
            with self.subTest(velocity_x=bad):
                with self.assertRaises((ValueError, TypeError)):
                    motion_vector_units(bad, 0.0, 0.01, 10.0, 1920, 1080)
            with self.subTest(velocity_y=bad):
                with self.assertRaises((ValueError, TypeError)):
                    motion_vector_units(0.0, bad, 0.01, 10.0, 1920, 1080)
        for bad_exposure in (-0.01, float("nan"), float("inf"), True, "0.01"):
            with self.subTest(exposure=bad_exposure):
                with self.assertRaises((ValueError, TypeError)):
                    motion_vector_units(1.0, 0.0, bad_exposure, 10.0, 1920, 1080)
        for bad_scale in (0.0, -1.0, float("nan"), float("inf"), True, "10"):
            with self.subTest(pixels_per_meter=bad_scale):
                with self.assertRaises((ValueError, TypeError)):
                    motion_vector_units(1.0, 0.0, 0.01, bad_scale, 1920, 1080)
        for bad_size in (0, -1, 1.5, True, "1920"):
            with self.subTest(width=bad_size):
                with self.assertRaises((ValueError, TypeError)):
                    motion_vector_units(1.0, 0.0, 0.01, 10.0, bad_size, 1080)
            with self.subTest(height=bad_size):
                with self.assertRaises((ValueError, TypeError)):
                    motion_vector_units(1.0, 0.0, 0.01, 10.0, 1920, bad_size)


def run_self_test() -> int:
    """Run only the deterministic, analytic unit tests in this module."""
    suite = unittest.defaultTestLoader.loadTestsFromTestCase(_KinematicsTests)
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    return 0 if result.wasSuccessful() else 1


def _json_value(value: object) -> None:
    print(json.dumps(value, indent=2, sort_keys=True, allow_nan=False))


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="kinematics.py",
        description=(
            "Analytic wheel phase, no-slip rolling, ideal exposure, and "
            "motion-vector unit conversion. No dynamics or frame output."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Conventions: signed speed + forward / - reverse; phase increases "
            "for forward rolling.\n"
            "Examples:\n"
            "  python3 kinematics.py phase 0.5 2.0 1.25 --initial-phase-rad 0\n"
            "  python3 kinematics.py roll 0.5 -2.0 1.25 --heading-rad 0\n"
            "  python3 kinematics.py exposure 24 180\n"
            "  python3 kinematics.py vector 1.5 0 24 180 100 1920 1080\n"
            "  python3 kinematics.py roll-vector 0.5 2.0 0 24 180 100 1920 1080\n"
            "  python3 -B kinematics.py --self-test\n"
        ),
    )
    parser.add_argument(
        "--self-test",
        action="store_true",
        help="run deterministic analytic synthetic unit tests and exit",
    )
    commands = parser.add_subparsers(dest="command")

    phase = commands.add_parser("phase", help="analytic wheel phase at one time")
    phase.add_argument("radius_m", type=float)
    phase.add_argument("signed_speed_mps", type=float)
    phase.add_argument("time_s", type=float)
    phase.add_argument("--initial-phase-rad", type=float, default=0.0)

    roll = commands.add_parser("roll", help="ideal no-slip rolling values at one time")
    roll.add_argument("radius_m", type=float)
    roll.add_argument("signed_speed_mps", type=float)
    roll.add_argument("time_s", type=float)
    roll.add_argument("--heading-rad", type=float, default=0.0)
    roll.add_argument("--initial-center-x-m", type=float, default=0.0)
    roll.add_argument("--initial-center-y-m", type=float, default=0.0)
    roll.add_argument("--initial-phase-rad", type=float, default=0.0)

    exposure = commands.add_parser("exposure", help="ideal exposure duration in seconds")
    exposure.add_argument("frame_rate_hz", type=float)
    exposure.add_argument("shutter_angle_deg", type=float)

    vector = commands.add_parser(
        "vector", help="motion vector unit conversions at one fixed resolution"
    )
    vector.add_argument("velocity_x_mps", type=float)
    vector.add_argument("velocity_y_mps", type=float)
    vector.add_argument("frame_rate_hz", type=float)
    vector.add_argument("shutter_angle_deg", type=float)
    vector.add_argument("pixels_per_meter", type=float)
    vector.add_argument("width_px", type=int)
    vector.add_argument("height_px", type=int)

    roll_vector = commands.add_parser(
        "roll-vector", help="compose ideal rolling velocity with motion vector units"
    )
    roll_vector.add_argument("radius_m", type=float)
    roll_vector.add_argument("signed_speed_mps", type=float)
    roll_vector.add_argument("heading_rad", type=float)
    roll_vector.add_argument("frame_rate_hz", type=float)
    roll_vector.add_argument("shutter_angle_deg", type=float)
    roll_vector.add_argument("pixels_per_meter", type=float)
    roll_vector.add_argument("width_px", type=int)
    roll_vector.add_argument("height_px", type=int)
    roll_vector.add_argument("--time-s", type=float, default=0.0)
    roll_vector.add_argument("--initial-phase-rad", type=float, default=0.0)

    wrap = commands.add_parser("wrap", help="canonical angle range and principal delta")
    wrap.add_argument("previous_rad", type=float)
    wrap.add_argument("current_rad", type=float)
    return parser


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = _build_parser()
    args = parser.parse_args(argv)
    if args.self_test:
        return run_self_test()
    if args.command is None:
        parser.print_help()
        return 2
    try:
        if args.command == "phase":
            _json_value(
                asdict(
                    wheel_phase(
                        args.radius_m,
                        args.signed_speed_mps,
                        args.time_s,
                        args.initial_phase_rad,
                    )
                )
            )
        elif args.command == "roll":
            _json_value(
                asdict(
                    rolling_state(
                        args.radius_m,
                        args.signed_speed_mps,
                        args.time_s,
                        heading_rad=args.heading_rad,
                        initial_center_x_m=args.initial_center_x_m,
                        initial_center_y_m=args.initial_center_y_m,
                        initial_phase_rad=args.initial_phase_rad,
                    )
                )
            )
        elif args.command == "exposure":
            _json_value(
                {
                    "frame_rate_hz": args.frame_rate_hz,
                    "shutter_angle_deg": args.shutter_angle_deg,
                    "exposure_s": exposure_seconds(
                        args.frame_rate_hz, args.shutter_angle_deg
                    ),
                }
            )
        elif args.command == "vector":
            seconds = exposure_seconds(args.frame_rate_hz, args.shutter_angle_deg)
            _json_value(
                asdict(
                    motion_vector_units(
                        args.velocity_x_mps,
                        args.velocity_y_mps,
                        seconds,
                        args.pixels_per_meter,
                        args.width_px,
                        args.height_px,
                    )
                )
            )
        elif args.command == "roll-vector":
            _json_value(
                asdict(
                    rolling_motion_vector(
                        args.radius_m,
                        args.signed_speed_mps,
                        args.heading_rad,
                        args.frame_rate_hz,
                        args.shutter_angle_deg,
                        args.pixels_per_meter,
                        args.width_px,
                        args.height_px,
                        time_s=args.time_s,
                        initial_phase_rad=args.initial_phase_rad,
                    )
                )
            )
        elif args.command == "wrap":
            delta = wrapped_angle_delta_rad(args.previous_rad, args.current_rad)
            _json_value(
                {
                    "previous_rad": args.previous_rad,
                    "current_rad": args.current_rad,
                    "previous_wrapped_rad": wrap_angle_rad(args.previous_rad),
                    "current_wrapped_rad": wrap_angle_rad(args.current_rad),
                    "principal_delta_rad": delta,
                    "principal_delta_is_half_turn_tie": (
                        rotation_step_is_ambiguous(delta)
                    ),
                }
            )
        else:
            parser.error(f"unknown command: {args.command}")
    except (ValueError, TypeError, OverflowError) as exc:
        parser.error(str(exc))
    return 0


if __name__ == "__main__":
    sys.exit(main())
