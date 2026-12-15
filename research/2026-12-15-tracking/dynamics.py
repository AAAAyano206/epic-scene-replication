"""Deterministic half-car dynamics for the four-second tracking shot.

The model has four vertical degrees of freedom: sprung-mass heave and pitch,
plus one unsprung mass at each axle.  The front axle is at +wheelbase / 2 in
world X, the rear axle is at -wheelbase / 2, and world Z points upward.

``Sim.at(t)`` returns body heave relative to the settled pose, pitch in radians
(positive lifts the nose), absolute wheel-centre heights, cumulative rolling
angles, and the two tyre normal loads.  ``radius`` is the effective rolling
radius, so free rolling obeys distance = radius * angle by construction.

This is a shot-specific engineering model.  It resolves axle-level vertical
motion and longitudinal load transfer; it does not model left/right roll,
steering, tyre slip, or individual wheel contact patches.
"""

from __future__ import annotations

import math


class Sim:
    """Precomputed, reproducible half-car response for a four-second take."""

    duration = 4.0
    integration_hz = 1920

    # Vehicle parameters.  Axle stiffness values represent both wheels.
    gravity = 9.81
    sprung_mass = 1280.0
    unsprung_mass = 45.0
    pitch_inertia = 980.0
    suspension_stiffness = 42_000.0
    suspension_damping = 3_500.0
    tyre_stiffness = 480_000.0
    tyre_damping = 750.0
    suspension_rest_length = 0.50
    centre_of_mass_height = 0.55

    _initial_speed = 5.3
    _final_speed = 10.0

    def __init__(self, wheelbase: float = 2.7, radius: float = 0.345):
        if wheelbase <= 0.0 or radius <= 0.0:
            raise ValueError("wheelbase and radius must be positive")
        self.wheelbase = float(wheelbase)
        self.radius = float(radius)
        self._half_base = self.wheelbase / 2.0
        self._dt = 1.0 / self.integration_hz

        # On level road, each tyre supports half the sprung mass and one axle's
        # unsprung mass.  Starting from this analytic equilibrium prevents a
        # synthetic bounce at frame zero.
        spring_load = self.sprung_mass * self.gravity / 2.0
        tyre_load = (self.sprung_mass / 2.0 + self.unsprung_mass) * self.gravity
        self.static_tyre_compression = tyre_load / self.tyre_stiffness
        wheel_z = self.radius - self.static_tyre_compression
        spring_separation = (
            self.suspension_rest_length - spring_load / self.suspension_stiffness
        )
        body_z = wheel_z + spring_separation
        self._settled_body_z = body_z

        # State: body Z, pitch, front/rear wheel Z, then their four velocities.
        state = (body_z, 0.0, wheel_z, wheel_z, 0.0, 0.0, 0.0, 0.0)
        count = round(self.duration * self.integration_hz)
        self._samples = []
        for step in range(count + 1):
            time = step * self._dt
            self._samples.append(self._output(time, state))
            if step != count:
                state = self._rk4(time, state, self._dt)

    @staticmethod
    def _pulse(x: float, centre: float, half_width: float, height: float) -> float:
        """Compact C3 road pulse, including a flat join at both edges."""
        offset = (x - centre) / half_width
        if abs(offset) >= 1.0:
            return 0.0
        window = 0.5 + 0.5 * math.cos(math.pi * offset)
        return height * window * window

    @staticmethod
    def _pulse_slope(
        x: float, centre: float, half_width: float, height: float
    ) -> float:
        offset = (x - centre) / half_width
        if abs(offset) >= 1.0:
            return 0.0
        window = 0.5 + 0.5 * math.cos(math.pi * offset)
        return -height * window * math.pi * math.sin(math.pi * offset) / half_width

    def road(self, world_x: float) -> float:
        """Continuous road height in metres at a world-X coordinate."""
        x = float(world_x)
        # A shallow repaired ridge and a later broad depression.  Both remain
        # within ordinary paved-road vertical scale while making suspension
        # travel visible to a low tracking camera.
        return self._pulse(x, 10.6, 1.05, 0.018) + self._pulse(x, 21.7, 1.30, -0.012)

    def _road_slope(self, world_x: float) -> float:
        x = float(world_x)
        return self._pulse_slope(x, 10.6, 1.05, 0.018) + self._pulse_slope(
            x, 21.7, 1.30, -0.012
        )

    def speed(self, time: float) -> float:
        """Smooth 5.3 to 10.0 m/s speed ramp with zero endpoint acceleration."""
        u = min(1.0, max(0.0, time / self.duration))
        smooth = 3.0 * u * u - 2.0 * u * u * u
        return self._initial_speed + (self._final_speed - self._initial_speed) * smooth

    def _acceleration(self, time: float) -> float:
        u = min(1.0, max(0.0, time / self.duration))
        return (
            (self._final_speed - self._initial_speed)
            * (6.0 * u - 6.0 * u * u)
            / self.duration
        )

    def _x(self, time: float) -> float:
        t = min(self.duration, max(0.0, time))
        u = t / self.duration
        speed_delta = self._final_speed - self._initial_speed
        return self._initial_speed * t + speed_delta * self.duration * (
            u**3 - 0.5 * u**4
        )

    def _forces(self, time: float, state: tuple[float, ...]):
        z, pitch, zf, zr, vz, pitch_rate, vzf, vzr = state
        arm = self._half_base
        front_mount_z = z + arm * pitch
        rear_mount_z = z - arm * pitch
        front_mount_v = vz + arm * pitch_rate
        rear_mount_v = vz - arm * pitch_rate

        front_separation = front_mount_z - zf
        rear_separation = rear_mount_z - zr
        front_separation_rate = front_mount_v - vzf
        rear_separation_rate = rear_mount_v - vzr
        front_spring = (
            self.suspension_stiffness * (self.suspension_rest_length - front_separation)
            - self.suspension_damping * front_separation_rate
        )
        rear_spring = (
            self.suspension_stiffness * (self.suspension_rest_length - rear_separation)
            - self.suspension_damping * rear_separation_rate
        )

        x = self._x(time)
        speed = self.speed(time)
        front_x = x + arm
        rear_x = x - arm
        front_road = self.road(front_x)
        rear_road = self.road(rear_x)
        front_road_v = self._road_slope(front_x) * speed
        rear_road_v = self._road_slope(rear_x) * speed
        front_compression = front_road + self.radius - zf
        rear_compression = rear_road + self.radius - zr

        # A tyre may push the wheel up but cannot pull it toward the road.
        front_tyre = max(
            0.0,
            self.tyre_stiffness * front_compression
            + self.tyre_damping * (front_road_v - vzf),
        )
        rear_tyre = max(
            0.0,
            self.tyre_stiffness * rear_compression
            + self.tyre_damping * (rear_road_v - vzr),
        )
        return front_spring, rear_spring, front_tyre, rear_tyre

    def _derivative(self, time: float, state: tuple[float, ...]):
        z, pitch, zf, zr, vz, pitch_rate, vzf, vzr = state
        front_spring, rear_spring, front_tyre, rear_tyre = self._forces(time, state)
        gravity = self.gravity
        body_accel = (
            front_spring + rear_spring - self.sprung_mass * gravity
        ) / self.sprung_mass
        pitch_accel = (
            self._half_base * (front_spring - rear_spring)
            + self.sprung_mass * self.centre_of_mass_height * self._acceleration(time)
        ) / self.pitch_inertia
        front_wheel_accel = (
            front_tyre - front_spring - self.unsprung_mass * gravity
        ) / self.unsprung_mass
        rear_wheel_accel = (
            rear_tyre - rear_spring - self.unsprung_mass * gravity
        ) / self.unsprung_mass
        return (
            vz,
            pitch_rate,
            vzf,
            vzr,
            body_accel,
            pitch_accel,
            front_wheel_accel,
            rear_wheel_accel,
        )

    def _rk4(self, time: float, state: tuple[float, ...], step: float):
        k1 = self._derivative(time, state)
        mid1 = tuple(value + 0.5 * step * rate for value, rate in zip(state, k1))
        k2 = self._derivative(time + 0.5 * step, mid1)
        mid2 = tuple(value + 0.5 * step * rate for value, rate in zip(state, k2))
        k3 = self._derivative(time + 0.5 * step, mid2)
        end = tuple(value + step * rate for value, rate in zip(state, k3))
        k4 = self._derivative(time + step, end)
        return tuple(
            value + step * (a + 2.0 * b + 2.0 * c + d) / 6.0
            for value, a, b, c, d in zip(state, k1, k2, k3, k4)
        )

    def _output(self, time: float, state: tuple[float, ...]):
        z, pitch, front_z, rear_z, *_ = state
        _, _, front_load, rear_load = self._forces(time, state)
        x = self._x(time)
        return {
            "x": x,
            "speed": self.speed(time),
            "heave": z - self._settled_body_z,
            "pitch": pitch,
            "front_z": front_z,
            "rear_z": rear_z,
            "front_angle": x / self.radius,
            "rear_angle": x / self.radius,
            "front_load": front_load,
            "rear_load": rear_load,
        }

    def at(self, time: float) -> dict[str, float]:
        """Linearly interpolate the precomputed response at ``time`` seconds."""
        t = float(time)
        if not math.isfinite(t) or t < 0.0 or t > self.duration:
            raise ValueError(f"time must be within 0..{self.duration} seconds")
        position = t * self.integration_hz
        low = min(int(position), len(self._samples) - 1)
        high = min(low + 1, len(self._samples) - 1)
        mix = position - low
        if low == high or mix == 0.0:
            return dict(self._samples[low])
        return {
            key: left + (self._samples[high][key] - left) * mix
            for key, left in self._samples[low].items()
        }
