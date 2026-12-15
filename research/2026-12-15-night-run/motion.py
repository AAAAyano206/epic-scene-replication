"""Deterministic 60 s vehicle motion for the night chase.

The module deliberately has no Blender dependency.  Positions are sampled on a
fixed 120 Hz clock, then linearly interpolated by :func:`at`.  The authored
driver inputs and impulse-calibrated collision responses are reproducible and
can therefore be shared by the renderer, sound pass and tests.
"""

from __future__ import annotations

import math
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import route  # noqa: E402

FPS = 120
DURATION = 60.0
DT = 1.0 / FPS
TIMES = np.linspace(0.0, DURATION, int(DURATION * FPS) + 1)

VEHICLES = {
    "red": {
        "front": 2.437,
        "rear": 2.10,
        "halfwidth": 0.99,
        "wheelbase": 2.65,
        "track": 1.654,
        "radius": 0.358,
        "mass": 1580.0,
    },
    "black": {
        "front": 2.40,
        "rear": 2.40,
        "halfwidth": 1.00,
        "wheelbase": 2.86,
        "track": 1.68,
        "radius": 0.370,
        "mass": 2240.0,
    },
    "silver": {
        "front": 2.31,
        "rear": 2.31,
        "halfwidth": 0.95,
        "wheelbase": 2.74,
        "track": 1.60,
        "radius": 0.335,
        "mass": 1710.0,
    },
}


def _smooth_curve(knots, values):
    """Quintic interpolation with zero velocity at authored key boundaries."""
    knots = np.asarray(knots, dtype=float)
    values = np.asarray(values, dtype=float)
    index = np.clip(np.searchsorted(knots, TIMES, side="right") - 1, 0, len(knots) - 2)
    lo = knots[index]
    hi = knots[index + 1]
    u = np.clip((TIMES - lo) / (hi - lo), 0.0, 1.0)
    q = u * u * u * (10.0 + u * (-15.0 + 6.0 * u))
    out = values[index] + (values[index + 1] - values[index]) * q
    out[TIMES <= knots[0]] = values[0]
    out[TIMES >= knots[-1]] = values[-1]
    return out


def _integrate(values, initial=0.0):
    out = np.empty_like(values)
    out[0] = initial
    out[1:] = initial + np.cumsum((values[:-1] + values[1:]) * (0.5 * DT))
    return out


def _hermite(values, t0, t1, y0, y1, slope0, slope1):
    """Replace one interval with a cubic having explicit endpoint speeds."""
    mask = (TIMES >= t0) & (TIMES <= t1)
    u = (TIMES[mask] - t0) / (t1 - t0)
    h00 = 2 * u**3 - 3 * u**2 + 1
    h10 = u**3 - 2 * u**2 + u
    h01 = -2 * u**3 + 3 * u**2
    h11 = u**3 - u**2
    values[mask] = (h00 * y0 + h10 * (t1 - t0) * slope0 +
                    h01 * y1 + h11 * (t1 - t0) * slope1)


def _route_arrays(s, d):
    frames = [route.frame(float(si), float(di)) for si, di in zip(s, d)]
    return tuple(np.asarray(v, dtype=float) for v in zip(*frames))


def _gradient(values):
    return np.gradient(values, DT, edge_order=2)


def _make_longitudinal():
    # The scale fixes the story beat rather than relying on an approximate
    # average speed: red reaches s=615 m at t=49, inside the second bend.
    red_speed = _smooth_curve(
        [0, 4, 9, 15, 22, 29, 36, 42, 47, 49, 50.1, 51.5, 52.3, 54, 56, 60],
        [9.5, 12.0, 15.2, 10.6, 15.0, 11.2, 15.4, 12.5, 14.3, 13.8,
         12.5, 6.0, 7.2, 10.2, 15.5, 20.0],
    )
    i49 = int(49 * FPS)
    trial = _integrate(red_speed)
    red_speed *= 615.0 / trial[i49]
    red_s = _integrate(red_speed)

    # Before impact black is independently closing the gap.  After impact its
    # speed is integrated, so the stopping response is causal rather than a
    # backwards-moving gap animation.
    gap = _smooth_curve(
        [0, 6, 10, 13.5, 18, 23, 27, 31, 34.5, 37.5, 42, 48, 50, 52.25],
        [-18, -10, -4.8, 3.5, 6, 1, -7, -10, -4.8, 3.2, -4, -15, -10, -4.55],
    )
    black_s = red_s + gap
    hit1 = int(round(52.20 * FPS))
    black_post_speed = _smooth_curve(
        [52.20, 52.6, 53.5, 54.15, 54.6, 55.4, 60],
        [5.2, 4.8, 5.7, 5.0, 1.8, 0.0, 0.0],
    )
    black_s[hit1:] = _integrate(black_post_speed[hit1:], black_s[hit1])

    # The traffic car has its own velocity history.  Its initial offset is
    # solved so black's oblique second impact occurs at the authored time.
    silver_speed = _smooth_curve(
        [0, 8, 16, 25, 34, 43, 50, 54.2, 54.7, 55.5, 60],
        [10.2, 11.8, 9.8, 12.2, 10.5, 11.6, 10.8, 9.2, 4.0, 1.2, 0.8],
    )
    silver_base = _integrate(silver_speed)
    hit2 = int(round(54.15 * FPS))
    # Side impact happens while the cars overlap longitudinally.  Lateral
    # separation, solved below from the OBBs, controls the first contact.
    silver_offset = black_s[hit2] - silver_base[hit2]
    silver_s = silver_base + silver_offset
    return red_s, black_s, silver_s


def _make_lateral_and_yaw():
    red_d = _smooth_curve(
        [0, 8, 12, 26, 29, 35, 43, 46, 48, 49.3, 50.1,
         51.1, 52.25, 53.4, 54.5, 56, 60],
        [-2.1, -2.1, -1.8, -1.9, 2.0, 1.8, 2.0, -1.8, -1.8,
         -1.0, -0.55, -1.35, -1.85, -2.15, -1.8, -1.1, -1.2],
    )
    black_d = _smooth_curve(
        [0, 7, 10, 20, 26, 29, 34, 43, 46, 48, 50, 51.5,
         52.2, 53.65, 54.15, 54.7, 55.4, 60],
        [2.1, 2.1, 2.0, 2.1, 2.0, -2.1, -2.0, -2.0, -1.8,
         -1.7, -1.1, -1.5, -1.82, -1.9, -2.6, -2.3, -2.25, -2.25],
    )
    silver_d = _smooth_curve(
        [0, 18, 28, 52, 54.15, 54.7, 55.5, 60],
        [-1.9, -1.9, -5.0, -5.0, -5.0, -5.48, -5.35, -5.2],
    )

    red_slip_yaw = np.deg2rad(_smooth_curve(
        [0, 48.8, 49.6, 50.2, 51.2, 52.25, 53.2, 54.3, 55.5, 60],
        [0, 0, 3, 8, 18, 14, 7, -3, 0, 0],
    ))
    black_slip_yaw = np.deg2rad(_smooth_curve(
        [0, 51.8, 52.2, 53.65, 54.15, 54.7, 55.5, 60],
        [0, 0, 2, -2, -9, -14, -3, 0],
    ))
    silver_slip_yaw = np.deg2rad(_smooth_curve(
        [0, 54.10, 54.35, 55.2, 56.5, 60],
        [0, 0, 7, 11, 3, 0],
    ))
    return (red_d, black_d, silver_d), (red_slip_yaw, black_slip_yaw, silver_slip_yaw)


def _obb_axes(x, y, yaw, spec):
    forward = np.array([math.cos(yaw), math.sin(yaw)])
    left = np.array([-math.sin(yaw), math.cos(yaw)])
    center = np.array([x, y]) + forward * ((spec["front"] - spec["rear"]) * 0.5)
    half_length = (spec["front"] + spec["rear"]) * 0.5
    return center, forward, left, half_length, spec["halfwidth"]


def _obb_overlap(a, b):
    ca, fa, la, ha, wa = a
    cb, fb, lb, hb, wb = b
    delta = cb - ca
    min_depth = float("inf")
    min_axis = None
    for axis in (fa, la, fb, lb):
        distance = abs(float(np.dot(delta, axis)))
        ra = ha * abs(float(np.dot(fa, axis))) + wa * abs(float(np.dot(la, axis)))
        rb = hb * abs(float(np.dot(fb, axis))) + wb * abs(float(np.dot(lb, axis)))
        depth = ra + rb - distance
        if depth < -1e-9:
            return False, 0.0, axis
        if depth < min_depth:
            min_depth, min_axis = depth, axis
    return True, min_depth, min_axis


def _separate_pursuer(s, d, yaw_offset, lead_s, lead_d, lead_yaw_offset,
                       pursuer_name, lead_name, active):
    """Resolve authored contact by moving only the following car rearward."""
    for i in active:
        if abs(s[i] - lead_s[i]) > 8.0:
            continue
        lx, ly, lyaw = route.frame(float(lead_s[i]), float(lead_d[i]))
        px, py, pyaw = route.frame(float(s[i]), float(d[i]))
        lead = _obb_axes(lx, ly, lyaw + lead_yaw_offset[i], VEHICLES[lead_name])
        pursuer = _obb_axes(px, py, pyaw + yaw_offset[i], VEHICLES[pursuer_name])
        overlap, depth, _ = _obb_overlap(lead, pursuer)
        if not overlap or depth <= 2e-5:
            continue
        # Bisection finds the nearest non-penetrating position.  A 2 mm safety
        # clearance prevents renderer interpolation from creating z-fighting.
        original = float(s[i])
        lo, hi = original - max(0.05, depth + 2.0), original
        for _ in range(24):
            mid = 0.5 * (lo + hi)
            mx, my, myaw = route.frame(mid, float(d[i]))
            candidate = _obb_axes(mx, my, myaw + yaw_offset[i], VEHICLES[pursuer_name])
            if _obb_overlap(lead, candidate)[0]:
                hi = mid
            else:
                lo = mid
        s[i] = lo - 0.002


def _touch_s_behind(lead_s, lead_d, lead_yaw_offset, follower_d, follower_yaw_offset,
                    lead_name, follower_name):
    lx, ly, lyaw = route.frame(lead_s, lead_d)
    lead = _obb_axes(lx, ly, lyaw + lead_yaw_offset, VEHICLES[lead_name])
    lo, hi = lead_s - 8.0, lead_s - 2.0
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        x, y, yaw = route.frame(mid, follower_d)
        follower = _obb_axes(x, y, yaw + follower_yaw_offset, VEHICLES[follower_name])
        if _obb_overlap(lead, follower)[0]:
            hi = mid
        else:
            lo = mid
    return lo - 0.002


def _touch_d_inside(lead_s, lead_d, lead_yaw_offset, follower_s, follower_yaw_offset,
                    lead_name, follower_name):
    lx, ly, lyaw = route.frame(lead_s, lead_d)
    lead = _obb_axes(lx, ly, lyaw + lead_yaw_offset, VEHICLES[lead_name])
    lo, hi = -1.0, lead_d
    for _ in range(40):
        mid = 0.5 * (lo + hi)
        x, y, yaw = route.frame(follower_s, mid)
        follower = _obb_axes(x, y, yaw + follower_yaw_offset, VEHICLES[follower_name])
        if _obb_overlap(lead, follower)[0]:
            hi = mid
        else:
            lo = mid
    return lo + 0.002


def _wheel_state(name, x, y, yaw, speed, brake, slip_boost):
    spec = VEHICLES[name]
    yaw_rate = _gradient(yaw)
    curvature = yaw_rate / np.maximum(speed, 0.75)
    wb, track, radius = spec["wheelbase"], spec["track"], spec["radius"]
    steer_fr = np.empty_like(TIMES)
    steer_fl = np.empty_like(TIMES)
    for i, kappa in enumerate(curvature):
        if abs(kappa) < 1e-6:
            steer_fr[i] = steer_fl[i] = wb * kappa
        else:
            turn_radius = 1.0 / abs(kappa)
            inner = math.atan(wb / max(1.0, turn_radius - track * 0.5))
            outer = math.atan(wb / (turn_radius + track * 0.5))
            if kappa > 0.0:
                steer_fl[i], steer_fr[i] = inner, outer
            else:
                steer_fl[i], steer_fr[i] = -outer, -inner

    velocity_heading = np.unwrap(np.arctan2(_gradient(y), _gradient(x)))
    body_heading = np.unwrap(yaw)
    side_angle = np.arctan2(np.sin(velocity_heading - body_heading),
                            np.cos(velocity_heading - body_heading))
    lateral_slip = np.clip(abs(side_angle) / math.radians(24.0), 0.0, 1.0)
    if name == "red":
        # The driver catches the rear slide after the turn-in. Use delayed slip
        # angle feedback so the front wheels point towards the velocity vector.
        gain = _smooth_curve([0,49.94,50.52,51.54,52.6,53.8,60],
                             [0,0,.77,.87,.65,0,0])
        side = np.interp(TIMES-.104,TIMES,side_angle)
        side = np.convolve(side, np.hanning(23)/np.hanning(23).sum(),mode="same")
        command = np.arctan(wb*curvature) + gain*np.clip(side,-.43,.43)
        inv = np.tan(command)/wb
        steer_fl = np.arctan(wb*inv/np.maximum(.7,1-inv*track*.5))
        steer_fr = np.arctan(wb*inv/np.maximum(.7,1+inv*track*.5))
    wheels = {}
    local = {
        "FR": (wb * 0.5, -track * 0.5, steer_fr),
        "FL": (wb * 0.5, track * 0.5, steer_fl),
        "RR": (-wb * 0.5, -track * 0.5, np.zeros_like(TIMES)),
        "RL": (-wb * 0.5, track * 0.5, np.zeros_like(TIMES)),
    }
    cy, sy = np.cos(yaw), np.sin(yaw)
    for wheel_name, (wx, wy, steer) in local.items():
        wheel_x = x + cy * wx - sy * wy
        wheel_y = y + sy * wx + cy * wy
        ds = np.hypot(np.diff(wheel_x), np.diff(wheel_y))
        wheel_speed = np.r_[ds[0] / DT, ds / DT]
        axle_factor = 0.21 if wheel_name.startswith("F") else 1.0
        lock = brake * axle_factor * 0.78
        slip = np.clip(np.maximum(lateral_slip * (0.78 if wheel_name.startswith("F") else 1.0),
                                  lock + slip_boost), 0.0, 1.0)
        rolling_speed = wheel_speed * (1.0 - np.clip(lock, 0.0, 0.92))
        # Powered rear wheels spin slightly faster during the escape launch.
        if name == "red" and wheel_name.startswith("R"):
            rolling_speed *= 1.0 + 0.10 * slip_boost
        spin = _integrate(rolling_speed / radius)
        wheels[wheel_name] = {"steer": steer, "spin": spin, "slip": slip}
    return wheels


def _build():
    red_s, black_s, silver_s = _make_longitudinal()
    (red_d, black_d, silver_d), offsets = _make_lateral_and_yaw()
    red_off, black_off, silver_off = offsets

    # Solve both first contacts against the actual oriented body boundaries.
    # The approach segments retain non-zero closing speed at contact.  The
    # post-impact segments are already integrated from lower speeds above.
    hit1 = int(round(52.20 * FPS))
    touch_s = _touch_s_behind(
        red_s[hit1], red_d[hit1], red_off[hit1], black_d[hit1], black_off[hit1],
        "red", "black",
    )
    delta = touch_s - black_s[hit1]
    black_s[hit1:] += delta
    start1 = int(round(49.0 * FPS))
    gap = black_s - red_s
    old_slope = _gradient(gap)[start1]
    _hermite(gap, 49.0, 52.20, gap[start1], touch_s - red_s[hit1], old_slope, 4.4)
    black_s[start1:hit1 + 1] = red_s[start1:hit1 + 1] + gap[start1:hit1 + 1]

    hit2 = int(round(54.15 * FPS))
    touch_d = _touch_d_inside(
        silver_s[hit2], silver_d[hit2], silver_off[hit2], black_s[hit2], black_off[hit2],
        "silver", "black",
    )
    start2 = int(round(53.65 * FPS))
    _hermite(black_d, 53.65, 54.15, black_d[start2], touch_d, 0.0, -2.2)
    # An impact reverses the outward lateral velocity instead of allowing the
    # pursuer to pass through the traffic car.
    end2 = int(round(54.70 * FPS))
    _hermite(black_d, 54.15, 54.70, touch_d, -2.20, 2.6, 0.0)

    result = {}
    authored = {
        "red": (red_s, red_d, red_off),
        "black": (black_s, black_d, black_off),
        "silver": (silver_s, silver_d, silver_off),
    }
    brakes = {
        "red": _smooth_curve([0, 49.6, 50.1, 51.6, 52.3, 53.0, 60],
                              [0, 0, 1, 0.92, 0.35, 0, 0]),
        "black": _smooth_curve([0, 52.2, 53.0, 54.15, 54.5, 55.4, 60],
                                [0, 0, 0.35, 0.25, 1, 1, 1]),
        "silver": _smooth_curve([0, 54.15, 54.4, 55.3, 56, 60],
                                 [0, 0, 0.85, 1, 0.7, 0.2]),
    }
    collision_bump = {
        "red": _smooth_curve([0, 52.20, 52.28, 52.55, 53.1, 60], [0, 0, 1, 0.35, 0, 0]),
        "black": np.maximum(
            _smooth_curve([0, 52.20, 52.28, 52.65, 53.2, 60], [0, 0, 1, 0.3, 0, 0]),
            _smooth_curve([0, 54.15, 54.24, 54.55, 55.2, 60], [0, 0, 1, 0.4, 0, 0]),
        ),
        "silver": _smooth_curve([0, 54.15, 54.24, 54.62, 55.3, 60], [0, 0, 1, 0.3, 0, 0]),
    }

    for name, (s, d, yaw_offset) in authored.items():
        x, y, road_yaw = _route_arrays(s, d)
        yaw = np.unwrap(road_yaw + yaw_offset)
        vx, vy = _gradient(x), _gradient(y)
        speed = np.hypot(vx, vy)
        accel = _gradient(speed)
        yaw_rate = _gradient(yaw)
        lateral_accel = speed * yaw_rate
        bump = collision_bump[name]
        pitch = np.clip(accel / 9.81 * 0.045, -math.radians(4.5), math.radians(3.5))
        roll = np.clip(lateral_accel / 9.81 * 0.055, -math.radians(6.0), math.radians(6.0))
        pitch += np.deg2rad((-1.2 if name != "red" else -0.8) * bump)
        roll += np.deg2rad((2.2 if name != "silver" else -2.0) * bump)
        heave = -0.004 * np.clip(abs(lateral_accel) / 9.81, 0, 2.0) - 0.012 * bump
        slip_boost = np.clip(abs(yaw_offset) / math.radians(24.0) + 0.28 * bump, 0, 1)
        # A chassis cannot follow the two-sample derivative spike in impact
        # acceleration. Integrate a damped pitch/roll response over each impact.
        if name != 'red':
            mask=np.maximum(_smooth_curve([0,52.05,52.15,52.44,52.68,60],[0,0,1,1,0,0]),
                            _smooth_curve([0,54.00,54.10,54.47,54.72,60],[0,0,1,1,0,0]))
            def chassis(signal):
                out=signal.copy();v=0.0
                for i in range(1,len(out)):
                    v+=DT*(24**2*(signal[i]-out[i-1])-2*.82*24*v)
                    out[i]=out[i-1]+DT*v
                return signal*(1-mask)+mask*out
            pitch,roll,heave=map(chassis,(pitch,roll,heave))
        wheels = _wheel_state(name, x, y, yaw, speed, brakes[name], slip_boost)
        result[name] = {
            "x": x, "y": y, "yaw": yaw, "s": s, "d": d, "speed": speed,
            "pitch": pitch, "roll": roll, "heave": heave, "brake": brakes[name],
            "wheels": wheels,
        }
    return result


_DATA = _build()


def _event_position(t, actors):
    states = at(t)
    x = sum(states[a]["x"] for a in actors) / len(actors)
    y = sum(states[a]["y"] for a in actors) / len(actors)
    s = sum(states[a]["s"] for a in actors) / len(actors)
    d = sum(states[a]["d"] for a in actors) / len(actors)
    return x, y, s, d


def _damage(impulse):
    if impulse < 2000.0:
        return "scrape"
    if impulse < 7000.0:
        return "visible-plastic-deformation"
    return "structural-damage"


def _contact_metrics(follower, lead, t, restitution=0.18):
    now = at(t)
    before = at(t - 0.04)
    cf = _obb_axes(now[follower]["x"], now[follower]["y"], now[follower]["yaw"], VEHICLES[follower])[0]
    cl = _obb_axes(now[lead]["x"], now[lead]["y"], now[lead]["yaw"], VEHICLES[lead])[0]
    normal = cl - cf
    normal /= max(1e-9, float(np.linalg.norm(normal)))
    vf = np.array([(now[follower]["x"] - before[follower]["x"]) / 0.04,
                   (now[follower]["y"] - before[follower]["y"]) / 0.04])
    vl = np.array([(now[lead]["x"] - before[lead]["x"]) / 0.04,
                   (now[lead]["y"] - before[lead]["y"]) / 0.04])
    closure = max(0.0, float(np.dot(vf - vl, normal)))
    mf, ml = VEHICLES[follower]["mass"], VEHICLES[lead]["mass"]
    reduced_mass = mf * ml / (mf + ml)
    impulse = reduced_mass * (1.0 + restitution) * closure
    return closure, impulse


def _make_events():
    definitions = [
        ("near-pass-1", "parallel-squeeze", 9.8, 13.8, ("red", "black"), 0.0, 0.0,
         "低机位侧跟，保留两车轮组和侧向净距"),
        ("near-pass-2", "parallel-squeeze", 33.0, 38.0, ("red", "black"), 0.0, 0.0,
         "弯前长焦压缩，显示黑车越线后红车反超"),
        ("hard-brake", "control", 49.6, 51.6, ("red",), 0.0, 0.0,
         "先看见前轮左转，再看见俯冲和制动滑移"),
        ("red-black-impact", "vehicle-impact", 52.20, 52.34, ("red", "black"), None, None,
         "黑车右前撞红车左后，撞点不要被景物遮挡"),
        ("black-silver-impact", "vehicle-impact", 54.15, 54.32, ("black", "silver"), None, None,
         "黑车带横摆撞银车后反弹并停在外侧车道"),
        ("red-escape", "recovery", 56.0, 60.0, ("red",), 0.0, 0.0,
         "镜头落后，红车恢复抓地并驶离画面"),
    ]
    out = []
    for event_id, kind, t0, t1, actors, impulse, relative_speed, note in definitions:
        if event_id == "red-black-impact":
            relative_speed, impulse = _contact_metrics("black", "red", t0)
        elif event_id == "black-silver-impact":
            relative_speed, impulse = _contact_metrics("black", "silver", t0)
        x, y, s, d = _event_position(t0 if kind == "vehicle-impact" else (t0 + t1) * 0.5, actors)
        out.append({
            "id": event_id,
            "type": kind,
            "t0": t0,
            "t1": t1,
            "actors": actors,
            "s": s,
            "d": d,
            "x": x,
            "y": y,
            "impulse_n": impulse,
            "relative_speed": relative_speed,
            "damage": _damage(impulse) if impulse else "none",
            "shot_note": note,
        })
    return tuple(out)


def _sample(array, t):
    u = min(DURATION, max(0.0, float(t))) * FPS
    i = min(len(TIMES) - 2, int(math.floor(u)))
    f = u - i
    return float(array[i] * (1.0 - f) + array[i + 1] * f)


def at(t):
    """Return all vehicle states at time *t*, clamped to ``0..60`` seconds."""
    answer = {}
    for name, data in _DATA.items():
        vehicle = {key: _sample(data[key], t) for key in
                   ("x", "y", "yaw", "s", "d", "speed", "pitch", "roll", "heave", "brake")}
        vehicle["wheels"] = {
            wheel_name: {key: _sample(values[key], t) for key in ("steer", "spin", "slip")}
            for wheel_name, values in data["wheels"].items()
        }
        answer[name] = vehicle
    return answer


events = _make_events()


__all__ = ["DURATION", "FPS", "TIMES", "VEHICLES", "at", "events"]
