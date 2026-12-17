"""Continuous camera rigs for the Switchyard pursuit.

The public entry point intentionally matches the previous experiment::

    camera(state, seconds, impacts, proof=False)

``state`` is the 120 Hz physical negative.  Camera motion is computed from that
negative, so a changed solve does not require hand-keying world positions.  The
default rig is one uninterrupted 64 second take.  ``proof='impact'`` selects a
second uninterrupted rig designed for native 120 Hz collision playback.
"""
from __future__ import annotations

from functools import lru_cache
import math
from typing import Any, Iterable

import numpy as np


FPS = 120.0
_ROUTE_POINTS = np.array([
    [0.0, 0.0], [0.0, 150.0], [0.0, 300.0], [170.0, 300.0],
    [340.0, 300.0], [340.0, 470.0], [340.0, 640.0],
    [510.0, 640.0], [680.0, 640.0],
])
_ROUTE_CAMERA = np.array([
    [0.0, -30.0], [0.0, 270.0], [8.0, 292.0], [30.0, 300.0],
    [315.0, 300.0], [337.0, 308.0], [340.0, 330.0],
    [340.0, 615.0], [348.0, 637.0], [370.0, 640.0], [740.0, 640.0],
])


def _smooth(a: float, b: float, value: float) -> float:
    if b <= a:
        return float(value >= b)
    u = float(np.clip((value - a) / (b - a), 0.0, 1.0))
    return u * u * (3.0 - 2.0 * u)


def _window(value: float, start: float, rise: float, fall: float, end: float) -> float:
    return _smooth(start, rise, value) * (1.0 - _smooth(fall, end, value))


def _weighted_xy(state: np.ndarray, index: int, body: int = 2, radius: int = 22) -> np.ndarray:
    lo = max(0, index - radius)
    hi = min(len(state), index + radius + 1)
    samples = state[lo:hi, body, :2]
    weights = np.exp(-((np.arange(lo, hi) - index) / max(radius * 0.52, 1.0)) ** 2)
    return np.average(samples, axis=0, weights=weights)


def _basis(state: np.ndarray, index: int) -> tuple[np.ndarray, np.ndarray]:
    """Return camera-right and forward, favouring actual travel over body yaw."""
    # The 1.8-second chord suppresses yaw discontinuities at route segment
    # boundaries while retaining the onset of a real vehicle turn.
    lo = max(index - 108, 0)
    hi = min(index + 109, len(state) - 1)
    # The two tow cars define the route direction.  A heavy vault may rebound
    # or slide backwards after an impact even while the convoy still faces the
    # escape direction, which would otherwise flip a long camera arm.
    motion = state[hi, :2, :2].mean(axis=0) - state[lo, :2, :2].mean(axis=0)
    norm = float(np.linalg.norm(motion))
    convoy = state[index, :2, :2].mean(axis=0)
    starts = _ROUTE_CAMERA[:-1]
    delta = np.diff(_ROUTE_CAMERA, axis=0)
    length2 = np.sum(delta * delta, axis=1)
    fraction = np.clip(np.sum((convoy - starts) * delta, axis=1) / length2, 0.0, 1.0)
    nearest = starts + fraction[:, None] * delta
    segment = int(np.argmin(np.linalg.norm(nearest - convoy, axis=1)))
    body_forward = delta[segment] / math.sqrt(length2[segment])
    motion_forward = motion / max(norm, 1e-8)
    # Blend through near-rest motion instead of switching at a velocity
    # threshold.  The latter can move a long camera arm several metres in one
    # frame when a damaged rig nearly stops.
    # ``norm`` covers roughly one second.  Below walking speed the travel chord
    # is dominated by suspension settling and collision recoil, and may point
    # opposite the vehicle for a frame.  Body heading is the stable reference
    # there.  At chase speed the measured path remains authoritative.
    moving = _smooth(1.0, 3.0, norm)
    forward = body_forward * (1.0 - moving) + motion_forward * moving
    magnitude = float(np.linalg.norm(forward))
    forward = body_forward if magnitude < 0.12 else forward / magnitude
    right = np.array([forward[1], -forward[0]])
    return right, forward


def _local(origin: np.ndarray, right: np.ndarray, forward: np.ndarray,
           offset: Iterable[float]) -> np.ndarray:
    x, y, z = offset
    return np.r_[origin[:2] + right * x + forward * y, z]


def _street_safe(eye: np.ndarray) -> np.ndarray:
    """Keep a road-level eye before the 19 m building frontage."""
    if eye[2] > 22.0:
        return eye
    corners = np.array([[0.0, 300.0], [340.0, 300.0], [340.0, 640.0]])
    if np.linalg.norm(corners - eye[:2], axis=1).min() < 51.0:
        # Streetgrid cuts the corner buildings back inside this radius.  A
        # projection here would introduce a visible velocity kink mid-turn.
        return eye
    result = eye.copy()
    vertical = np.array([0.0, 170.0, 340.0, 510.0, 680.0])
    horizontal = np.array([0.0, 150.0, 300.0, 470.0, 640.0])
    vx = vertical[int(np.argmin(abs(vertical - result[0])))]
    hy = horizontal[int(np.argmin(abs(horizontal - result[1])))]
    dx, dy = abs(result[0] - vx), abs(result[1] - hy)
    # Street furniture sits at 17--18.6 m.  Keep every road-level camera inside
    # the 14 m carriageway even though the nearest facade is farther away.
    if min(dx, dy) > 13.7:
        if dx < dy:
            result[0] = vx + np.clip(result[0] - vx, -13.7, 13.7)
        else:
            result[1] = hy + np.clip(result[1] - hy, -13.7, 13.7)
    return result


def _nearest_times(state: np.ndarray) -> np.ndarray:
    path = state[:, 2, :2]
    result = []
    lower = 0
    for point in _ROUTE_POINTS:
        stop = min(len(path), lower + 2700)
        window = path[lower:stop]
        if not len(window):
            result.append(len(path) - 1)
            continue
        found = lower + int(np.argmin(np.linalg.norm(window - point, axis=1)))
        result.append(found)
        lower = found
    return np.asarray(result, dtype=float) / FPS


@lru_cache(maxsize=8)
def _layout(key: tuple[int, int, int]) -> dict[str, Any]:
    # This function is populated by ``layout``.  Caching is keyed by array
    # identity and shape while the data itself stays in the companion cache.
    return _LAYOUT_DATA[key]


_LAYOUT_DATA: dict[tuple[int, int, int], dict[str, Any]] = {}


def layout(state: np.ndarray) -> dict[str, Any]:
    key = (id(state), len(state), state.shape[1])
    if key not in _LAYOUT_DATA:
        near = _nearest_times(state)
        turns = np.array([near[2], near[4], near[6]], dtype=float)
        # A failed or still-partial solve can put successive landmarks at the
        # same sample.  Even spacing keeps the camera usable for diagnostics.
        if np.any(np.diff(turns) < 2.0):
            turns = np.array([16.0, 32.0, 48.0])
        _LAYOUT_DATA[key] = {
            "landmarks": near,
            "turns": turns,
            "duration": (len(state) - 1) / FPS,
        }
    return _layout(key)


def _event_fields(event: Any) -> tuple[float, float, str, str, np.ndarray | None]:
    if isinstance(event, dict):
        start = float(event.get("t", event.get("start", 0.0)))
        end = float(event.get("end", start))
        a = str(event.get("a", event.get("body_a", "")))
        b = str(event.get("b", event.get("body_b", "")))
        point = event.get("point")
        return start, end, a, b, None if point is None else np.asarray(point, dtype=float)
    if isinstance(event, (tuple, list)) and len(event) >= 2:
        return float(event[0]), float(event[0]), "", "", None
    return 0.0, 0.0, "", "", None


def impact_events(events: Iterable[Any]) -> list[tuple[float, float, str, np.ndarray | None]]:
    """Return unique vault-to-police contacts in chronological order."""
    found: list[tuple[float, float, str, np.ndarray | None]] = []
    for event in events or []:
        start, end, a, b, point = _event_fields(event)
        names = (a.lower(), b.lower())
        if "vault" not in names:
            continue
        other = b if names[0] == "vault" else a
        if "police" not in other.lower():
            continue
        found.append((start, end, other, point))
    found.sort(key=lambda item: item[0])
    return found


def _impact_span(state: np.ndarray, events: Iterable[Any]) -> tuple[float, float]:
    contacts = impact_events(events)
    duration = (len(state) - 1) / FPS
    late_turn = min(float(layout(state)["turns"][-1]), max(0.0, duration - 3.0))
    preferred = [item for item in contacts if item[2].lower() in ("police8", "police9")]
    if {item[2].lower() for item in preferred} >= {"police8", "police9"}:
        candidates = preferred
    else:
        late = [item for item in contacts if item[0] >= late_turn - 4.0]
        candidates = late if len({item[2] for item in late}) >= 2 else contacts
    if len({item[2] for item in candidates}) >= 2:
        # Choose the tightest run that touches two different police cars.
        best: tuple[float, float] | None = None
        for i, first in enumerate(candidates):
            actors = {first[2]}
            for later in candidates[i + 1:]:
                actors.add(later[2])
                if len(actors) >= 2:
                    candidate = (first[0], later[1])
                    if best is None or candidate[1] - candidate[0] < best[1] - best[0]:
                        best = candidate
                    break
        if best is not None:
            return max(0.0, best[0] - 1.35), min((len(state) - 1) / FPS, best[1] + 2.4)
    # During early camera work the collision solve may not yet exist.  Keep a
    # deterministic final-junction window instead of silently selecting zero.
    return max(0.0, late_turn - 1.0), min(duration, late_turn + 7.0)


def _hero_centre(state: np.ndarray, index: int) -> np.ndarray:
    # Bias the framing toward the heavy lead while retaining both tow cars.
    xy = state[index, 2, :2] * 0.50 + state[index, 0, :2] * 0.25 + state[index, 1, :2] * 0.25
    return np.r_[xy, 0.0]


def _impact_body_indices(state: np.ndarray, events: Iterable[Any]) -> list[int]:
    bodies = []
    for _, _, actor, _ in impact_events(events):
        try:
            body = 3 + int(actor.lower().split("police", 1)[1])
        except (ValueError, IndexError):
            continue
        if body < state.shape[1] and body not in bodies:
            bodies.append(body)
    return bodies[:3]


def _master(state: np.ndarray, t: float, events: Iterable[Any]) -> tuple[np.ndarray, np.ndarray, float, float]:
    index = int(np.clip(round(t * FPS), 0, len(state) - 1))
    right, forward = _basis(state, index)
    base = _hero_centre(state, index)
    base[:2] = 0.55 * base[:2] + 0.45 * _weighted_xy(state, index)

    # A stable pursuit arm is the baseline.  Three corner moves place the eye on
    # the outside of each turn while remaining inside the 28 metre road opening.
    side, trail, height = -6.2, -17.0, 5.2
    aim_side, aim_lead, aim_height = 0.0, 1.6, 1.05
    lens, roll = 30.0, -0.45
    for turn_time in layout(state)["turns"]:
        ix0 = int(np.clip(round((turn_time - 0.35) * FPS), 0, len(state) - 1))
        ix1 = int(np.clip(round((turn_time + 0.35) * FPS), 0, len(state) - 1))
        yaw_delta = float(np.unwrap(state[[ix0, ix1], 2, 3])[1] - np.unwrap(state[[ix0, ix1], 2, 3])[0])
        turn_side = 1.0 if yaw_delta > 0.0 else -1.0
        blend = _window(t, turn_time - 3.5, turn_time - 1.0, turn_time + 1.2, turn_time + 3.7)
        side += blend * (turn_side * 10.2 - side)
        trail += blend * (-11.2 - trail)
        height += blend * (8.2 - height)
        aim_lead += blend * 5.2
        lens += blend * (24.0 - lens)
        roll += blend * turn_side * 1.15

    # Open on the cable geometry, then ease into the chase without a cut.
    intro = 1.0 - _smooth(0.9, 4.2, t)
    side += intro * (2.4 - side)
    trail += intro * (-7.3 - trail)
    height += intro * (1.08 - height)
    aim_side += intro * -0.25
    aim_lead += intro * (0.4 - aim_lead)
    aim_height += intro * (0.82 - aim_height)
    lens += intro * (32.0 - lens)

    # One collision take is allowed to breathe.  It widens before contact and
    # lowers at the moment of the sweep, retaining both the lead and wrecks.
    imp_start, imp_end = _impact_span(state, events)
    centre = 0.5 * (imp_start + imp_end)
    radius = max(1.4, 0.5 * (imp_end - imp_start))
    wide = _window(t, imp_start - 2.1, imp_start - 0.8, imp_end + 0.7, imp_end + 2.2)
    close = math.exp(-0.5 * ((t - centre) / radius) ** 2)
    impact_bodies = _impact_body_indices(state, events)
    if len(impact_bodies) >= 2:
        focus_bodies = [2, *impact_bodies[:2]]
        collision_focus = np.average(state[index, focus_bodies, :2], axis=0)
        base[:2] = base[:2] * (1.0 - wide) + collision_focus * wide
    side += wide * (-14.0 - side)
    trail += wide * (-12.0 - trail)
    height += wide * (7.2 - height)
    aim_lead += wide * (0.0 - aim_lead)
    aim_height += wide * (1.25 - aim_height)
    lens += wide * (18.0 - lens)
    roll += close * 0.7

    # A tow car can be shoved off its nominal lane.  Widen from the measured
    # separation so the continuous master does not abandon it after contact.
    protagonist_xy = state[index, :3, :2]
    radius = float(np.linalg.norm(protagonist_xy - base[:2], axis=1).max())
    separation_lens = float(np.clip(34.0 - 1.2 * max(0.0, radius - 6.0), 19.0, 34.0))
    lens = min(lens, separation_lens)

    eye = _street_safe(_local(base, right, forward, [side, trail, height]))
    target = _local(base, right, forward, [aim_side, aim_lead, aim_height])

    # Restrained inertial response comes from measured impacts.  It is small
    # enough to keep contacts readable in the uninterrupted master.
    kick = 0.0
    for event in events or []:
        start, _, _, _, _ = _event_fields(event)
        impulse = float(event.get("impulse", 0.0)) if isinstance(event, dict) else (
            float(event[1]) if isinstance(event, (tuple, list)) and len(event) > 1 else 0.0)
        age = t - start
        if 0.0 < age < 0.65:
            kick += min(1.0, impulse / 18000.0) * math.exp(-6.2 * age) * math.sin(49.0 * age)
    eye += np.array([0.010 * math.sin(t * 16.2), 0.009 * math.sin(t * 19.7), 0.006 * math.sin(t * 13.1)])
    target += np.r_[right * (kick * 0.055), kick * 0.08]
    roll += 0.045 * math.sin(t * 6.4) + kick * 0.32
    return eye, target, lens, roll


def _impact_camera(state: np.ndarray, t: float, events: Iterable[Any]) -> tuple[np.ndarray, np.ndarray, float, float]:
    """One side-follow camera for the entire multi-car impact at 120 Hz."""
    index = int(np.clip(round(t * FPS), 0, len(state) - 1))
    police_indices = _impact_body_indices(state, events)
    points = [state[index, 2, :3]]
    police_points = [state[index, body, :3] for body in police_indices]
    points.extend(police_points)
    weights = np.ones(len(points))
    target = np.average(np.asarray(points), axis=0, weights=weights)
    target[2] = 1.0
    start, end = _impact_span(state, events)
    progress = _smooth(start - 1.0, end + 1.0, t)
    right, forward = _basis(state,index)
    radius = float(np.linalg.norm(np.asarray(points)[:, :2] - target[:2], axis=1).max())
    offset_side = -17.0 + 2.0 * progress
    offset_trail = -12.0 + 3.0 * progress
    eye = _street_safe(_local(target, right, forward, [offset_side, offset_trail, 7.2 + 0.4 * progress]))
    look = target + np.r_[forward * (0.2 + 1.0 * progress), 0.0]
    lens = min(20.0 - 1.0 * progress, float(np.clip(28.0 - radius, 18.0, 20.0)))
    return eye, look, lens, -0.55 + 0.95 * progress


def camera(state: np.ndarray, t: float, events: Iterable[Any], proof: Any = False):
    """Return ``eye, aim, lens_mm, roll_degrees`` for Blender."""
    duration = (len(state) - 1) / FPS
    t = float(np.clip(t, 0.0, duration))
    if proof == "witness":
        # A lower curbside arm stays with the rollover instead of chasing
        # the tow pair east. The camera rises before crossing traffic arrives.
        a = _smooth(50.6,54.65,t)
        b = _smooth(52.7,54.25,t)
        c = _smooth(53.6,55.7,t)
        eye=np.array([336.65,607.+6.8*(t-50.75)-6.8*c,1.28+3.04*b])
        bearing=math.radians(23.8+24.5*a+6.4*c)
        look=eye+np.array([17.*math.sin(bearing),17.*math.cos(bearing),0.])
        look[2]=1.11-1.65*b
        return eye,look,32.5-8.*_smooth(51.4,53.0,t),-1.25+1.4*a
    if proof in ("impact", "slow", "collision"):
        return _impact_camera(state, t, events)
    if proof in ("sky", "aerial"):
        index = int(np.clip(round(t * FPS), 0, len(state) - 1))
        base = _hero_centre(state, index)
        right, forward = _basis(state, index)
        eye = _local(base, right, forward, [-32.0, -45.0, 95.0])
        aim = _local(base, right, forward, [0.0, 15.0, 0.4])
        return eye, aim, 26.0, -1.0
    return _master(state, t, events)


def impact_window(state: np.ndarray, events: Iterable[Any]) -> tuple[float, float]:
    """Public helper used by render manifests and verification."""
    return _impact_span(state, events)
