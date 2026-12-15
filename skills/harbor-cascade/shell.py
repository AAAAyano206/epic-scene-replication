"""Elasto-plastic beam-lattice damage for detailed vehicle meshes.

The solver is independent of Blender. ``apply`` is the adapter that projects the
solved lattice onto existing, unmodified high-detail meshes as shape keys.
Vehicle local coordinates are X left/right, Y rear/front and Z up.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np

try:
    import bpy
except ImportError:  # Unit tests run in ordinary CPython.
    bpy = None


SPECS = {
    "silver": dict(width=1.90, length=4.65, height=1.45, region=1.36),
    "black": dict(width=2.00, length=4.90, height=1.78, region=1.44),
}
RAILS = 5
STATIONS = 9


@dataclass
class EndResponse:
    displacement: np.ndarray  # frames, rails, stations, local (Y-inward, Z-up)
    compression: np.ndarray
    plastic_rest: np.ndarray
    failed: np.ndarray
    impact_bias: np.ndarray
    peak_strain: float


@dataclass
class ShellResponse:
    kind: str
    times: np.ndarray
    ends: dict[str, EndResponse]
    event_count: int
    solver_hz: int


def _quat_matrix(q: np.ndarray) -> np.ndarray:
    """Rotation matrix for the wxyz convention used by MuJoCo."""

    w, x, y, z = q / max(1e-12, np.linalg.norm(q))
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)],
        ],
        dtype="f8",
    )


def _event_end(event: dict[str, Any], actor: str | None) -> str | None:
    parts = event.get("peak_parts") or event.get("parts") or []
    for part in parts:
        text = str(part).lower()
        if actor and not text.startswith(actor.lower() + "."):
            continue
        component = text.split(".", 1)[-1]
        if component == "bow" or component.startswith("bow."):
            return "front"
        if (
            component == "aft"
            or component.startswith("aft.")
            or component == "deck"
            or component.startswith("deck.")
        ):
            return "rear"
    return None


def _event_bias(
    event: dict[str, Any], track: np.ndarray, times: np.ndarray, width: float
) -> float:
    point = np.asarray(event.get("peak_p", event.get("point", [0, 0, 0])), dtype="f8")
    at = float(event.get("peak_t", event.get("at", 0.0)))
    index = int(np.argmin(np.abs(times - at)))
    pose = track[index]
    local = _quat_matrix(pose[3:7]).T @ (point - pose[:3])
    return float(np.clip(local[0] / (width * 0.48), -1, 1))


def _loads(
    side: str,
    track: np.ndarray,
    times: np.ndarray,
    events: list[dict[str, Any]],
    actor: str | None,
    width: float,
) -> tuple[np.ndarray, np.ndarray]:
    column = 10 if side == "front" else 11
    measured = np.maximum.accumulate(np.clip(track[:, column], 0, 0.565))
    rails = np.linspace(-1, 1, RAILS)
    load = np.repeat(measured[:, None], RAILS, axis=1)
    bias = np.zeros((len(times), RAILS), dtype="f8")
    for event in events:
        parts = event.get("peak_parts") or event.get("parts") or []
        prefix = actor.lower() + "." if actor else ""
        if (
            actor
            and parts
            and not any(str(part).lower().startswith(prefix) for part in parts)
        ):
            continue
        selected = _event_end(event, actor)
        if selected is not None and selected != side:
            continue
        if selected is None:
            # A collision with the sill is assigned from the world contact point.
            at = float(event.get("peak_t", event.get("at", 0.0)))
            index = int(np.argmin(np.abs(times - at)))
            pose = track[index]
            point = np.asarray(event.get("peak_p", event.get("point", pose[:3])))
            local = _quat_matrix(pose[3:7]).T @ (point - pose[:3])
            selected = "front" if local[1] >= 0 else "rear"
            if selected != side:
                continue
        at = float(event.get("at", 0.0))
        start = int(np.searchsorted(times, at, side="left"))
        if start >= len(times):
            continue
        x = _event_bias(event, track, times, width)
        impulse = max(0.0, float(event.get("impulse", 0.0)))
        # Broad rail weighting represents load spreading through bumper beams.
        spread = np.exp(-0.5 * ((rails - x) / 0.47) ** 2)
        spread = 0.42 + 0.58 * spread
        # The MuJoCo crush joint is a coarse whole-car proxy; a strong local
        # contact must still produce visible panel travel when that joint has
        # moved only a few centimetres. Suppress parking-speed taps, then use a
        # sublinear impulse law so severe hits do not explode the shell.
        effective_impulse = max(0.0, impulse - 2_500.0)
        supplement = min(0.22, (effective_impulse / 350_000.0) ** 0.86)
        # A telescoping rail already records bulk collapse. Only model the
        # local panel indentation that exceeds that measured displacement.
        load[start:] = np.maximum(load[start:], supplement * spread)

        bias[start:] += (spread - spread.mean()) * min(1.0, impulse / 45_000.0)
    return np.clip(load, 0, 0.565), bias


def _solve_end(
    side: str,
    kind: str,
    track: np.ndarray,
    times: np.ndarray,
    events: list[dict[str, Any]],
    actor: str | None,
    solver_hz: int,
) -> EndResponse:
    spec = SPECS[kind]
    region = spec["region"]
    targets, impact_bias = _loads(side, track, times, events, actor, spec["width"])
    ds = region / (STATIONS - 1)
    # Each rail is a longitudinal beam in inward-distance/Z space. Tiny
    # deterministic manufacturing offsets choose a buckling direction.
    pos = np.zeros((RAILS, STATIONS, 2), dtype="f8")
    pos[:, :, 0] = np.linspace(0, region, STATIONS)
    imperfection = np.array([-0.0030, 0.0041, -0.0052, 0.0036, -0.0025])
    stamped_crown = np.array([0.00, 0.38, 0.72, 1.00, 0.84, 0.57, 0.31, 0.11, 0.00])
    pos[:, :, 1] = imperfection[:, None] * stamped_crown[None, :]
    original = pos.copy()
    velocity = np.zeros_like(pos)
    rest = np.full((RAILS, STATIONS - 1), ds, dtype="f8")
    failed = np.zeros_like(rest, dtype=bool)
    plastic = np.zeros_like(rest)
    output = np.zeros((len(times), *pos.shape), dtype="f8")
    peak_strain = 0.0
    last_time = float(times[0])
    mass = 11.5 if kind == "silver" else 14.0
    axial = 92_000.0 if kind == "silver" else 112_000.0
    bend = 18_000.0 if kind == "silver" else 23_000.0
    lateral = 7_500.0
    yield_compression = 0.052 if kind == "silver" else 0.058
    failure_strain = 0.29 if kind == "silver" else 0.33

    for frame, now in enumerate(times):
        interval = max(1 / solver_hz, float(now) - last_time)
        steps = max(1, int(np.ceil(interval * solver_hz)))
        dt = interval / steps
        for _ in range(steps):
            force = -velocity * 520.0
            delta = pos[:, 1:] - pos[:, :-1]
            length = np.linalg.norm(delta, axis=2).clip(1e-8)
            strain = (length - rest) / ds
            peak_strain = max(peak_strain, float(np.max(np.abs(strain))))
            # Compression beyond yield changes the stress-free length. This is
            # permanent set, rather than an animated displacement envelope.
            excess = np.maximum(0, -strain - yield_compression)
            available = np.maximum(0, rest - ds * 0.56)
            change = np.minimum(available, excess * ds * dt * 9.5)
            rest -= change
            plastic += change
            can_fail = np.arange(STATIONS - 1)[None, :] < STATIONS - 2
            failed |= (np.abs(strain) > failure_strain) & can_fail
            magnitude = axial * (length - rest) / ds
            magnitude[failed] *= 0.075
            spring = magnitude[:, :, None] * delta / length[:, :, None]
            force[:, :-1] += spring
            force[:, 1:] -= spring
            # Discrete flexural stiffness propagates a local buckle inward.
            curvature = pos[:, :-2] - 2 * pos[:, 1:-1] + pos[:, 2:]
            force[:, 1:-1] += bend * curvature
            force[:, :-2] -= bend * curvature * 0.5
            force[:, 2:] -= bend * curvature * 0.5
            # Cross-rail coupling prevents five unrelated accordion folds.
            cross = pos[:-1, :, 1] - pos[1:, :, 1]
            force[:-1, :, 1] -= lateral * cross
            force[1:, :, 1] += lateral * cross
            velocity += force / mass * dt
            velocity *= np.exp(-7.6 * dt)
            pos += velocity * dt
            # Inner bulkhead is fixed. The struck boundary follows measured
            # crush, with a side-dependent impulse term and vertical compliance.
            pos[:, -1] = original[:, -1]
            velocity[:, -1] = 0
            pos[:, 0, 0] = targets[frame]
            target_z = impact_bias[frame] * (0.018 + 0.14 * targets[frame])
            pos[:, 0, 1] += (target_z - pos[:, 0, 1]) * min(1, 36 * dt)
            velocity[:, 0, 0] = 0
            # Road-facing bumper mounts cannot buckle below their own rail.
            pos[:, :, 1] = np.maximum(pos[:, :, 1], -0.16)
        output[frame] = pos - original
        last_time = float(now)
    return EndResponse(
        displacement=output,
        compression=targets,
        plastic_rest=plastic,
        failed=failed,
        impact_bias=impact_bias,
        peak_strain=peak_strain,
    )


def simulate(
    kind: str,
    track: np.ndarray,
    times: np.ndarray,
    events: list[dict[str, Any]],
    actor: str | None = None,
    solver_hz: int = 480,
) -> ShellResponse:
    """Solve front and rear structural response for a single vehicle."""

    if kind not in SPECS:
        raise ValueError(f"unsupported shell kind: {kind}")
    track = np.asarray(track, dtype="f8")
    times = np.asarray(times, dtype="f8")
    if track.ndim != 2 or track.shape[0] != len(times) or track.shape[1] < 12:
        raise ValueError("track must have one >=12-column row per time")
    if len(times) < 2 or not np.all(np.isfinite(times)) or np.any(np.diff(times) <= 0):
        raise ValueError("times must be strictly increasing")
    if not np.all(np.isfinite(track)):
        raise ValueError("track must contain only finite values")
    if solver_hz <= 0:
        raise ValueError("solver_hz must be positive")
    ends = {
        side: _solve_end(side, kind, track, times, events, actor, solver_hz)
        for side in ("front", "rear")
    }
    return ShellResponse(kind, times, ends, len(events), solver_hz)


def _mesh_is_panel(obj: Any, root: Any) -> bool:
    if obj.type != "MESH" or not len(obj.data.vertices):
        return False
    wheels = {
        item
        for wheel in root.children_recursive
        if wheel.get("vehicle_wheel") or wheel.get("wheel_radius")
        for item in (wheel, *wheel.children_recursive)
    }
    if obj in wheels:
        return False
    roles = {
        slot.material.get("vehicle_role", "")
        for slot in obj.material_slots
        if slot.material
    }
    name = obj.name.lower()
    surface_roles = {
        "paint",
        "paint_dark",
        "paint_light",
        "glass",
        "headlight",
        "taillight",
        "indicator",
    }
    if "rubber" in roles:
        return False
    if "interior" in roles and not roles & surface_roles:
        return False
    return bool(
        roles & surface_roles
        or any(
            token in name
            for token in (
                "body",
                "bonnet",
                "boot",
                "hood",
                "bumper",
                "bay",
                "glass",
                "light",
                "lamp",
                "grille",
                "plate",
                "spoiler",
                "trim",
            )
        )
    )


def _key_frames(
    response: ShellResponse,
    events: list[dict[str, Any]],
    actor: str,
) -> tuple[list[int], dict[str, list[int]]]:
    """Choose damage states without interpolating damage before a collision.

    Front and rear are inspected independently. Every material compression step
    keeps both the last undamaged frame and first damaged frame; subsequent
    structural motion is sampled against the last retained state. Event times
    are guard rails for named bow/aft/deck impacts even if the joint signal is
    momentarily below the numerical threshold.
    """

    last_frame = len(response.times) - 1
    by_end: dict[str, list[int]] = {}
    for side, end in response.ends.items():
        selected = {0, last_frame}
        compression_step = np.max(np.abs(np.diff(end.compression, axis=0)), axis=1)
        for index in np.flatnonzero(compression_step >= 0.004) + 1:
            selected.update((int(index - 1), int(index)))
        last = 0
        for index in range(1, last_frame):
            difference = float(
                np.max(np.abs(end.displacement[index] - end.displacement[last]))
            )
            if difference >= 0.025 and index - last >= 4:
                selected.add(index)
                last = index
        for event in events:
            if _event_end(event, actor) != side:
                continue
            if float(event.get("impulse", 0.0)) < 1_100.0:
                continue
            for field in ("at", "peak_t"):
                if field not in event:
                    continue
                index = int(
                    np.searchsorted(response.times, float(event[field]), side="left")
                )
                if 0 < index <= last_frame:
                    low = max(1, index - 1)
                    high = min(last_frame, index + 2)
                    local_change = float(
                        np.max(
                            np.abs(
                                end.displacement[low : high + 1]
                                - end.displacement[low - 1]
                            )
                        )
                    )
                    if local_change >= 0.004:
                        selected.update((index - 1, index))
        terminal_error = np.max(
            np.abs(end.displacement - end.displacement[-1]), axis=(1, 2, 3)
        )
        stable = np.maximum.accumulate(terminal_error[::-1])[::-1]
        stable_frames = np.flatnonzero(stable <= 0.010)
        if len(stable_frames):
            selected.add(int(stable_frames[0]))
        by_end[side] = sorted(selected)
    chosen = sorted(set().union(*by_end.values()))
    return chosen, by_end


def _damage_onset(response: ShellResponse) -> int:
    magnitude = np.zeros(len(response.times))
    for end in response.ends.values():
        magnitude = np.maximum(magnitude, np.max(end.compression, axis=1))
    damaged = np.flatnonzero(magnitude >= 0.004)
    return max(0, int(damaged[0]) - 1) if len(damaged) else len(response.times) - 1


def _timeline_audit(
    response: ShellResponse, chosen: list[int], damage_onset: int
) -> dict[str, Any]:
    """Measure error of the non-anticipatory film-frame reconstruction."""

    source = np.asarray(chosen, dtype=int)
    anticipated = np.zeros(len(response.times), dtype=bool)
    result: dict[str, Any] = {}
    for side, end in response.ends.items():
        reconstructed_compression = np.empty_like(end.compression)
        reconstructed_displacement = np.empty_like(end.displacement)
        for index in range(len(source) - 1):
            start, stop = int(source[index]), int(source[index + 1])
            span = np.arange(start, stop + 1)
            linear = start >= damage_onset and stop - start <= 4
            if not linear:
                blend = np.zeros(len(span))
                blend[-1] = 1
            else:
                blend = (span - start) / max(1, stop - start)
            shape = (len(span),) + (1,) * (end.compression.ndim - 1)
            mix = blend.reshape(shape)
            reconstructed_compression[span] = (
                end.compression[start] * (1 - mix) + end.compression[stop] * mix
            )
            shape = (len(span),) + (1,) * (end.displacement.ndim - 1)
            mix = blend.reshape(shape)
            reconstructed_displacement[span] = (
                end.displacement[start] * (1 - mix) + end.displacement[stop] * mix
            )
        actual_level = np.max(end.compression, axis=1)
        reconstructed_level = np.max(reconstructed_compression, axis=1)
        anticipated |= reconstructed_level > actual_level + 0.002
        compression_error = np.max(
            np.abs(end.compression - reconstructed_compression), axis=1
        )
        displacement_error = np.max(
            np.abs(end.displacement - reconstructed_displacement), axis=(1, 2, 3)
        )
        result[side] = {
            "max_compression_error_m": round(float(compression_error.max()), 6),
            "max_displacement_error_m": round(float(displacement_error.max()), 6),
            "worst_frame": int(np.argmax(displacement_error)),
        }
    result["anticipatory_frames"] = int(anticipated.sum())
    return result


def _remove_old_shell_keys(obj: Any) -> None:
    key_data = obj.data.shape_keys
    if not key_data:
        return
    action = key_data.animation_data.action if key_data.animation_data else None
    old = [key for key in key_data.key_blocks if key.name.startswith("Shell / ")]
    for key in old:
        if action:
            path = key.path_from_id("value")
            for curve in [curve for curve in action.fcurves if curve.data_path == path]:
                action.fcurves.remove(curve)
        obj.shape_key_remove(key)


def _set_shell_interpolation(
    keys: list[Any], chosen: list[int], damage_onset: int
) -> None:
    """Set only new shell curves; leave existing coachwork curves untouched."""

    if not keys:
        return
    action = keys[0].id_data.animation_data.action
    frame_to_next = {
        frame + 1: frame >= damage_onset and chosen[index + 1] - frame <= 4
        for index, frame in enumerate(chosen[:-1])
    }
    for key in keys:
        path = key.path_from_id("value")
        for curve in action.fcurves:
            if curve.data_path != path:
                continue
            for point in curve.keyframe_points:
                frame = int(round(point.co.x))
                point.interpolation = (
                    "LINEAR" if frame_to_next.get(frame, False) else "CONSTANT"
                )


def _sample_field(
    points: np.ndarray,
    response: ShellResponse,
    frame: int,
    side: str,
    wheels: list[tuple[np.ndarray, float]],
    mode: str,
) -> np.ndarray:
    spec = SPECS[response.kind]
    sign = 1 if side == "front" else -1
    distance = spec["length"] * 0.5 - sign * points[:, 1]
    active = np.clip(1 - distance / spec["region"], 0, 1)
    rail = np.clip((points[:, 0] / (spec["width"] * 0.48) + 1) * 2, 0, RAILS - 1)
    station = np.clip(distance / spec["region"] * (STATIONS - 1), 0, STATIONS - 1)
    r0 = np.floor(rail).astype(int)
    r1 = np.minimum(RAILS - 1, r0 + 1)
    s0 = np.floor(station).astype(int)
    s1 = np.minimum(STATIONS - 1, s0 + 1)
    ar = rail - r0
    az = station - s0
    field = response.ends[side].displacement[frame]

    def at(rr, ss):
        return field[rr, ss]

    value = (
        at(r0, s0) * ((1 - ar) * (1 - az))[:, None]
        + at(r1, s0) * (ar * (1 - az))[:, None]
        + at(r0, s1) * ((1 - ar) * az)[:, None]
        + at(r1, s1) * (ar * az)[:, None]
    )
    # Upper sheet metal follows the beam. Lower structural members tuck in.
    upper = np.clip((points[:, 2] - 0.38) / 0.38, 0, 1)
    value[:, 1] *= 0.32 + 0.68 * upper
    attenuation = active**0.72
    value *= attenuation[:, None]
    # Preserve the wheel opening around every physical wheel pivot.
    protection = np.ones(len(points))
    for centre, radius in wheels:
        dy = np.abs(points[:, 1] - centre[1])
        dx = np.abs(points[:, 0] - centre[0])
        dz = np.abs(points[:, 2] - centre[2])
        protection *= 1 - 0.88 * np.exp(
            -(
                (dy / (radius * 1.45)) ** 4
                + (dx / (radius * 0.90)) ** 4
                + (dz / (radius * 1.30)) ** 4
            )
        )
    value *= np.clip(protection, 0.12, 1)[:, None]
    delta = np.zeros_like(points)
    if mode == "full":
        # Recess trim, lamps and lower cladding inside the measured bumper
        # plane. Leave a positive material derivative at the folded lip.
        crush = (
            response.ends[side].compression[frame, r0] * (1 - ar)
            + response.ends[side].compression[frame, r1] * ar
        )
        lip = np.maximum(0, crush * 1.07 - np.maximum(distance, 0) * 0.84)
        delta[:, 1] = -sign * np.maximum(lip, value[:, 0])
        delta[:, 2] = np.clip(value[:, 1], -0.115, 0.175)
    else:
        crush = (
            response.ends[side].compression[frame, r0] * (1 - ar)
            + response.ends[side].compression[frame, r1] * ar
        )
        affine = crush * np.clip(1 - station / (STATIONS - 1), 0, 1)
        residual = value[:, 0] - affine * attenuation * protection
        # Do not push a panel back out through an existing primary contact.
        weight = np.clip((distance - 0.16) / 0.33, 0, 1)
        delta[:, 1] = -sign * weight * np.clip(residual * 0.40, -0.024, 0.024)
        delta[:, 2] = weight * np.clip(value[:, 1] * 0.55, -0.054, 0.068)
    # Lateral tearing follows differential collapse across neighboring rails.
    lateral = np.gradient(field[:, 0, 0])[r0] * active * 0.21
    delta[:, 0] = (
        lateral if mode == "full" else weight * np.clip(lateral, -0.023, 0.023)
    )
    return delta


def apply(
    scene: Any,
    root: Any,
    kind: str,
    track: np.ndarray,
    times: np.ndarray,
    events: list[dict[str, Any]],
    mode: str = "full",
    actor: str | None = None,
) -> dict[str, Any]:
    """Bake the structural response onto detailed panel meshes.

    Existing mesh datablocks are copied before shape keys are created. Root and
    wheel animation are not edited. ``times`` contains the physical time at each
    film frame and may begin before zero.
    """

    if bpy is None:
        raise RuntimeError("shell.apply requires Blender Python")
    if mode not in {"full", "folds"}:
        raise ValueError("mode must be 'full' or 'folds'")
    # Collision actor and visual archetype are separate: several silver-kind
    # extras can participate in the same event under identifiers a0, a1, etc.
    if actor is None:
        actor = str(root.get("vehicle_actor", root.name.removeprefix("Drive.")))
    response = simulate(kind, track, times, events, actor=actor)
    chosen, chosen_by_end = _key_frames(response, events, actor)
    damage_onset = _damage_onset(response)
    root_inverse = np.array(root.matrix_world.inverted(), dtype="f8")
    wheels = [
        (
            np.array((root.matrix_world.inverted() @ wheel.matrix_world).translation),
            max(0.20, float(wheel.get("wheel_radius", 0.34))),
        )
        for wheel in root.children_recursive
        if wheel.get("vehicle_wheel") or wheel.get("wheel_radius")
    ]
    panels = []
    vertices = 0
    key_count = 0
    for obj in list(root.children_recursive):
        if not _mesh_is_panel(obj, root):
            continue
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        count = len(obj.data.vertices)
        raw = np.empty(count * 3, dtype="f4")
        obj.data.vertices.foreach_get("co", raw)
        base = raw.reshape(-1, 3).astype("f8")
        matrix = root_inverse @ np.array(obj.matrix_world, dtype="f8")
        local = base @ matrix[:3, :3].T + matrix[:3, 3]
        if not np.any(
            np.abs(local[:, 1]) > SPECS[kind]["length"] * 0.5 - SPECS[kind]["region"]
        ):
            continue
        _remove_old_shell_keys(obj)
        if not obj.data.shape_keys:
            obj.shape_key_add(name="Undamaged", from_mix=False)
        inverse = np.linalg.inv(matrix[:3, :3])
        keys = []
        for frame in chosen:
            delta = _sample_field(local, response, frame, "front", wheels, mode)
            delta += _sample_field(local, response, frame, "rear", wheels, mode)
            target = base + delta @ inverse.T
            key = obj.shape_key_add(name=f"Shell / {frame:03d}", from_mix=False)
            key.data.foreach_set("co", target.astype("f4").ravel())
            keys.append(key)
        for index, key in enumerate(keys):
            points = [(chosen[index], 1.0)]
            if index:
                points.insert(0, (chosen[index - 1], 0.0))
            if index + 1 < len(chosen):
                points.append((chosen[index + 1], 0.0))
            for frame, value in points:
                key.value = value
                key.keyframe_insert("value", frame=frame + 1)
        _set_shell_interpolation(keys, chosen, damage_onset)
        obj["shell_damage"] = True
        panels.append(obj.name)
        vertices += count
        key_count += len(keys)
    scene.frame_set(1)
    summary = {
        "model": "discrete elasto-plastic beam lattice",
        "solver_hz": response.solver_hz,
        "kind": kind,
        "mode": mode,
        "actor": actor,
        "events": response.event_count,
        "panels": panels,
        "panel_vertices": vertices,
        "shape_keys": key_count,
        "key_frames": chosen,
        "key_frames_by_end": chosen_by_end,
        "front_max_compression_m": round(
            float(response.ends["front"].compression.max()), 5
        ),
        "rear_max_compression_m": round(
            float(response.ends["rear"].compression.max()), 5
        ),
        "plastic_shortening_m": round(
            float(sum(end.plastic_rest.sum() for end in response.ends.values())), 5
        ),
        "failed_beams": int(sum(end.failed.sum() for end in response.ends.values())),
        "peak_strain": round(max(end.peak_strain for end in response.ends.values()), 5),
        "wheel_openings_protected": len(wheels),
        "root_animation_edited": False,
        "timeline_audit": _timeline_audit(response, chosen, damage_onset),
        "simulated_response": {
            side: {
                "max_displacement_m": round(float(np.abs(end.displacement).max()), 5),
                "terminal_displacement_m": round(
                    float(np.abs(end.displacement[-1]).max()), 5
                ),
                "plastic_shortening_m": round(float(end.plastic_rest.sum()), 5),
                "failed_beams": int(end.failed.sum()),
                "peak_strain": round(float(end.peak_strain), 5),
            }
            for side, end in response.ends.items()
        },
    }
    return summary
