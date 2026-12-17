"""Precompute a deterministic 120 Hz deformable police-car structure cache.

The rigid-body solve remains the source of truth for vehicle order and pose.
This module solves a reduced body-in-white (BIW) beam lattice in each police
car's local frame.  Collision impulses and roof/side contact with the ground
load the lattice; axial members yield and can break.  The renderer therefore
samples a physical state, rather than accumulating shape-key values.
"""
from __future__ import annotations

import json
import hashlib
import math
from collections import defaultdict
from pathlib import Path
from typing import Any

import numpy as np


SCHEMA = "switchyard-structure-v2"
POLICE_PREFIX = "police"
PANE_NAMES = np.asarray(
    [
        "windshield", "rear", "side_lf", "side_lr", "side_rf", "side_rr",
        "head_l", "head_r", "tail_l", "tail_r",
    ],
    dtype="U16",
)


def _cage() -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Return 63 BIW nodes plus axial/diagonal load paths.

    Coordinates use the fleet contract: +X right, +Y front, +Z up, metres.
    The tapered upper nodes follow the sedan roof instead of forming a box.
    """
    xs = np.asarray((-0.94, 0.0, 0.94), dtype=np.float64)
    ys = np.asarray((-2.34, -1.56, -0.78, 0.0, 0.78, 1.56, 2.34), dtype=np.float64)
    roof = np.asarray((0.98, 1.27, 1.48, 1.54, 1.47, 1.24, 0.96), dtype=np.float64)
    points: list[tuple[float, float, float]] = []
    for zi in range(3):
        for yi, y in enumerate(ys):
            z = 0.27 if zi == 0 else (0.27 + roof[yi]) * 0.5 if zi == 1 else roof[yi]
            for x in xs:
                # Upper side rails taper towards the windscreen and rear glass.
                taper = 1.0 if zi < 2 else 0.88 + 0.12 * (roof[yi] - roof.min()) / (roof.max() - roof.min())
                points.append((x * taper, y, z))
    rest = np.asarray(points, dtype=np.float64)
    grid = np.arange(len(rest), dtype=np.int32).reshape(3, 7, 3)
    members: list[tuple[int, int, int]] = []

    def add(a: int, b: int, kind: int) -> None:
        edge = (min(int(a), int(b)), max(int(a), int(b)), kind)
        if edge not in members:
            members.append(edge)

    # 0 crossmembers, 1 longitudinal rails, 2 pillars, 3 diagonal braces.
    for z in range(3):
        for y in range(7):
            for x in range(2):
                add(grid[z, y, x], grid[z, y, x + 1], 0)
    for z in range(3):
        for y in range(6):
            for x in range(3):
                add(grid[z, y, x], grid[z, y + 1, x], 1)
    for z in range(2):
        for y in range(7):
            for x in range(3):
                add(grid[z, y, x], grid[z + 1, y, x], 2)
    # Roof, floor and both body sides get alternating triangulation.  This is
    # what transfers a local roof strike into the A/B/C pillars and rockers.
    for z in (0, 2):
        for y in range(6):
            for x in range(2):
                if (x + y) & 1:
                    add(grid[z, y, x + 1], grid[z, y + 1, x], 3)
                else:
                    add(grid[z, y, x], grid[z, y + 1, x + 1], 3)
    for x in (0, 2):
        for z in range(2):
            for y in range(6):
                if (z + y) & 1:
                    add(grid[z + 1, y, x], grid[z, y + 1, x], 3)
                else:
                    add(grid[z, y, x], grid[z + 1, y + 1, x], 3)
    edges = np.asarray([(a, b) for a, b, _ in members], dtype=np.int32)
    kind = np.asarray([k for _, _, k in members], dtype=np.uint8)
    length = np.linalg.norm(rest[edges[:, 1]] - rest[edges[:, 0]], axis=1)
    return rest, edges, kind, length, grid


CAGE_REST, CAGE_EDGES, MEMBER_KIND, MEMBER_REST, GRID = _cage()


def _rotation(rows: np.ndarray) -> np.ndarray:
    """Blender YXZ-compatible Rz(yaw) @ Rx(pitch) @ Ry(roll)."""
    yaw, pitch, roll = rows[..., 3], rows[..., 4], rows[..., 5]
    cy, sy = np.cos(yaw), np.sin(yaw)
    cp, sp = np.cos(pitch), np.sin(pitch)
    cr, sr = np.cos(roll), np.sin(roll)
    out = np.empty(rows.shape[:-1] + (3, 3), dtype=np.float64)
    out[..., 0, 0] = cy * cr - sy * sp * sr
    out[..., 0, 1] = -sy * cp
    out[..., 0, 2] = cy * sr + sy * sp * cr
    out[..., 1, 0] = sy * cr + cy * sp * sr
    out[..., 1, 1] = cy * cp
    out[..., 1, 2] = sy * sr - cy * sp * cr
    out[..., 2, 0] = -cp * sr
    out[..., 2, 1] = sp
    out[..., 2, 2] = cr * cp
    return out


def _event_list(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text())
    if isinstance(payload, dict):
        payload = payload.get("events", [])
    if not isinstance(payload, list):
        raise ValueError("events.json 必须是事件数组或含 events 的对象")
    return payload


def _pane_for_contact(local: np.ndarray) -> tuple[int, ...]:
    x, y, z = map(float, local)
    panes: list[int] = []
    if z > 0.72:
        if abs(x) > 0.50:
            left = x < 0.0
            front = y > -0.05
            panes.append((2 if front else 3) if left else (4 if front else 5))
        if y > 0.42:
            panes.append(0)
        elif y < -0.62:
            panes.append(1)
    if y > 1.45 and 0.35 < z < 1.03:
        panes.append(6 if x < 0.0 else 7)
    if y < -1.55 and 0.45 < z < 1.13:
        panes.append(8 if x < 0.0 else 9)
    return tuple(dict.fromkeys(panes))


def _impact_payload(
    state: np.ndarray,
    names: list[str],
    events: list[dict[str, Any]],
    hz: int,
    police_indices: np.ndarray,
) -> tuple[dict[int, list[dict[str, Any]]], np.ndarray, np.ndarray, np.ndarray]:
    police_slot = {int(index): slot for slot, index in enumerate(police_indices)}
    by_frame: dict[int, list[dict[str, Any]]] = defaultdict(list)
    fracture = np.full((len(police_indices), len(PANE_NAMES)), -1, dtype=np.int32)
    fracture_impulse = np.zeros_like(fracture, dtype=np.float32)
    fracture_point = np.zeros(fracture.shape + (3,), dtype=np.float32)
    for event in events:
        if "t" not in event or "a" not in event or "b" not in event:
            continue
        frame = int(np.clip(round(float(event["t"]) * hz), 0, len(state) - 1))
        point = np.asarray(event.get("point", (0.0, 0.0, 0.8)), dtype=np.float64)
        impulse = max(0.0, float(event.get("impulse", event.get("peak_step_impulse", 0.0))))
        for vehicle_name, other_name in ((str(event["a"]), str(event["b"])), (str(event["b"]), str(event["a"]))):
            if vehicle_name not in names:
                continue
            vehicle_index = names.index(vehicle_name)
            if vehicle_index not in police_slot:
                continue
            row = state[frame, vehicle_index]
            rotation = _rotation(row[None])[0]
            local = rotation.T @ (point - row[:3])
            # The force on the struck shell points from the contact patch into
            # the passenger cell.  A centre-to-centre direction is used only
            # when the reported contact point is degenerate.
            inward = -local.copy()
            inward[2] *= 0.20
            if np.linalg.norm(inward) < 0.05 and other_name in names:
                inward = row[:3] - state[frame, names.index(other_name), :3]
                inward = rotation.T @ inward
            inward /= max(float(np.linalg.norm(inward)), 1.0e-8)
            payload = dict(slot=police_slot[vehicle_index], point=local, direction=inward, impulse=impulse)
            by_frame[frame].append(payload)
            if impulse >= 2600.0:
                panes=_pane_for_contact(local)
                # A vault corner can enter through the sill below the glazing.
                # Severe rocker/door impulses still shatter the adjacent
                # tempered pane and release the struck outer panel.
                if not panes and impulse>=14000.0:
                    if abs(local[0])>=abs(local[1]):
                        left=local[0]<0;front=local[1]>-.05
                        panes=((2 if front else 3) if left else (4 if front else 5),)
                    else:
                        panes=(0 if local[1]>=0 else 1,)
                for pane in panes:
                    slot = police_slot[vehicle_index]
                    if fracture[slot, pane] < 0:
                        fracture[slot, pane] = frame
                        fracture_impulse[slot, pane] = impulse
                        fracture_point[slot, pane] = local
    return by_frame, fracture, fracture_impulse, fracture_point


def _solve_vehicle(
    rows: np.ndarray,
    slot: int,
    impacts: dict[int, list[dict[str, Any]]],
    hz: int,
    fracture: np.ndarray,
    fracture_impulse: np.ndarray,
    fracture_point: np.ndarray,
) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    frames = len(rows)
    rest = CAGE_REST
    edges = CAGE_EDGES
    i0, i1 = edges[:, 0], edges[:, 1]
    x = rest.copy()
    velocity = np.zeros_like(x)
    plastic_length = MEMBER_REST.copy()
    yielded = np.zeros(len(edges), dtype=np.float64)
    broken = np.zeros(len(edges), dtype=bool)
    broken_frame = np.full(len(edges), -1, dtype=np.int32)
    displacement = np.zeros((frames, len(rest), 3), dtype=np.float16)
    node_damage = np.zeros((frames, len(rest)), dtype=np.uint8)

    # Longitudinal rails and pillars carry more load than skin diagonals.
    stiffness = np.choose(MEMBER_KIND, (5.8e5, 7.2e5, 6.5e5, 3.1e5)).astype(np.float64)
    # Per-edge damping must be accumulated over each node's degree.  The old
    # per-member value was super-critical after accumulation and produced a
    # numerically sustained 3.4% oscillation instead of settling.
    damping = np.choose(MEMBER_KIND, (720.0, 880.0, 820.0, 520.0)).astype(np.float64)
    # Thin automotive BIW members begin permanent set at low engineering
    # strain; the higher values used by the earlier visual rig only stored an
    # elastic pose and could freeze at an oscillation turning point.
    yield_strain = np.choose(MEMBER_KIND, (0.027, 0.021, 0.024, 0.038)).astype(np.float64)
    # Spot-welded outer paths may separate after a major vault strike.  The
    # passenger-cell rails remain strongest, while skin diagonals and roof
    # crossmembers can release and stop pulling a torn panel back into place.
    break_strain = np.choose(MEMBER_KIND, (0.16, 0.15, 0.17, 0.12)).astype(np.float64)
    mass = 1450.0 / len(rest)
    dt = 1.0 / hz / 4.0
    rotations = _rotation(rows)
    centre_velocity = np.gradient(rows[:, :3], 1.0 / hz, axis=0, edge_order=1)
    active_until = -1
    damage = np.zeros(len(rest), dtype=np.float64)
    lower = np.flatnonzero(rest[:, 2] < 0.36)
    central_floor = lower[np.abs(rest[lower, 0]) < 0.1]
    surface = np.flatnonzero(
        (np.abs(rest[:, 0]) > 0.78) | (rest[:, 2] > 1.15) | (np.abs(rest[:, 1]) > 2.15)
    )

    for frame in range(frames):
        event_loads = [item for item in impacts.get(frame, ()) if item["slot"] == slot]
        if event_loads:
            active_until = max(active_until, frame + int(2.25 * hz))
            for item in event_loads:
                delta = rest - item["point"]
                weight = np.exp(-np.einsum("ij,ij->i", delta, delta) / 0.34)
                weight[weight < 0.025] = 0.0
                weight /= max(float(weight.sum()), 1.0e-8)
                # A sub-linear shell impulse would make a 4 kNs scrape look
                # like the 28 kNs roadblock strike.  This scale preserves the
                # large visual separation while leaving rigid-body momentum to
                # the owning physics solve.
                impulse_scale = 0.025 * np.clip(item["impulse"] / 4000.0, 0.75, 7.0) ** 0.55
                velocity += weight[:, None] * item["direction"][None, :] * item["impulse"] * impulse_scale / mass
                damage = np.maximum(
                    damage,
                    weight / max(float(weight.max()), 1.0e-8) * np.clip(item["impulse"] / 30000.0, 0.0, 1.0),
                )

        rotation = rotations[frame]
        world_rest = rows[frame, :3] + x @ rotation.T
        tilt = float(rotation[2, 2])
        contact_nodes = surface[(world_rest[surface, 2] < 0.035) & (tilt < 0.82)]
        if len(contact_nodes):
            active_until = max(active_until, frame + int(0.8 * hz))
            normal_local = rotation.T @ np.asarray((0.0, 0.0, 1.0))
            for node in contact_nodes:
                penetration = 0.035 - world_rest[node, 2]
                rigid_vz = centre_velocity[frame, 2]
                local_vz = float((rotation @ velocity[node])[2])
                normal_speed = rigid_vz + local_vz
                reaction = min(185000.0, 290000.0 * penetration + 11500.0 * max(-normal_speed, 0.0))
                velocity[node] += normal_local * reaction * (1.0 / hz) / mass
                damage[node] = max(damage[node], min(1.0, penetration / 0.32))
            # Tempered side glazing fails on the first genuine body-to-ground
            # strike.  Which side fails follows the down-facing local axis.
            down_local = rotation.T @ np.asarray((0.0, 0.0, -1.0))
            pane_pair = (2, 3) if down_local[0] < 0.0 else (4, 5)
            for pane in pane_pair:
                if fracture[slot, pane] < 0:
                    fracture[slot, pane] = frame
                    fracture_impulse[slot, pane] = 9000.0
                    fracture_point[slot, pane] = np.asarray((-0.88 if down_local[0] < 0 else 0.88, 0.0, 1.10))
            if tilt < -0.35:
                for pane in (0, 1):
                    if fracture[slot, pane] < 0:
                        fracture[slot, pane] = frame
                        fracture_impulse[slot, pane] = 11000.0
                        fracture_point[slot, pane] = np.asarray((0.0, 0.65 if pane == 0 else -0.8, 1.30))

        current_length = np.linalg.norm(x[i1] - x[i0], axis=1)
        elastic_error = float(np.max(np.abs(current_length - plastic_length)))
        if frame <= active_until or np.max(np.linalg.norm(velocity, axis=1)) > 0.008 or elastic_error > 0.002:
            for _ in range(4):
                delta = x[i1] - x[i0]
                length = np.linalg.norm(delta, axis=1)
                direction = delta / np.maximum(length[:, None], 1.0e-8)
                relative_speed = np.einsum("ij,ij->i", velocity[i1] - velocity[i0], direction)
                force_size = stiffness * (length - plastic_length) + damping * relative_speed
                force_size[broken] = 0.0
                edge_force = force_size[:, None] * direction
                force = np.zeros_like(x)
                np.add.at(force, i0, edge_force)
                np.add.at(force, i1, -edge_force)
                # The transmission tunnel defines the local rigid-body frame;
                # rocker nodes remain deformable and can fold the door opening.
                # The reduced model lives in the rigid-body frame.  Floorpan
                # mounts remove the otherwise spurious rigid translation of
                # the complete cage, while the stronger tunnel anchors keep a
                # recognisable passenger cell.  Rockers still move because
                # their mounts are much softer than the axial members.
                force[lower] += (rest[lower] - x[lower]) * 2.4e5
                force[central_floor] += (rest[central_floor] - x[central_floor]) * 6.6e5
                force -= velocity * (680.0 + 420.0 * damage[:, None])
                velocity += force / mass * dt
                speed = np.linalg.norm(velocity, axis=1)
                velocity *= np.minimum(1.0, 13.0 / np.maximum(speed, 1.0e-8))[:, None]
                x += velocity * dt

                delta = x[i1] - x[i0]
                length = np.linalg.norm(delta, axis=1)
                engineering = (length - plastic_length) / MEMBER_REST
                over = np.maximum(np.abs(engineering) - yield_strain, 0.0)
                yielded = np.maximum(yielded, np.clip(over / 0.18, 0.0, 1.0))
                target = length - np.sign(engineering) * yield_strain * MEMBER_REST
                plastic_length += np.where(over > 0.0, 0.0035 * (target - plastic_length), 0.0)
                plastic_length = np.clip(plastic_length, MEMBER_REST * 0.82, MEMBER_REST * 1.18)
                new_break = (~broken) & (np.abs((length - MEMBER_REST) / MEMBER_REST) > break_strain)
                broken_frame[new_break] = frame
                broken |= new_break
                member_damage = np.clip(over / 0.20, 0.0, 1.0)
                np.maximum.at(damage, i0, member_damage)
                np.maximum.at(damage, i1, member_damage)

                # The reduced cage cannot invert or disappear into the cabin.
                offset = x - rest
                magnitude = np.linalg.norm(offset, axis=1)
                x = rest + offset * np.minimum(1.0, 0.52 / np.maximum(magnitude, 1.0e-8))[:, None]
            final_length = np.linalg.norm(x[i1] - x[i0], axis=1)
            final_error = float(np.max(np.abs(final_length - plastic_length)))
            if frame > active_until and np.max(np.linalg.norm(velocity, axis=1)) < 0.006 and final_error < 0.0015:
                velocity.fill(0.0)
        displacement[frame] = (x - rest).astype(np.float16)
        node_damage[frame] = np.rint(np.clip(damage, 0.0, 1.0) * 255.0).astype(np.uint8)
    return displacement, node_damage, yielded.astype(np.float16), broken_frame


def build_cache(state_path: str | Path, events_path: str | Path, output_path: str | Path) -> Path:
    """Build the renderer cache while preserving the source fleet order."""
    state_path, events_path, output_path = map(Path, (state_path, events_path, output_path))
    with np.load(state_path, allow_pickle=False) as source:
        state = np.asarray(source["state"], dtype=np.float64)
        names = [str(value) for value in source["names"]]
        hz = int(source["hz"])
    if state.ndim != 3 or state.shape[2] < 11:
        raise ValueError(f"state 形状不兼容: {state.shape}")
    if hz != 120:
        raise ValueError(f"结构缓存要求原生 120 Hz，收到 {hz}")
    police_indices = np.asarray([i for i, name in enumerate(names) if name.startswith(POLICE_PREFIX)], dtype=np.int32)
    if len(police_indices) != 10:
        raise ValueError(f"预期 police0..9 共10车，收到 {[names[i] for i in police_indices]}")
    events = _event_list(events_path)
    impacts, fracture, fracture_impulse, fracture_point = _impact_payload(
        state, names, events, hz, police_indices
    )
    shape = (len(state), len(police_indices), len(CAGE_REST), 3)
    displacement = np.zeros(shape, dtype=np.float16)
    node_damage = np.zeros(shape[:-1], dtype=np.uint8)
    member_yield = np.zeros((len(police_indices), len(CAGE_EDGES)), dtype=np.float16)
    member_break_frame = np.full((len(police_indices), len(CAGE_EDGES)), -1, dtype=np.int32)
    for slot, vehicle_index in enumerate(police_indices):
        result = _solve_vehicle(
            state[:, vehicle_index], slot, impacts, hz, fracture, fracture_impulse, fracture_point
        )
        displacement[:, slot], node_damage[:, slot], member_yield[slot], member_break_frame[slot] = result
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with state_path.open("rb") as stream:
        state_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    with events_path.open("rb") as stream:
        events_sha256 = hashlib.file_digest(stream, "sha256").hexdigest()
    np.savez_compressed(
        output_path,
        schema=np.asarray(SCHEMA),
        source_hz=np.int32(hz),
        source_frames=np.int32(len(state)),
        source_state_sha256=np.asarray(state_sha256),
        source_events_sha256=np.asarray(events_sha256),
        names=np.asarray(names, dtype="U16"),
        vehicle_indices=police_indices,
        vehicle_names=np.asarray([names[i] for i in police_indices], dtype="U16"),
        cage_rest=CAGE_REST.astype(np.float32),
        cage_edges=CAGE_EDGES,
        member_kind=MEMBER_KIND,
        member_rest=MEMBER_REST.astype(np.float32),
        node_displacement=displacement,
        node_damage=node_damage,
        member_yield=member_yield,
        member_break_frame=member_break_frame,
        pane_names=PANE_NAMES,
        fracture_frame=fracture,
        fracture_impulse=fracture_impulse,
        fracture_point_local=fracture_point,
    )
    return output_path


__all__ = ["SCHEMA", "build_cache"]
